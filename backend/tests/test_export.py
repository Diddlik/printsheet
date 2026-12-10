import io
import json
import re
import uuid

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.main import create_app

SITZUNG = str(uuid.uuid4())
H = {"X-Sitzung": SITZUNG}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    return TestClient(create_app())


def koordinaten_bild(breite=1000, hoehe=800):
    """Jedes Pixel kodiert seine Position: R = x % 256, G = y % 256, B = 0."""
    daten = bytes(v for y in range(hoehe) for x in range(breite) for v in (x % 256, y % 256, 0))
    return Image.frombytes("RGB", (breite, hoehe), daten)


def flaeche(farbe, groesse=(1000, 800)):
    return Image.new("RGB", groesse, farbe)


def hochladen(client, bild):
    puffer = io.BytesIO()
    bild.save(puffer, "PNG")
    antwort = client.post("/api/fotos", files={"datei": ("f.png", puffer.getvalue())}, headers=H)
    assert antwort.status_code == 200
    return antwort.json()["id"]


def vorlage(form="rechteck", breite_mm=10, hoehe_mm=8, eckenradius_mm=0):
    return {"name": "T", "form": form, "breite_mm": breite_mm, "hoehe_mm": hoehe_mm, "eckenradius_mm": eckenradius_mm}


def motiv(foto_id, cx=500, cy=400, skala=20, winkel=0, hintergrund=None, **v):
    return {
        "id": "m1",
        "foto_id": foto_id,
        "vorlage": vorlage(**v),
        "ausschnitt": {"cx": cx, "cy": cy, "skala": skala, "winkel": winkel},
        "hintergrund": hintergrund or {"art": "original"},
        "anzahl": 1,
    }


def motiv_png(client, m):
    antwort = client.post("/api/export/motiv", json={"motiv": m}, headers=H)
    assert antwort.status_code == 200, antwort.text
    assert antwort.headers["content-type"] == "image/png"
    return Image.open(io.BytesIO(antwort.content))


def export(client, motive, kopien, format="jpg", bogen=(100, 150), schnittlinie=False, schnittmarken=False):
    antwort = client.post(
        "/api/export",
        json={
            "format": format,
            "bogen": {"name": "B", "breite_mm": bogen[0], "hoehe_mm": bogen[1]},
            "motive": motive,
            "kopien": [{"motiv_id": m, "x_mm": x, "y_mm": y} for m, x, y in kopien],
            "schnittlinie": {"an": schnittlinie, "farbe": "#c0c0c0", "staerke_mm": 0.25},
            "schnittmarken": {"an": schnittmarken},
        },
        headers=H,
    )
    assert antwort.status_code == 200, antwort.text
    return antwort


def test_motiv_png_ist_ausschnitt_1zu1_aus_dem_original(client):
    m = motiv(hochladen(client, koordinaten_bild()), cx=500, cy=400, skala=20)

    bild = motiv_png(client, m)

    assert bild.mode == "RGBA"
    assert bild.size == (200, 160)  # 10×8 mm · 20 px/mm, keine Verkleinerung
    assert bild.info["dpi"] == pytest.approx((508, 508), abs=0.01)
    # linke obere Ecke = Original (400, 320), rechte untere = (599, 479)
    assert bild.getpixel((0, 0)) == (400 % 256, 320 % 256, 0, 255)
    assert bild.getpixel((199, 159)) == (599 % 256, 479 % 256, 0, 255)
    assert bild.getpixel((57, 33)) == (457 % 256, 353 % 256, 0, 255)
