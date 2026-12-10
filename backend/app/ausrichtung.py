"""Gesichtserkennung (YuNet) und Ausrichtungsregeln für den Startausschnitt (Ticket 06).

Die Regeln sind reine Funktionen: Vorlage + Gesicht (Pixel des EXIF-gedrehten Originals)
→ (cx, cy, skala). `einpassen` schiebt bzw. verkleinert den Ausschnitt danach ins Foto.
"""

import logging
import os
from pathlib import Path

from fastapi import FastAPI, Header
from PIL import Image
from pydantic import BaseModel

from app import fotos
from app.domain import Ausschnitt, Gesicht, Vorlage
from app.fotos import Foto

log = logging.getLogger(__name__)

MODELL_PFAD = os.environ.get("GESICHT_MODELL", "/models/face_detection_yunet_2023mar.onnx")
ERKENNUNG_KANTE = 1024  # YuNet läuft auf einer verkleinerten Kopie; Koordinaten werden zurückgerechnet


def gesicht_erkennen(pfad: Path) -> Gesicht | None:
    """Größtes Gesicht mit Augen in Pixeln des Bildes unter `pfad`, sonst None."""
    import cv2
    import numpy as np

    with Image.open(pfad) as bild:
        faktor = min(1, ERKENNUNG_KANTE / max(bild.size))
        klein = bild.convert("RGB").resize((round(bild.width * faktor), round(bild.height * faktor)))
    bgr = np.ascontiguousarray(np.asarray(klein)[:, :, ::-1])
    detektor = cv2.FaceDetectorYN.create(MODELL_PFAD, "", klein.size)
    _, treffer = detektor.detect(bgr)
    if treffer is None:
        return None
    x, y, w, h, rx, ry, lx, ly = (float(v) / faktor for v in max(treffer, key=lambda t: t[2] * t[3])[:8])
    x, y = max(x, 0), max(y, 0)  # YuNet liefert am Bildrand auch negative Werte
    return Gesicht(x=x, y=y, w=w, h=h, augen=[[rx, ry], [lx, ly]])


def gesicht_speichern(foto: Foto) -> Gesicht | None:
    """Hook `nach_upload`: schreibt nur `gesicht`, weil die Freistellung parallel schreibt."""
    gesicht = gesicht_erkennen(foto.arbeitskopie)
    if gesicht:
        foto.aktualisieren(gesicht=gesicht)
    return gesicht


fotos.nach_upload.append(gesicht_speichern)

KOPF_FAKTOR = 1.45  # Kinn bis Scheitel ≈ Höhe der Gesichtsbox × 1,45 (nach oben erweitert)


def pass_de(v: Vorlage, g: Gesicht) -> tuple[float, float, float]:
    """Kopfhöhe 34 mm auf 45 mm Höhe, Augenlinie bei 48 % von oben, horizontal mittig."""
    skala = KOPF_FAKTOR * g["h"] / (34 / 45 * v.hoehe_mm)
    augen_y = sum(y for _, y in g["augen"]) / len(g["augen"])
    return g["x"] + g["w"] / 2, augen_y + (0.5 - 0.48) * v.hoehe_mm * skala, skala


def bewerbung(v: Vorlage, g: Gesicht) -> tuple[float, float, float]:
    """Kopfhöhe 45 % der Vorlagenhöhe, Gesichtsmitte bei 40 % von oben."""
    skala = KOPF_FAKTOR * g["h"] / (0.45 * v.hoehe_mm)
    return g["x"] + g["w"] / 2, g["y"] + g["h"] / 2 + (0.5 - 0.40) * v.hoehe_mm * skala, skala


def mittig(v: Vorlage, g: Gesicht) -> tuple[float, float, float]:
    """Gesichtsmitte im Zentrum, Gesichtsbreite 32 % der Vorlagenbreite."""
    return g["x"] + g["w"] / 2, g["y"] + g["h"] / 2, g["w"] / (0.32 * v.breite_mm)


REGELN = {"pass_de": pass_de, "bewerbung": bewerbung, "mittig": mittig}


def einpassen(v: Vorlage, breite_px: int, hoehe_px: int, cx: float, cy: float, skala: float) -> Ausschnitt:
    """Kein leerer Rand: notfalls skala verkleinern, dann die Mitte ins Foto schieben."""
    skala = min(skala, breite_px / v.breite_mm, hoehe_px / v.hoehe_mm)
    halb_b, halb_h = v.breite_mm * skala / 2, v.hoehe_mm * skala / 2
    cx = min(max(cx, halb_b), breite_px - halb_b)
    cy = min(max(cy, halb_h), hoehe_px - halb_h)
    return Ausschnitt(cx=cx, cy=cy, skala=skala)


def ausrichten(v: Vorlage, breite_px: int, hoehe_px: int, gesicht: Gesicht | None) -> Ausschnitt:
    """Ausschnitt nach der Regel der Vorlage; ohne Gesicht zentriert und so groß wie möglich."""
    if gesicht is None:
        return einpassen(v, breite_px, hoehe_px, breite_px / 2, hoehe_px / 2, float("inf"))
    return einpassen(v, breite_px, hoehe_px, *REGELN[v.regel](v, gesicht))


class Anfrage(BaseModel):
    foto_id: str
    vorlage: Vorlage


def einbinden(app: FastAPI) -> None:
    """Hängt POST /api/ausrichtung an die App (nach `fotos.einbinden`)."""

    @app.post("/api/ausrichtung")
    def ausrichtung(anfrage: Anfrage, x_sitzung: str = Header()) -> Ausschnitt:
        foto = Foto.laden(app.state.foto_ordner(x_sitzung, anfrage.foto_id))
        gesicht = foto.gesicht
        if gesicht is None:
            # Der Client fragt direkt nach dem Upload, oft bevor der Hook fertig ist: dann hier erkennen.
            try:
                gesicht = gesicht_speichern(foto)
            except Exception:
                log.exception("Gesichtserkennung für Foto %s fehlgeschlagen", foto.id)
        return ausrichten(anfrage.vorlage, foto.breite_px, foto.hoehe_px, gesicht)
