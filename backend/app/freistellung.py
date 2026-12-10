"""Freistellung (Ticket 05, ADR 0001): Person vom Hintergrund trennen und Hintergrund ersetzen.

`einplanen` hängt an `fotos.nach_upload` und stellt das Foto nur in die eigene Warteschlange.
Ein einzelner Worker-Thread arbeitet sie ab (die iGPU kann nur einen Job gleichzeitig):
Status „laeuft“, Freistellung in voller Auflösung als `freistellung.png` und in Vorschaugröße
als `freistellung_vorschau.png` speichern, dann „fertig“ (bei Fehler „fehler“).
"""

import logging
import os
import queue
import threading
from collections.abc import Callable
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from app import fotos
from app.domain import Hintergrund

log = logging.getLogger(__name__)

MODELL_PFAD = os.environ.get("FREISTELLUNG_MODELL", "/models/birefnet-portrait.onnx")

modell: Callable[[Image.Image], Image.Image] | None = None
"""RGB-Bild → Freistellung (Modus L, gleiche Größe, 255 = Person). Wird beim ersten Job geladen;
Tests setzen hier ein Fake ein."""

_warteschlange: queue.Queue = queue.Queue()
_worker_lock = threading.Lock()
_worker: threading.Thread | None = None


BIREFNET_GROESSE = (1024, 1024)
BIREFNET_MEAN = (0.485, 0.456, 0.406)
BIREFNET_STD = (0.229, 0.224, 0.225)


def vorbereiten(bild: Image.Image) -> np.ndarray:
    """Eingabe für BiRefNet wie rembg (`sessions/base.py::normalize`): RGB, mit LANCZOS auf 1024×1024 skaliert
    (ohne Seitenverhältnis), Pixel geteilt durch das Maximum des Bildes (nicht fest 255), dann je Kanal
    (x - mean) / std. Tensor float32, NCHW (1, 3, 1024, 1024)."""
    pixel = np.asarray(bild.convert("RGB").resize(BIREFNET_GROESSE, Image.Resampling.LANCZOS), dtype=np.float32)
    pixel = pixel / max(pixel.max(), 1e-6)
    return ((pixel - BIREFNET_MEAN) / BIREFNET_STD).transpose(2, 0, 1)[np.newaxis].astype(np.float32)


def auswerten(logits: np.ndarray, groesse: tuple[int, int]) -> Image.Image:
    """Ausgabe von BiRefNet wie rembg (`sessions/birefnet_general.py::predict`): Logits (1024×1024) → Sigmoid
    → Min-Max auf 0..1 → uint8 → mit LANCZOS zurück auf `groesse`. Ergebnis: Freistellung, Modus L."""
    pred = 1 / (1 + np.exp(-logits))
    pred = (pred - pred.min()) / max(pred.max() - pred.min(), 1e-6)
    return Image.fromarray((pred * 255).astype(np.uint8), mode="L").resize(groesse, Image.Resampling.LANCZOS)


class BiRefNet:
    """BiRefNet-portrait als ONNX (rembg-Modell `birefnet-portrait`,
    https://github.com/danielgatis/rembg/releases/download/v0.0.0/BiRefNet-portrait-epoch_150.onnx).
    Vor- und Nachverarbeitung in `vorbereiten` und `auswerten`; Ausgabe ist das erste Output, Kanal 0."""

    def __init__(self, pfad: str):
        if not os.path.isfile(pfad):
            raise FileNotFoundError(f"Freistellungs-Modell fehlt: {pfad}")
        import onnxruntime as ort

        # Ohne Speicher-Arena: Mit Arena belegt BiRefNet auf der CPU über 20 GB, ohne rund 7,5 GB, gleich schnell.
        optionen = ort.SessionOptions()
        optionen.enable_cpu_mem_arena = False
        optionen.enable_mem_pattern = False
        cpu = ["CPUExecutionProvider"]
        try:
            if "OpenVINOExecutionProvider" not in ort.get_available_providers():
                raise RuntimeError("OpenVINO-Provider nicht verfügbar")
            self.session = ort.InferenceSession(
                pfad,
                sess_options=optionen,
                providers=["OpenVINOExecutionProvider", *cpu],
                provider_options=[{"device_type": "GPU"}, {}],
            )
            self.geraet = "GPU"
        except Exception:
            # z. B. UHD 630: das GPU-Plugin hat keinen Kernel für BiRefNets GatherND
            log.warning("OpenVINO/GPU nicht nutzbar, Freistellung läuft auf der CPU", exc_info=True)
            self.session = ort.InferenceSession(pfad, sess_options=optionen, providers=cpu)
            self.geraet = "CPU"
        self.eingabe = self.session.get_inputs()[0].name

    def __call__(self, bild: Image.Image) -> Image.Image:
        logits = self.session.run(None, {self.eingabe: vorbereiten(bild)})[0][0, 0]
        return auswerten(logits, bild.size)


