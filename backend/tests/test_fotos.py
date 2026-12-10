import io
import uuid

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.main import create_app

SITZUNG = str(uuid.uuid4())


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    return TestClient(create_app())


def bild(format="JPEG", groesse=(400, 200), orientierung=None):
    puffer = io.BytesIO()
    exif = Image.Exif()
    if orientierung:
        exif[0x0112] = orientierung
    Image.new("RGB", groesse, "red").save(puffer, format=format, exif=exif)
    return puffer.getvalue()


def hochladen(client, daten, sitzung=SITZUNG, name="foto.jpg"):
    return client.post("/api/fotos", files={"datei": (name, daten)}, headers={"X-Sitzung": sitzung})


def test_upload_jpg_wendet_exif_drehung_an(client):
    antwort = hochladen(client, bild(groesse=(400, 200), orientierung=6))

    assert antwort.status_code == 200
    foto = antwort.json()
    assert foto["breite_px"] == 200
    assert foto["hoehe_px"] == 400
    assert foto["vorschau_skala"] == 1
    assert foto["gesicht"] is None
    assert foto["freistellung"] == "wartet"
    assert client.get(f"/api/fotos/{foto['id']}", headers={"X-Sitzung": SITZUNG}).json() == foto


def test_grosses_foto_bekommt_verkleinerte_vorschau(client):
    foto = hochladen(client, bild(groesse=(3200, 2000))).json()

    assert foto["vorschau_skala"] == 0.5
    antwort = client.get(f"/api/fotos/{foto['id']}/vorschau", headers={"X-Sitzung": SITZUNG})
    assert antwort.status_code == 200
    assert antwort.headers["content-type"] == "image/jpeg"
    assert Image.open(io.BytesIO(antwort.content)).size == (1600, 1000)


def test_original_bleibt_unveraendert_gespeichert(client, tmp_path):
    daten = bild(groesse=(400, 200), orientierung=6)

    foto = hochladen(client, daten).json()

    ordner = tmp_path / "fotos" / SITZUNG / foto["id"]
    assert [p.read_bytes() for p in ordner.glob("original.*")] == [daten]
    assert Image.open(ordner / "arbeitskopie.png").size == (200, 400)


@pytest.mark.parametrize("format,name", [("PNG", "foto.png"), ("HEIF", "IMG_0001.HEIC")])
def test_upload_png_und_heic(client, format, name):
    antwort = hochladen(client, bild(format=format, groesse=(300, 100)), name=name)

    assert antwort.status_code == 200
    assert antwort.json()["breite_px"] == 300
