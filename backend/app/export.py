"""Rendern und Export (Ticket 07): Bogen als JPG/PDF, einzelnes Motiv als PNG.

Der Ausschnitt wird 1:1 aus der Arbeitskopie genommen (affine Transformation, `skala` Foto-Pixel
pro mm). Nur die Maske der Form wird für glatte Kanten supersampelt, nie der ganze Bogen.
"""

import io
import json
import math
import time
import uuid
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import Response
from PIL import Image, ImageChops, ImageDraw
from pydantic import BaseModel, Field

from app.domain import MM_PRO_ZOLL, Ausschnitt, Bogen, Kopie, Motiv, Vorlage
from app import anpassung
from app.freistellung import hintergrund_anwenden

MAX_DPI = 1200
MIN_DPI = 300
SUPERSAMPLE = 4
MASKE_MAX_PX = 8192

router = APIRouter(prefix="/api/export")


class MotivAnfrage(BaseModel):
    motiv: Motiv


class Schnittlinie(BaseModel):
    an: bool = True
    farbe: str = "#c8c8c8"
    staerke_mm: float = Field(default=0.25, gt=0)


class Schnittmarken(BaseModel):
    an: bool = False


class ExportAnfrage(BaseModel):
    format: Literal["jpg", "pdf"]
    bogen: Bogen
    motive: list[Motiv] = Field(min_length=1)
    kopien: list[Kopie]
    schnittlinie: Schnittlinie = Schnittlinie()
    schnittmarken: Schnittmarken = Schnittmarken()


def _foto_ordner(request: Request, sitzung: str, foto_id: str) -> Path:
    try:
        ordner = request.app.state.data_dir / "fotos" / str(uuid.UUID(sitzung)) / str(uuid.UUID(foto_id))
    except ValueError:
        raise HTTPException(400, "X-Sitzung und Foto-ID müssen UUIDs sein")
    if not (ordner / "arbeitskopie.png").is_file():
        raise HTTPException(404, f"Foto {foto_id} nicht gefunden")
    return ordner


def _ablegen(request: Request, sitzung: str, art: str, endung: str, daten: bytes) -> None:
    """Legt jeden Export zusätzlich in DATA_DIR/exporte/<sitzung>/ ab; `fotos.aufraeumen` löscht ihn nach 24 h."""
    try:
        ordner = request.app.state.data_dir / "exporte" / str(uuid.UUID(sitzung))
    except ValueError:
        raise HTTPException(400, "X-Sitzung muss eine UUID sein")
    ordner.mkdir(parents=True, exist_ok=True)
    (ordner / f"{art}-{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:8]}.{endung}").write_bytes(daten)


def _in_px(mm: float, dpi: float) -> float:
    """Einziger Weg von mm zu Pixeln bei `dpi`."""
    return mm * dpi / MM_PRO_ZOLL


def _px(mm: float, dpi: float) -> int:
    return max(1, round(_in_px(mm, dpi)))


def _dpi(motive: list[Motiv]) -> float:
    return min(MAX_DPI, max(m.ausschnitt.dpi for m in motive))


def _ausschnitt(bild: Image.Image, a: Ausschnitt, groesse: tuple[int, int], fuellung) -> Image.Image:
    """Nimmt den Ausschnitt in Original-Pixeln aus dem um `winkel` im Uhrzeigersinn gedrehten Foto."""
    w = math.radians(a.winkel)
    cos, sin = math.cos(w), math.sin(w)
    mx, my = groesse[0] / 2, groesse[1] / 2
    daten = (cos, sin, a.cx - cos * mx - sin * my, -sin, cos, a.cy + sin * mx - cos * my)
    return bild.transform(groesse, Image.Transform.AFFINE, daten, Image.Resampling.BICUBIC, fillcolor=fuellung)


def _form(draw: ImageDraw.ImageDraw, form: str, x0, y0, x1, y1, radius, fuellung) -> None:
    """Zeichnet die Form in die Fläche [x0, x1) × [y0, y1)."""
    box = (x0, y0, x1 - 1, y1 - 1)
    if form == "rechteck":
        draw.rounded_rectangle(box, radius=radius, fill=fuellung)
    else:
        draw.ellipse(box, fill=fuellung)


