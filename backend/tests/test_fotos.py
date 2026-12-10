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
