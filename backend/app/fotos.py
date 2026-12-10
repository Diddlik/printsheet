"""Foto-Upload, Sitzungstrennung und Hook `nach_upload`.

Ablage unter `DATA_DIR/fotos/<sitzung>/<foto_id>/`:
- `original.<endung>`  hochgeladenes Foto, unverändert
- `arbeitskopie.png`   EXIF-gedrehtes Original in voller Auflösung, verlustfrei.
                       Grundlage für Freistellung (05), Gesichtserkennung (06) und Export (07).
- `vorschau.jpg`       EXIF-gedreht, lange Kante ≤ 1600 px
- `foto.json`          Felder von `Foto` laut Spec
"""

import contextlib
import io
import json
import logging
import os
import shutil
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path

from fastapi import APIRouter, FastAPI, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from PIL import Image, ImageOps
from pillow_heif import register_heif_opener

from app.domain import Gesicht

register_heif_opener()
log = logging.getLogger(__name__)
_speicher_lock = threading.Lock()

VORSCHAU_KANTE = 1600
MAX_BYTES = 60 * 1024 * 1024
ENDUNGEN = {"JPEG": "jpg", "PNG": "png", "HEIF": "heic"}


@dataclass
class Foto:
    id: str
    breite_px: int
    hoehe_px: int
    vorschau_skala: float
    gesicht: Gesicht | None = None
    freistellung: str = "wartet"
    ordner: Path = field(default=None, repr=False)

    @property
    def arbeitskopie(self) -> Path:
        return self.ordner / "arbeitskopie.png"

    def daten(self) -> dict:
        d = asdict(self)
        del d["ordner"]
        return d

    def speichern(self) -> None:
        """Schreibt foto.json atomar. Hooks ändern z. B. `gesicht`/`freistellung` und rufen das hier auf."""
        tmp = self.ordner / "foto.json.tmp"
        tmp.write_text(json.dumps(self.daten()), encoding="utf-8")
        _wiederholt(lambda: os.replace(tmp, self.ordner / "foto.json"))

    def aktualisieren(self, **felder) -> None:
        """Setzt nur die genannten Felder und speichert. Threadsicher: Hooks und Worker
        (Gesicht, Freistellung) schreiben parallel, darum immer diese Methode nutzen."""
        with _speicher_lock:
            aktuell = Foto.laden(self.ordner)
            for name, wert in felder.items():
                setattr(aktuell, name, wert)
                setattr(self, name, wert)
            aktuell.speichern()

    @classmethod
    def laden(cls, ordner: Path) -> "Foto":
        text = _wiederholt(lambda: (ordner / "foto.json").read_text(encoding="utf-8"))
        return cls(**json.loads(text), ordner=ordner)


def _wiederholt(aktion):
    """Unter Windows scheitern Ersetzen und Lesen von foto.json kurz, solange die andere Seite sie offen hat."""
    for versuch in range(50):
        try:
            return aktion()
        except PermissionError:
            if versuch == 49:
                raise
            time.sleep(0.01)


nach_upload: list[Callable[[Foto], None]] = []
"""Hook: Callbacks, die nach jedem Upload nacheinander in einem Hintergrund-Thread laufen.

Registrieren mit `fotos.nach_upload.append(callback)`. Der Callback bekommt das `Foto`
(Arbeitskopie unter `foto.arbeitskopie`), ändert z. B. `foto.gesicht` oder `foto.freistellung`
und speichert mit `foto.aktualisieren(feld=wert)` (nicht `speichern()`, wegen paralleler Worker). Ein Fehler in einem Callback wird geloggt, die übrigen laufen weiter.
"""


def _hooks_ausfuehren(foto: Foto) -> None:
    for callback in list(nach_upload):
        try:
            callback(foto)
        except Exception:
            log.exception("nach_upload-Hook %s fehlgeschlagen für Foto %s", callback, foto.id)