def _maske(groesse: tuple[int, int], eckig: bool, zeichnen) -> Image.Image:
    """L-Maske, für glatte Kanten mit bis zu SUPERSAMPLE-fach gezeichnet (Speicher bleibt unter MASKE_MAX_PX²)."""
    f = 1 if eckig else max(1, min(SUPERSAMPLE, MASKE_MAX_PX // max(groesse)))
    maske = Image.new("L", (groesse[0] * f, groesse[1] * f), 0)
    zeichnen(ImageDraw.Draw(maske), f)
    return maske.resize(groesse, Image.Resampling.BOX) if f > 1 else maske


def motiv_rendern(ordner: Path, motiv: Motiv, dpi: float) -> Image.Image:
    """Eine Kopie des Motivs als RGBA in `dpi`."""
    v, a = motiv.vorlage, motiv.ausschnitt
    nativ = (_px(v.breite_mm, a.dpi), _px(v.hoehe_mm, a.dpi))
    with Image.open(ordner / "arbeitskopie.png") as foto:
        rgb = _ausschnitt(foto.convert("RGB"), a, nativ, "white")
    rgb = anpassung.anwenden(rgb, motiv.anpassung, a.skala)
    freistellung = None
    if motiv.hintergrund.art != "original":
        if not (ordner / "freistellung.png").is_file():
            raise HTTPException(409, f"Freistellung für Foto {motiv.foto_id} ist noch nicht fertig")
        with Image.open(ordner / "freistellung.png") as f:
            freistellung = _ausschnitt(f.convert("L"), a, nativ, 0)
    bild = hintergrund_anwenden(rgb, freistellung, motiv.hintergrund, a.skala)
    groesse = (_px(v.breite_mm, dpi), _px(v.hoehe_mm, dpi))
    if bild.size != groesse:
        bild = bild.resize(groesse, Image.Resampling.LANCZOS)
    r = _in_px(v.eckenradius_mm, dpi)
    form = _maske(groesse, v.form == "rechteck" and r == 0, lambda d, f: _form(d, v.form, 0, 0, groesse[0] * f, groesse[1] * f, r * f, 255))
    bild.putalpha(ImageChops.multiply(bild.getchannel("A"), form))
    return bild


def _schnittlinie(v: Vorlage, groesse: tuple[int, int], dpi: float, staerke_mm: float) -> tuple[Image.Image, int]:
    """L-Maske der Schnittlinie, mittig auf der Formkante; Rand = Überstand in px nach außen."""
    h = _in_px(staerke_mm, dpi) / 2
    rand = math.ceil(h)
    r = _in_px(v.eckenradius_mm, dpi)
    w, hh = groesse

    def zeichnen(d, f):
        _form(d, v.form, (rand - h) * f, (rand - h) * f, (rand + w + h) * f, (rand + hh + h) * f, (r + h) * f, 255)
        _form(d, v.form, (rand + h) * f, (rand + h) * f, (rand + w - h) * f, (rand + hh - h) * f, max(0, r - h) * f, 0)

    return _maske((w + 2 * rand, hh + 2 * rand), False, zeichnen), rand


def _schnittmarken(draw: ImageDraw.ImageDraw, x: int, y: int, groesse: tuple[int, int], dpi: float) -> None:
    """Kurze Linien in Verlängerung der Kanten, 1–3 mm außerhalb jeder Ecke."""
    a, b, breite = _px(1, dpi), _px(3, dpi), _px(0.25, dpi)
    for ex in (x, x + groesse[0]):
        for ey in (y, y + groesse[1]):
            sx = -1 if ex == x else 1
            sy = -1 if ey == y else 1
            draw.line((ex + sx * a, ey, ex + sx * b, ey), fill="black", width=breite)
            draw.line((ex, ey + sy * a, ex, ey + sy * b), fill="black", width=breite)


@router.post("")
def bogen_export(anfrage: ExportAnfrage, request: Request, x_sitzung: str = Header()):
    motive = {m.id: m for m in anfrage.motive}
    if unbekannt := {k.motiv_id for k in anfrage.kopien} - motive.keys():
        raise HTTPException(422, f"Unbekannte Motive in kopien: {sorted(unbekannt)}")
    dpi = _dpi(anfrage.motive)
    warnungen = [
        f"Motiv {m.id}: nur {m.ausschnitt.dpi:.0f} dpi (unter {MIN_DPI})"
        for m in anfrage.motive
        if m.ausschnitt.dpi < MIN_DPI
    ]
    b = anfrage.bogen
    bogen = Image.new("RGB", (_px(b.breite_mm, dpi), _px(b.hoehe_mm, dpi)), "white")
    zeichnen = ImageDraw.Draw(bogen)
    linie = anfrage.schnittlinie
    for m in anfrage.motive:
        positionen = [(_px(k.x_mm, dpi), _px(k.y_mm, dpi)) for k in anfrage.kopien if k.motiv_id == m.id]
        if not positionen:
            continue
        bild = motiv_rendern(_foto_ordner(request, x_sitzung, m.foto_id), m, dpi)
        if linie.an:
            linienmaske, rand = _schnittlinie(m.vorlage, bild.size, dpi, linie.staerke_mm)
            farbe = Image.new("RGB", linienmaske.size, linie.farbe)
        for x, y in positionen:
            if anfrage.schnittmarken.an:
                _schnittmarken(zeichnen, x, y, bild.size, dpi)
            bogen.paste(bild, (x, y), bild)  # transparent wird Weiß
            if linie.an:
                bogen.paste(farbe, (x - rand, y - rand), linienmaske)
        del bild

    puffer = io.BytesIO()
    if anfrage.format == "pdf":
        # PDF-Format exakt in mm: dpi je Achse aus den gerundeten Pixeln
        exakt = (bogen.width * MM_PRO_ZOLL / b.breite_mm, bogen.height * MM_PRO_ZOLL / b.hoehe_mm)
        bogen.save(puffer, "PDF", dpi=exakt, quality=100, subsampling=0)
        typ = "application/pdf"
    else:
        bogen.save(puffer, "JPEG", dpi=(dpi, dpi), quality=100, subsampling=0)
        typ = "image/jpeg"
    _ablegen(request, x_sitzung, "bogen", anfrage.format, puffer.getvalue())
    headers = {"X-Dpi": f"{dpi:g}", "X-Warnungen": json.dumps(warnungen)}
    return Response(puffer.getvalue(), media_type=typ, headers=headers)


@router.post("/motiv")
def motiv_export(anfrage: MotivAnfrage, request: Request, x_sitzung: str = Header()):
    m = anfrage.motiv
    dpi = _dpi([m])
    bild = motiv_rendern(_foto_ordner(request, x_sitzung, m.foto_id), m, dpi)
    puffer = io.BytesIO()
    bild.save(puffer, "PNG", dpi=(dpi, dpi))
    _ablegen(request, x_sitzung, "motiv", "png", puffer.getvalue())
    return Response(puffer.getvalue(), media_type="image/png", headers={"X-Dpi": f"{dpi:g}"})
