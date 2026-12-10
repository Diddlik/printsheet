"""Rendern und Export (Ticket 07): Bogen als JPG/PDF, einzelnes Motiv als PNG.

Der Ausschnitt wird 1:1 aus der Arbeitskopie genommen (affine Transformation, `skala` Foto-Pixel
pro mm). Nur die Maske der Form wird für glatte Kanten supersampelt, nie der ganze Bogen.
"""

import io
import math
import uuid
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import Response
from PIL import Image, ImageChops, ImageDraw
from pydantic import BaseModel

from app.domain import Ausschnitt, Vorlage
from app.hintergrund import hintergrund_anwenden

MAX_DPI = 1200
SUPERSAMPLE = 4
MASKE_MAX_PX = 8192

router = APIRouter(prefix="/api/export")


class Hintergrund(BaseModel):
    art: Literal["original", "farbe", "transparent", "unscharf"] = "original"
    farbe: str = "#ffffff"
    staerke: float = 0


class Motiv(BaseModel):
    id: str
    foto_id: str
    vorlage: Vorlage
    ausschnitt: Ausschnitt
    hintergrund: Hintergrund = Hintergrund()
    anzahl: int = 1


class MotivAnfrage(BaseModel):
    motiv: Motiv


def _foto_ordner(request: Request, sitzung: str, foto_id: str) -> Path:
    try:
        ordner = request.app.state.data_dir / "fotos" / str(uuid.UUID(sitzung)) / str(uuid.UUID(foto_id))
    except ValueError:
        raise HTTPException(400, "X-Sitzung und Foto-ID müssen UUIDs sein")
    if not (ordner / "arbeitskopie.png").is_file():
        raise HTTPException(404, f"Foto {foto_id} nicht gefunden")
    return ordner


def _px(mm: float, dpi: float) -> int:
    return max(1, round(mm * dpi / 25.4))


def _dpi(motive: list[Motiv]) -> float:
    return min(MAX_DPI, max(m.ausschnitt.skala * 25.4 for m in motive))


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
    nativ = (_px(v.breite_mm, a.skala * 25.4), _px(v.hoehe_mm, a.skala * 25.4))
    with Image.open(ordner / "arbeitskopie.png") as foto:
        rgb = _ausschnitt(foto.convert("RGB"), a, nativ, "white")
    maske = None
    if (ordner / "maske.png").is_file():
        with Image.open(ordner / "maske.png") as m:
            maske = _ausschnitt(m.convert("L"), a, nativ, 0)
    try:
        bild = hintergrund_anwenden(rgb, maske, motiv.hintergrund)
    except NotImplementedError as e:
        raise HTTPException(501, str(e))
    groesse = (_px(v.breite_mm, dpi), _px(v.hoehe_mm, dpi))
    if bild.size != groesse:
        bild = bild.resize(groesse, Image.Resampling.LANCZOS)
    r = v.eckenradius_mm * dpi / 25.4
    form = _maske(groesse, v.form == "rechteck" and r == 0, lambda d, f: _form(d, v.form, 0, 0, groesse[0] * f, groesse[1] * f, r * f, 255))
    bild.putalpha(ImageChops.multiply(bild.getchannel("A"), form))
    return bild


@router.post("/motiv")
def motiv_export(anfrage: MotivAnfrage, request: Request, x_sitzung: str = Header()):
    m = anfrage.motiv
    dpi = _dpi([m])
    bild = motiv_rendern(_foto_ordner(request, x_sitzung, m.foto_id), m, dpi)
    puffer = io.BytesIO()
    bild.save(puffer, "PNG", dpi=(dpi, dpi))
    return Response(puffer.getvalue(), media_type="image/png", headers={"X-Dpi": f"{dpi:g}"})
