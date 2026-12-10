import io
import time
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import ausrichtung, fotos
from app.ausrichtung import ausrichten
from app.domain import Vorlage
from app.fotos import Foto
from app.main import create_app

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


def test_api_richtet_nach_gespeichertem_gesicht_aus(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    client = TestClient(create_app())
    sitzung = {"X-Sitzung": str(uuid.uuid4())}
    puffer = io.BytesIO()
    Image.new("RGB", (4000, 4000)).save(puffer, format="PNG")
    foto = client.post("/api/fotos", files={"datei": ("f.png", puffer.getvalue())}, headers=sitzung).json()
    Foto.laden(tmp_path / "fotos" / sitzung["X-Sitzung"] / foto["id"]).aktualisieren(gesicht=GESICHT)
    anfrage = {"foto_id": foto["id"], "vorlage": QUADRAT.model_dump()}

    antwort = client.post("/api/ausrichtung", json=anfrage, headers=sitzung)

    assert antwort.status_code == 200
    assert antwort.json() == pytest.approx({"cx": 2000, "cy": 1750, "skala": 25, "winkel": 0})
    fremde_sitzung = {"X-Sitzung": str(uuid.uuid4())}
    assert client.post("/api/ausrichtung", json=anfrage, headers=fremde_sitzung).status_code == 404


def test_api_erkennt_das_gesicht_selbst_wenn_der_hook_noch_nicht_fertig_ist(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setattr(ausrichtung, "gesicht_erkennen", lambda pfad: GESICHT)
    client = TestClient(create_app())
    sitzung = {"X-Sitzung": str(uuid.uuid4())}
    puffer = io.BytesIO()
    Image.new("RGB", (4000, 4000)).save(puffer, format="PNG")
    foto = client.post("/api/fotos", files={"datei": ("f.png", puffer.getvalue())}, headers=sitzung).json()
    assert foto["gesicht"] is None

    antwort = client.post("/api/ausrichtung", json={"foto_id": foto["id"], "vorlage": QUADRAT.model_dump()}, headers=sitzung)

    assert antwort.json() == pytest.approx({"cx": 2000, "cy": 1750, "skala": 25, "winkel": 0})
    assert client.get(f"/api/fotos/{foto['id']}", headers=sitzung).json()["gesicht"] == GESICHT


TESTFOTO = Path("F:/foto editr/20261209_191827.jpg")


@pytest.mark.skipif(not TESTFOTO.is_file(), reason="Testfoto mit Gesicht fehlt")
@pytest.mark.skipif(not Path(ausrichtung.MODELL_PFAD).is_file(), reason="YuNet-Modell fehlt (GESICHT_MODELL)")
def test_echtes_gesicht_wird_nach_upload_erkannt(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setattr(fotos, "nach_upload", [ausrichtung.gesicht_speichern])
    client = TestClient(create_app())
    sitzung = {"X-Sitzung": str(uuid.uuid4())}
    foto = client.post("/api/fotos", files={"datei": ("f.jpg", TESTFOTO.read_bytes())}, headers=sitzung).json()

    for _ in range(100):
        g = client.get(f"/api/fotos/{foto['id']}", headers=sitzung).json()["gesicht"]
        if g:
            break
        time.sleep(0.1)

    assert g, "kein Gesicht erkannt"
    assert 0 <= g["x"] < g["x"] + g["w"] <= foto["breite_px"]
    assert 0 <= g["y"] < g["y"] + g["h"] <= foto["hoehe_px"]
    for ax, ay in g["augen"]:
        assert g["x"] <= ax <= g["x"] + g["w"] and g["y"] <= ay <= g["y"] + g["h"] / 2 + g["h"] * 0.2
