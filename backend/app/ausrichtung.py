"""Gesichtserkennung (YuNet) und Ausrichtungsregeln für den Startausschnitt (Ticket 06).

Die Regeln sind reine Funktionen: Vorlage + Gesicht (Pixel des EXIF-gedrehten Originals)
→ (cx, cy, skala). `einpassen` schiebt bzw. verkleinert den Ausschnitt danach ins Foto.
"""

from fastapi import FastAPI, Header
from pydantic import BaseModel

from app.domain import Ausschnitt, Vorlage
from app.fotos import Foto

KOPF_FAKTOR = 1.45  # Kinn bis Scheitel ≈ Höhe der Gesichtsbox × 1,45 (nach oben erweitert)


def pass_de(v: Vorlage, g: dict) -> tuple[float, float, float]:
    """Kopfhöhe 34 mm auf 45 mm Höhe, Augenlinie bei 48 % von oben, horizontal mittig."""
    skala = KOPF_FAKTOR * g["h"] / (34 / 45 * v.hoehe_mm)
    augen_y = sum(y for _, y in g["augen"]) / len(g["augen"])
    return g["x"] + g["w"] / 2, augen_y + (0.5 - 0.48) * v.hoehe_mm * skala, skala


def bewerbung(v: Vorlage, g: dict) -> tuple[float, float, float]:
    """Kopfhöhe 45 % der Vorlagenhöhe, Gesichtsmitte bei 40 % von oben."""
    skala = KOPF_FAKTOR * g["h"] / (0.45 * v.hoehe_mm)
    return g["x"] + g["w"] / 2, g["y"] + g["h"] / 2 + (0.5 - 0.40) * v.hoehe_mm * skala, skala


def mittig(v: Vorlage, g: dict) -> tuple[float, float, float]:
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


def ausrichten(v: Vorlage, breite_px: int, hoehe_px: int, gesicht: dict | None) -> Ausschnitt:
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
        return ausrichten(anfrage.vorlage, foto.breite_px, foto.hoehe_px, foto.gesicht)