geraet: str | None = None
"""'GPU' oder 'CPU', sobald das Modell geladen ist: das Gerät, auf dem die Freistellung wirklich läuft."""


def _modell_laden() -> None:
    global modell, geraet
    if modell is None:
        modell = BiRefNet(MODELL_PFAD)
        geraet = modell.geraet


def _freistellen(foto: fotos.Foto) -> None:
    try:
        foto.aktualisieren(freistellung="laeuft")
        _modell_laden()
        with Image.open(foto.arbeitskopie) as bild:
            freigestellt = modell(bild.convert("RGB")).convert("L")
        freigestellt.save(foto.ordner / "freistellung.png")
        freigestellt.thumbnail((fotos.VORSCHAU_KANTE, fotos.VORSCHAU_KANTE))
        freigestellt.save(foto.ordner / "freistellung_vorschau.png")
        foto.aktualisieren(freistellung="fertig")
    except Exception:
        log.exception("Freistellung fehlgeschlagen für Foto %s", foto.id)
        foto.aktualisieren(freistellung="fehler")


def _abarbeiten() -> None:
    while True:
        foto = _warteschlange.get()
        if foto is None:  # von `vorladen`
            try:
                _modell_laden()
            except Exception:
                log.exception("Freistellungs-Modell nicht ladbar")
            continue
        try:
            _freistellen(foto)
        except Exception:  # z. B. Ordner inzwischen aufgeräumt: Worker muss weiterlaufen
            log.exception("Freistellung: Status für Foto %s nicht speicherbar", foto.id)


def einplanen(foto: fotos.Foto | None) -> None:
    """Hook für `fotos.nach_upload`: stellt das Foto in die Warteschlange und kehrt sofort zurück."""
    global _worker
    with _worker_lock:
        if _worker is None:
            _worker = threading.Thread(target=_abarbeiten, daemon=True, name="freistellung")
            _worker.start()
    _warteschlange.put(foto)


fotos.nach_upload.append(einplanen)


def vorladen() -> None:
    """Beim Start: Modell im Worker laden, damit die erste Freistellung nicht wartet und `geraet` stimmt."""
    if modell is None and os.path.isfile(MODELL_PFAD):
        einplanen(None)


def unfertige_einplanen(fotos_dir: Path) -> None:
    """Beim Start: Fotos, deren Freistellung beim letzten Lauf noch wartete oder lief, wieder einplanen."""
    for datei in fotos_dir.glob("*/*/foto.json"):
        try:
            foto = fotos.Foto.laden(datei.parent)
        except Exception:
            log.exception("foto.json nicht lesbar: %s", datei)
            continue
        if foto.freistellung in ("wartet", "laeuft"):
            einplanen(foto)


def hintergrund_anwenden(rgb: Image.Image, freistellung: Image.Image | None, hintergrund: Hintergrund, skala: float) -> Image.Image:
    """Setzt den Hintergrund hinter die Person und gibt RGBA zurück.

    `freistellung` (Modus L, gleiche Größe wie `rgb`): 255 = Person, 0 = Hintergrund; bei „original“ None erlaubt.
    `skala` = Pixel von `rgb` pro mm, rechnet die mm-Werte von `hintergrund` in Pixel um.
    """
    rgb = rgb.convert("RGB")
    art = hintergrund.art
    if art == "original":
        return rgb.convert("RGBA")
    if hintergrund.kante_mm > 0:
        freistellung = freistellung.filter(ImageFilter.GaussianBlur(hintergrund.kante_mm * skala))
    if art == "transparent":
        ergebnis = rgb.convert("RGBA")
        ergebnis.putalpha(freistellung)
        return ergebnis
    if art == "farbe":
        hinten = Image.new("RGB", rgb.size, hintergrund.farbe)
    elif art == "unscharf":
        hinten = rgb.filter(ImageFilter.GaussianBlur(hintergrund.staerke * skala))
    else:
        raise ValueError(f"Unbekannter Hintergrund: {art}")
    return Image.composite(rgb, hinten, freistellung).convert("RGBA")
