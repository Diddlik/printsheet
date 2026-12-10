import pytest
from PIL import Image

from app.freistellung import hintergrund_anwenden

ROT, BLAU = (255, 0, 0), (0, 0, 255)


def person_links():
    """4×1-Bild: links 2 px Person (rot), rechts 2 px Hintergrund (blau)."""
    rgb = Image.new("RGB", (4, 1), BLAU)
    rgb.paste(ROT, (0, 0, 2, 1))
    maske = Image.new("L", (4, 1), 0)
    maske.paste(255, (0, 0, 2, 1))
    return rgb, maske


def pixel(bild):
    return [bild.getpixel((x, 0)) for x in range(bild.width)]


def test_original_laesst_bild_unveraendert():
    rgb, maske = person_links()

    ergebnis = hintergrund_anwenden(rgb, maske, {"art": "original"})

    assert ergebnis.mode == "RGBA"
    assert pixel(ergebnis) == [(*ROT, 255)] * 2 + [(*BLAU, 255)] * 2


def test_farbe_ersetzt_hintergrund():
    rgb, maske = person_links()

    ergebnis = hintergrund_anwenden(rgb, maske, {"art": "farbe", "farbe": "#00ff00"})

    assert pixel(ergebnis) == [(*ROT, 255)] * 2 + [(0, 255, 0, 255)] * 2


def test_transparent_macht_hintergrund_durchsichtig():
    rgb, maske = person_links()

    ergebnis = hintergrund_anwenden(rgb, maske, {"art": "transparent"})

    assert [p[3] for p in pixel(ergebnis)] == [255, 255, 0, 0]
    assert pixel(ergebnis)[:2] == [(*ROT, 255)] * 2


def test_unscharf_weicht_nur_den_hintergrund_auf():
    rgb = Image.new("RGB", (21, 1), BLAU)
    rgb.paste(ROT, (10, 0, 11, 1))  # rote Linie im Hintergrund, Person ist Pixel 0
    rgb.putpixel((0, 0), (0, 255, 0))
    maske = Image.new("L", (21, 1), 0)
    maske.putpixel((0, 0), 255)

    ergebnis = hintergrund_anwenden(rgb, maske, {"art": "unscharf", "staerke": 3})

    assert ergebnis.getpixel((0, 0)) == (0, 255, 0, 255)
    rot, _, blau, alpha = ergebnis.getpixel((10, 0))
    assert 0 < rot < 255 and blau > 0 and alpha == 255
    assert ergebnis.getpixel((11, 0))[0] > 0


def test_unbekannte_art_gibt_fehler():
    rgb, maske = person_links()

    with pytest.raises(ValueError):
        hintergrund_anwenden(rgb, maske, {"art": "bild"})
