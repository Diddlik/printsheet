import pytest
from PIL import Image

from app.anpassung import anwenden, farbmatrix, ton, tonkurve
from app.domain import Anpassung

# Dieselben Testwerte stehen in frontend/src/lib/anpassung.test.ts: Vorschau und Export rechnen gleich.
TON = [
    ({"helligkeit": 0.5}, [0.196288, 0.375214, 0.612547, 0.815934, 0.928206]),
    ({"kontrast": 0.5}, [0.0, 0.146447, 0.5, 0.853553, 1.0]),
    ({"schatten": 1}, [0.181, 0.390625, 0.625, 0.796875, 0.909]),
    ({"lichter": -1}, [0.091, 0.203125, 0.375, 0.609375, 0.819]),
    ({"helligkeit": -0.3, "kontrast": 0.4, "schatten": 0.5, "lichter": -0.5}, [0.0, 0.130556, 0.413101, 0.712745, 0.948324]),
]
MATRIX = ({"saettigung": -0.5, "waerme": 0.5}, [[0.642678, 0.379056, 0.038266], [0.1063, 0.8576, 0.0361], [0.099922, 0.336144, 0.503934]])


@pytest.mark.parametrize("werte,erwartet", TON)
def test_tonkurve_testwerte(werte, erwartet):
    a = Anpassung(**werte)
    assert [ton(a, v) for v in (0.1, 0.25, 0.5, 0.75, 0.9)] == pytest.approx(erwartet, abs=1e-6)


def test_farbmatrix_testwerte():
    assert farbmatrix(Anpassung(**MATRIX[0])) == [pytest.approx(r, abs=1e-6) for r in MATRIX[1]]


@pytest.mark.parametrize("feld", ["helligkeit", "kontrast", "schatten", "lichter"])
@pytest.mark.parametrize("wert", [-1, 1])
def test_tonkurve_bleibt_monoton_und_im_bereich(feld, wert):
    kurve = tonkurve(Anpassung(**{feld: wert}))
    assert kurve == sorted(kurve)
    assert 0 <= kurve[0] and kurve[-1] <= 255


def test_neutral_laesst_das_bild_unveraendert():
    bild = Image.new("RGB", (4, 4), (10, 120, 250))
    assert anwenden(bild, Anpassung(), 10) is bild


def test_schwarzweiss_macht_grau_und_waerme_faerbt_warm():
    bild = Image.new("RGB", (4, 4), (200, 80, 40))
    r, g, b = anwenden(bild, Anpassung(saettigung=-1), 10).getpixel((1, 1))
    assert r == g == b
    r, g, b = anwenden(Image.new("RGB", (4, 4), (128, 128, 128)), Anpassung(waerme=1), 10).getpixel((1, 1))
    assert r > g > b


def test_farbmatrix_begrenzt_auf_0_bis_255():
    bild = Image.new("RGB", (2, 2), (250, 250, 5))
    r, g, b = anwenden(bild, Anpassung(saettigung=1, waerme=1), 10).getpixel((0, 0))
    assert r == 255 and b == 0


def test_schaerfe_verstaerkt_kanten():
    bild = Image.new("RGB", (40, 10), (100, 100, 100))
    bild.paste((160, 160, 160), (20, 0, 40, 10))
    scharf = anwenden(bild, Anpassung(schaerfe=1), 10)
    assert scharf.getpixel((19, 5))[0] < 100 and scharf.getpixel((20, 5))[0] > 160
    assert scharf.getpixel((2, 5)) == (100, 100, 100)
