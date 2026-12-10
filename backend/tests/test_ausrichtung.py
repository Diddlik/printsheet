import pytest

from app.ausrichtung import ausrichten
from app.domain import Vorlage

GESICHT = {"x": 1800, "y": 1500, "w": 400, "h": 500, "augen": [[1900, 1700], [2100, 1700]]}
PASS_DE = Vorlage(name="Pass", form="rechteck", breite_mm=35, hoehe_mm=45, regel="pass_de")
BEWERBUNG = Vorlage(name="Bewerbung", form="rechteck", breite_mm=40, hoehe_mm=60, regel="bewerbung")
QUADRAT = Vorlage(name="Quadrat", form="rechteck", breite_mm=50, hoehe_mm=50, regel="mittig")


def werte(a):
    return a.cx, a.cy, a.skala, a.winkel


def test_mittig_setzt_gesichtsmitte_ins_zentrum_mit_32_prozent_breite():
    assert werte(ausrichten(QUADRAT, 4000, 4000, GESICHT)) == pytest.approx((2000, 1750, 25, 0))


def test_pass_de_kopfhoehe_34_mm_und_augen_bei_48_prozent():
    a = ausrichten(PASS_DE, 4000, 4000, GESICHT)

    # Kopf 1,45 × 500 px = 725 px auf 34 mm; oberer Rand 22,5 mm über cy
    assert a.skala == pytest.approx(725 / 34)
    assert (1700 - (a.cy - 22.5 * a.skala)) / a.skala == pytest.approx(0.48 * 45)
    assert a.cx == 2000


def test_bewerbung_kopf_45_prozent_und_gesichtsmitte_bei_40_prozent():
    a = ausrichten(BEWERBUNG, 4000, 4000, GESICHT)

    assert 725 / a.skala == pytest.approx(0.45 * 60)
    assert (1750 - (a.cy - 30 * a.skala)) / a.skala == pytest.approx(0.40 * 60)
    assert a.cx == 2000


def test_ohne_gesicht_zentriert_und_so_gross_wie_moeglich():
    assert werte(ausrichten(PASS_DE, 3000, 2000, None)) == pytest.approx((1500, 1000, 2000 / 45, 0))


def test_ausschnitt_am_rand_wird_ins_foto_verschoben():
    am_rand = {**GESICHT, "x": 0}  # Mitte x = 200, halbe Breite = 25 mm × 25 px = 625 px

    assert werte(ausrichten(QUADRAT, 4000, 4000, am_rand)) == pytest.approx((625, 1750, 25, 0))


def test_zu_grosser_ausschnitt_wird_verkleinert():
    klein = {"x": 300, "y": 250, "w": 400, "h": 500, "augen": [[400, 450], [600, 450]]}

    # 50 mm × 25 px = 1250 px > 1000 px Foto, also skala 20 und mittig
    assert werte(ausrichten(QUADRAT, 1000, 1000, klein)) == pytest.approx((500, 500, 20, 0))
