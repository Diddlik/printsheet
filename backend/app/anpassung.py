"""Anpassung eines Motivs (Helligkeit, Kontrast, Schatten, Lichter, Sättigung, Wärme, Schärfe).

Dieselben Formeln stehen in frontend/src/lib/anpassung.ts für die SVG-Vorschau. Wer hier etwas ändert,
ändert es dort mit: Die Testwerte in beiden Testdateien müssen gleich bleiben.
Reihenfolge: Tonkurve (je Kanal gleich) → Farbmatrix → Schärfe. Alle Werte 0 = keine Änderung.
"""

from PIL import Image, ImageFilter

from app.domain import Anpassung

LUMA = (0.2126, 0.7152, 0.0722)
WAERME = 0.12
"""Wärme ±1 verstärkt Rot um bis zu 12 % und schwächt Blau um denselben Anteil (und umgekehrt)."""
SCHAERFE_RADIUS_MM = 0.15
SCHAERFE_MAX = 2.0
"""Schärfe 1 = Unscharf-Maskieren mit 200 %."""


def ton(a: Anpassung, v: float) -> float:
    """Tonkurve für einen Wert 0..1: Helligkeit (Gamma), Schatten, Lichter, Kontrast um 0,5, dann begrenzt."""
    v = v ** (2 ** -a.helligkeit)
    v += 0.25 * a.schatten * 4 * v * (1 - v) ** 2
    v += 0.25 * a.lichter * 4 * v * v * (1 - v)
    v = 0.5 + (v - 0.5) * 2**a.kontrast
    return min(1.0, max(0.0, v))


def tonkurve(a: Anpassung) -> list[int]:
    """256 Einträge 0..255 für `Image.point`."""
    return [round(ton(a, i / 255) * 255) for i in range(256)]


def farbmatrix(a: Anpassung) -> list[list[float]]:
    """3×3, Zeilen = Ausgabe R, G, B: erst Sättigung (Luma-erhaltend wie SVG `saturate`), dann Wärme."""
    s = 1 + a.saettigung
    lr, lg, lb = LUMA
    sat = [
        [lr + (1 - lr) * s, lg - lg * s, lb - lb * s],
        [lr - lr * s, lg + (1 - lg) * s, lb - lb * s],
        [lr - lr * s, lg - lg * s, lb + (1 - lb) * s],
    ]
    w = (1 + WAERME * a.waerme, 1.0, 1 - WAERME * a.waerme)
    return [[w[i] * x for x in sat[i]] for i in range(3)]


def neutral(a: Anpassung) -> bool:
    return a == Anpassung()


def anwenden(rgb: Image.Image, a: Anpassung, skala: float) -> Image.Image:
    """`rgb` (Modus RGB) angepasst; `skala` = Pixel pro mm, für den Radius der Schärfe."""
    if neutral(a):
        return rgb
    bild = rgb.point(tonkurve(a) * 3)
    m = farbmatrix(a)
    if m != farbmatrix(Anpassung()):
        bild = bild.convert("RGB", (*m[0], 0, *m[1], 0, *m[2], 0))
    if a.schaerfe > 0:
        radius = SCHAERFE_RADIUS_MM * skala
        bild = bild.filter(ImageFilter.UnsharpMask(radius=radius, percent=round(100 * SCHAERFE_MAX * a.schaerfe), threshold=0))
    return bild