def aufraeumen(data_dir: Path, max_alter_s: float = 24 * 3600) -> None:
    """Löscht Foto-Ordner, deren Original älter als `max_alter_s` ist, ebenso alte Exporte, danach leere Sitzungen."""
    grenze = time.time() - max_alter_s
    for original in data_dir.glob("fotos/*/*/original.*"):
        if original.stat().st_mtime < grenze:
            shutil.rmtree(original.parent, ignore_errors=True)
    for export in data_dir.glob("exporte/*/*"):
        if export.stat().st_mtime < grenze:
            export.unlink(missing_ok=True)
    for sitzung in [*data_dir.glob("fotos/*/"), *data_dir.glob("exporte/*/")]:
        with contextlib.suppress(OSError):
            sitzung.rmdir()  # nur leere Ordner gehen weg


def _aufraeumen_stuendlich(data_dir: Path) -> None:
    while True:
        try:
            aufraeumen(data_dir)
        except Exception:
            log.exception("Aufräumen fehlgeschlagen")
        time.sleep(3600)


def einbinden(app: FastAPI) -> None:
    """Hängt /api/fotos an die App und startet den Aufräumjob (sofort, dann stündlich)."""
    fotos_dir = app.state.data_dir / "fotos"
    threading.Thread(target=_aufraeumen_stuendlich, args=(app.state.data_dir,), daemon=True).start()
    router = APIRouter(prefix="/api/fotos")

    def pfad(sitzung: str, foto_id: str) -> Path:
        """Einziger Weg zum Foto-Ordner: beide Werte müssen UUIDs sein (sonst 400), der Pfad bleibt in fotos_dir."""
        try:
            teile = [str(uuid.UUID(sitzung)), str(uuid.UUID(foto_id))]
        except ValueError:
            raise HTTPException(400, "X-Sitzung und Foto-ID müssen UUIDs sein")
        ordner = fotos_dir.joinpath(*teile).resolve()
        if not ordner.is_relative_to(fotos_dir.resolve()):
            raise HTTPException(400)
        return ordner

    def foto_ordner(sitzung: str, foto_id: str) -> Path:
        ordner = pfad(sitzung, foto_id)
        if not (ordner / "foto.json").is_file():
            raise HTTPException(404)
        return ordner

    @router.post("")
    def hochladen(datei: UploadFile, x_sitzung: str = Header()):  # `datei` ist der multipart-Feldname der API
        foto_id = str(uuid.uuid4())
        ordner = pfad(x_sitzung, foto_id)
        daten = datei.file.read(MAX_BYTES + 1)
        if len(daten) > MAX_BYTES:
            raise HTTPException(413, "Foto größer als 60 MB")
        try:
            with Image.open(io.BytesIO(daten), formats=list(ENDUNGEN)) as bild:
                bild.load()
                endung = ENDUNGEN[bild.format]
                gedreht = ImageOps.exif_transpose(bild)
        except Exception:
            raise HTTPException(415, "Nur JPG, PNG oder HEIC")
        ordner.mkdir(parents=True)
        (ordner / f"original.{endung}").write_bytes(daten)
        gedreht.save(ordner / "arbeitskopie.png")
        vorschau = gedreht.copy()
        vorschau.thumbnail((VORSCHAU_KANTE, VORSCHAU_KANTE))
        vorschau.convert("RGB").save(ordner / "vorschau.jpg", quality=90)
        foto = Foto(foto_id, gedreht.width, gedreht.height, vorschau.width / gedreht.width, ordner=ordner)
        foto.speichern()
        threading.Thread(target=_hooks_ausfuehren, args=(foto,), daemon=True).start()
        return foto.daten()

    @router.get("/{foto_id}")
    def lesen(foto_id: str, x_sitzung: str = Header()):
        return Foto.laden(foto_ordner(x_sitzung, foto_id)).daten()

    @router.get("/{foto_id}/vorschau")
    def vorschau(foto_id: str, x_sitzung: str = Header()):
        return FileResponse(foto_ordner(x_sitzung, foto_id) / "vorschau.jpg", media_type="image/jpeg")

    @router.get("/{foto_id}/freistellung")
    def freistellung(foto_id: str, x_sitzung: str = Header()):
        ordner = foto_ordner(x_sitzung, foto_id)
        if Foto.laden(ordner).freistellung != "fertig":
            raise HTTPException(404, "Freistellung noch nicht fertig")
        return FileResponse(ordner / "freistellung_vorschau.png", media_type="image/png")

    app.state.foto_ordner = foto_ordner  # für andere Router (z. B. /api/ausrichtung)
    app.include_router(router)
