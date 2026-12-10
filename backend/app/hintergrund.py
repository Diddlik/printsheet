"""Stub für `hintergrund_anwenden` bis Ticket 05 (Freistellung) gemergt ist.

Kann nur „original“ und „farbe“ (Farbe nur mit Maske, ohne Maske bleibt das Original).
Beim Merge mit 05 wird nur der Import in `export.py` auf die echte Funktion umgestellt.
"""

from PIL import Image


def hintergrund_anwenden(rgb: Image.Image, maske: Image.Image | None, hintergrund) -> Image.Image:
    if hintergrund.art == "original" or (hintergrund.art == "farbe" and maske is None):
        return rgb.convert("RGBA")
    if hintergrund.art == "farbe":
        return Image.composite(rgb, Image.new("RGB", rgb.size, hintergrund.farbe), maske).convert("RGBA")
    raise NotImplementedError(f"Hintergrund „{hintergrund.art}“ kommt mit Ticket 05")
