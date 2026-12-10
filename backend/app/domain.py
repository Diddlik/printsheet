"""Begriffe aus GLOSSARY.md als reine Daten ohne I/O. Alle Maße in mm (siehe spec.md)."""

from typing import Literal, TypedDict

from pydantic import BaseModel, Field, model_validator


class Vorlage(BaseModel):
    id: str = ""
    name: str
    form: Literal["rechteck", "kreis", "oval"]
    breite_mm: float = Field(gt=0)
    hoehe_mm: float = Field(gt=0)
    eckenradius_mm: float = Field(default=0, ge=0)
    regel: Literal["pass_de", "bewerbung", "mittig"] = "mittig"
    eingebaut: bool = False

    @model_validator(mode="after")
    def _eckenradius_passt(self):
        if self.eckenradius_mm > min(self.breite_mm, self.hoehe_mm) / 2:
            raise ValueError("eckenradius_mm darf höchstens die halbe kurze Seite sein")
        if self.form == "kreis" and self.breite_mm != self.hoehe_mm:
            raise ValueError("Beim Kreis müssen breite_mm und hoehe_mm gleich sein")
        return self


class Bogen(BaseModel):
    id: str = ""
    name: str
    breite_mm: float = Field(gt=0)
    hoehe_mm: float = Field(gt=0)
    eingebaut: bool = False


MM_PRO_ZOLL = 25.4


class Ausschnitt(BaseModel):
    cx: float
    cy: float
    skala: float = Field(gt=0)
    winkel: float = 0

    @property
    def dpi(self) -> float:
        """Echte Auflösung des Motivs."""
        return self.skala * MM_PRO_ZOLL


class Hintergrund(BaseModel):
    art: Literal["original", "farbe", "transparent", "unscharf"] = "original"
    farbe: str = "#ffffff"
    staerke: float = Field(default=1.0, ge=0)
    """Radius der Unschärfe in mm auf dem Motiv (nicht Pixel), damit sie bei jeder Auflösung gleich aussieht."""
    kante_mm: float = Field(default=0.3, ge=0)
    """Weicher Rand der Freistellung in mm auf dem Motiv (Kanten nachbessern), wie `staerke` umgerechnet."""


class Anpassung(BaseModel):
    """Bildkorrektur eines Motivs, je -1..1 (Schärfe 0..1), 0 = unverändert. Formeln in app/anpassung.py."""

    helligkeit: float = Field(default=0, ge=-1, le=1)
    kontrast: float = Field(default=0, ge=-1, le=1)
    schatten: float = Field(default=0, ge=-1, le=1)
    lichter: float = Field(default=0, ge=-1, le=1)
    saettigung: float = Field(default=0, ge=-1, le=1)
    waerme: float = Field(default=0, ge=-1, le=1)
    schaerfe: float = Field(default=0, ge=0, le=1)


class Motiv(BaseModel):
    id: str
    foto_id: str
    vorlage: Vorlage
    ausschnitt: Ausschnitt
    hintergrund: Hintergrund = Hintergrund()
    anpassung: Anpassung = Anpassung()
    anzahl: int = 1


class Kopie(BaseModel):
    motiv_id: str
    x_mm: float
    y_mm: float


class LayoutMotiv(BaseModel):
    """Der Teil eines Motivs, den das Layout braucht."""

    id: str
    vorlage: Vorlage
    anzahl: int = Field(ge=0)


class Ueberlauf(BaseModel):
    motiv_id: str
    anzahl: int


class Layout(BaseModel):
    kopien: list[Kopie]
    ueberlauf: list[Ueberlauf]


class Gesicht(TypedDict):
    """In Pixeln des EXIF-gedrehten Originals."""

    x: float
    y: float
    w: float
    h: float
    augen: list[list[float]]


VORLAGEN = [
    Vorlage(id="pass_de", name="Pass DE 35×45", form="rechteck", breite_mm=35, hoehe_mm=45, regel="pass_de", eingebaut=True),
    Vorlage(id="bewerbung_40x60", name="Bewerbung 40×60", form="rechteck", breite_mm=40, hoehe_mm=60, regel="bewerbung", eingebaut=True),
    Vorlage(id="bewerbung_45x60", name="Bewerbung 45×60", form="rechteck", breite_mm=45, hoehe_mm=60, regel="bewerbung", eingebaut=True),
    Vorlage(id="kreis_70", name="Kreis Ø70", form="kreis", breite_mm=70, hoehe_mm=70, regel="mittig", eingebaut=True),
    Vorlage(id="quadrat_50", name="Quadrat 50×50", form="rechteck", breite_mm=50, hoehe_mm=50, regel="mittig", eingebaut=True),
]

BOEGEN = [
    Bogen(id="10x15", name="10×15", breite_mm=100, hoehe_mm=150, eingebaut=True),
    Bogen(id="13x18", name="13×18", breite_mm=130, hoehe_mm=180, eingebaut=True),
    Bogen(id="a5", name="A5", breite_mm=148, hoehe_mm=210, eingebaut=True),
    Bogen(id="a4", name="A4", breite_mm=210, hoehe_mm=297, eingebaut=True),
]
