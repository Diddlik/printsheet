"""Freistellung (Ticket 05, ADR 0001): Person vom Hintergrund trennen und Hintergrund ersetzen."""

from PIL import Image, ImageFilter


def hintergrund_anwenden(rgb: Image.Image, maske: Image.Image, hintergrund: dict) -> Image.Image:
    """Setzt den Hintergrund hinter die Person und gibt RGBA zurück.

    `maske` (Modus L, gleiche Größe wie `rgb`): 255 = Person, 0 = Hintergrund.
    `hintergrund` laut Spec `{art, farbe?, staerke?}`. `staerke` ist der Radius des
    Gaußschen Weichzeichners in Pixeln von `rgb` (Standard 10).
    """
    rgb = rgb.convert("RGB")
    art = hintergrund["art"]
    if art == "original":
        return rgb.convert("RGBA")
    if art == "transparent":
        ergebnis = rgb.convert("RGBA")
        ergebnis.putalpha(maske)
        return ergebnis
    if art == "farbe":
        hinten = Image.new("RGB", rgb.size, hintergrund.get("farbe", "#ffffff"))
    elif art == "unscharf":
        hinten = rgb.filter(ImageFilter.GaussianBlur(hintergrund.get("staerke", 10)))
    else:
        raise ValueError(f"Unbekannter Hintergrund: {art}")
    return Image.composite(rgb, hinten, maske).convert("RGBA")
