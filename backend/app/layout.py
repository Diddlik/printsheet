"""Automatische Anordnung der Kopien auf dem Bogen (Regal-Packen, ohne Drehen). Reine Funktion, alle Maße in mm."""

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.domain import Bogen, Vorlage

router = APIRouter(prefix="/api")


class LayoutMotiv(BaseModel):
    id: str
    vorlage: Vorlage
    anzahl: int = Field(ge=0)


class LayoutAnfrage(BaseModel):
    bogen: Bogen
    motive: list[LayoutMotiv]
    rand_mm: float = Field(default=3, ge=0)
    abstand_mm: float = Field(default=3, ge=0)


def _verteilt(platz: float, rand: float, abstand: float, groessen: list[float]) -> list[float]:
    """Anfänge der Größen auf `platz`; der Rest über Rand und Abstand hinaus geht gleich auf alle Lücken."""
    extra = (platz - 2 * rand - sum(groessen) - (len(groessen) - 1) * abstand) / (len(groessen) + 1)
    pos, anfaenge = rand + extra, []
    for g in groessen:
        anfaenge.append(pos)
        pos += g + abstand + extra
    return anfaenge


def anordnen(bogen: Bogen, motive: list[LayoutMotiv], rand_mm: float = 3, abstand_mm: float = 3) -> dict:
    breite = bogen.breite_mm - 2 * rand_mm
    hoehe = bogen.hoehe_mm - 2 * rand_mm
    kopien = sorted((m for m in motive for _ in range(m.anzahl)), key=lambda m: -m.vorlage.hoehe_mm)

    zeilen: list[list[LayoutMotiv]] = []  # erste Kopie einer Zeile ist die höchste
    ueberlauf = {m.id: 0 for m in motive}
    for m in kopien:
        b, h = m.vorlage.breite_mm, m.vorlage.hoehe_mm
        zeile = next(
            (z for z in zeilen if sum(k.vorlage.breite_mm + abstand_mm for k in z) + b <= breite),
            None,
        )
        if zeile is not None:
            zeile.append(m)
        elif b <= breite and sum(z[0].vorlage.hoehe_mm + abstand_mm for z in zeilen) + h <= hoehe:
            zeilen.append([m])
        else:
            ueberlauf[m.id] += 1

    ergebnis = []
    ys = _verteilt(bogen.hoehe_mm, rand_mm, abstand_mm, [z[0].vorlage.hoehe_mm for z in zeilen])
    for zeile, y in zip(zeilen, ys):
        xs = _verteilt(bogen.breite_mm, rand_mm, abstand_mm, [k.vorlage.breite_mm for k in zeile])
        zeilenhoehe = zeile[0].vorlage.hoehe_mm
        for k, x in zip(zeile, xs):
            ergebnis.append({"motiv_id": k.id, "x_mm": x, "y_mm": y + (zeilenhoehe - k.vorlage.hoehe_mm) / 2})

    return {
        "kopien": ergebnis,
        "ueberlauf": [{"motiv_id": i, "anzahl": n} for i, n in ueberlauf.items() if n],
    }


@router.post("/layout")
def layout(anfrage: LayoutAnfrage) -> dict:
    return anordnen(anfrage.bogen, anfrage.motive, anfrage.rand_mm, anfrage.abstand_mm)
