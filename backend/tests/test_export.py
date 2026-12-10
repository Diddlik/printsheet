import io
import json
import os
import re
import time
import uuid

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import fotos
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


def halbe_halbe():
    """Links rot, rechts blau."""
    bild = flaeche("red")
    bild.paste((0, 0, 255), (500, 0, 1000, 800))
    return bild


def test_drehung_im_uhrzeigersinn_bringt_linke_haelfte_nach_oben(client):
    m = motiv(hochladen(client, halbe_halbe()), winkel=90)

    bild = motiv_png(client, m)

    assert bild.size == (200, 160)
    assert bild.getpixel((100, 10)) == (255, 0, 0, 255)
    assert bild.getpixel((100, 150)) == (0, 0, 255, 255)


def test_kreis_ist_aussen_transparent_mit_glatter_kante(client):
    m = motiv(hochladen(client, flaeche("red")), form="kreis", breite_mm=10, hoehe_mm=10)

    alpha = motiv_png(client, m).getchannel("A")

    assert alpha.size == (200, 200)
    assert alpha.getpixel((0, 0)) == 0
    assert alpha.getpixel((199, 199)) == 0
    assert alpha.getpixel((100, 100)) == 255
    assert alpha.getpixel((100, 2)) == 255
    assert [a for a in alpha.getdata() if 0 < a < 255]  # Kante geglättet, nicht treppig


def test_rechteck_mit_eckenradius_hat_runde_ecken(client):
    m = motiv(hochladen(client, flaeche("red")), eckenradius_mm=2)

    alpha = motiv_png(client, m).getchannel("A")

    assert alpha.getpixel((0, 0)) == 0
    assert alpha.getpixel((5, 5)) == 0  # innerhalb von 40 px Radius, außerhalb des Bogens
    assert alpha.getpixel((100, 0)) == 255
    assert alpha.getpixel((0, 80)) == 255


def test_rechteck_ohne_eckenradius_ist_voll_deckend(client):
    m = motiv(hochladen(client, flaeche("red")))

    assert motiv_png(client, m).getchannel("A").getextrema() == (255, 255)


def nah(pixel, farbe, toleranz=3):
    return all(abs(a - b) <= toleranz for a, b in zip(pixel, farbe))


ROT, WEISS, GRAU = (255, 0, 0), (255, 255, 255), (192, 192, 192)


def test_bogen_jpg_hat_dpi_des_motivs_und_exakte_masse(client):
    m = motiv(hochladen(client, flaeche("red")), skala=20, form="kreis", breite_mm=10, hoehe_mm=10)

    antwort = export(client, [m], [("m1", 10, 20)])

    assert antwort.headers["content-type"] == "image/jpeg"
    assert antwort.headers["X-Dpi"] == "508"
    assert json.loads(antwort.headers["X-Warnungen"]) == []
    bild = Image.open(io.BytesIO(antwort.content))
    assert bild.size == (2000, 3000)  # 100×150 mm bei 20 px/mm
    assert bild.info["dpi"] == pytest.approx((508, 508), abs=0.5)
    assert nah(bild.getpixel((300, 500)), ROT)  # Kreismitte
    assert nah(bild.getpixel((202, 402)), WEISS)  # Ecke außerhalb des Kreises
    assert nah(bild.getpixel((100, 100)), WEISS)  # leerer Bogen


def test_schwaches_motiv_wird_hochgerechnet_und_gewarnt(client):
    scharf = motiv(hochladen(client, flaeche("red")), skala=20)
    schwach = motiv(hochladen(client, flaeche("blue")), skala=5) | {"id": "m2"}

    antwort = export(client, [scharf, schwach], [("m1", 10, 10), ("m2", 30, 10)])

    assert antwort.headers["X-Dpi"] == "508"
    warnungen = json.loads(antwort.headers["X-Warnungen"])
    assert len(warnungen) == 1 and "m2" in warnungen[0] and "127" in warnungen[0]
    bild = Image.open(io.BytesIO(antwort.content))
    assert nah(bild.getpixel((601, 201)), (0, 0, 255))  # links oben im 10×8-mm-Feld ab (600, 200)
    assert nah(bild.getpixel((798, 358)), (0, 0, 255))  # rechts unten
    assert nah(bild.getpixel((801, 361)), WEISS)


def test_dpi_hoechstens_1200(client):
    m = motiv(hochladen(client, flaeche("red")), skala=100)

    antwort = export(client, [m], [("m1", 2, 2)], bogen=(20, 20))

    assert antwort.headers["X-Dpi"] == "1200"
    assert Image.open(io.BytesIO(antwort.content)).size == (945, 945)


def test_schnittlinie_liegt_mittig_auf_der_formkante(client):
    m = motiv(hochladen(client, flaeche("red")), skala=20)

    ohne = Image.open(io.BytesIO(export(client, [m], [("m1", 10, 20)]).content))
    mit = Image.open(io.BytesIO(export(client, [m], [("m1", 10, 20)], schnittlinie=True).content))

    # linke Kante bei x = 200 px, Linie 0,25 mm = 5 px breit
    assert nah(ohne.getpixel((199, 450)), WEISS)
    assert nah(mit.getpixel((199, 450)), GRAU, 10)
    assert nah(mit.getpixel((200, 450)), GRAU, 10)
    assert nah(mit.getpixel((195, 450)), WEISS)
    assert nah(mit.getpixel((205, 450)), ROT)


def test_schnittmarken_an_den_ecken_ausserhalb_des_motivs(client):
    m = motiv(hochladen(client, flaeche("red")), skala=20)

    ohne = Image.open(io.BytesIO(export(client, [m], [("m1", 10, 20)]).content))
    mit = Image.open(io.BytesIO(export(client, [m], [("m1", 10, 20)], schnittmarken=True).content))

    # Ecke links oben bei (200, 400): Marke 1–3 mm links davon auf der Kantenlinie
    assert nah(ohne.getpixel((160, 400)), WEISS)
    assert max(mit.getpixel((160, 400))) < 60
    assert nah(mit.getpixel((205, 405)), ROT)


def test_pdf_hat_seitengroesse_exakt_in_mm_und_bild_ohne_neuberechnung(client):
    m = motiv(hochladen(client, flaeche("red")), skala=20)

    antwort = export(client, [m], [("m1", 10, 20)], format="pdf", bogen=(101.3, 150))

    assert antwort.headers["content-type"] == "application/pdf"
    pdf = antwort.content
    breite, hoehe = map(float, re.search(rb"/MediaBox \[\s*0 0 ([\d.]+) ([\d.]+)\s*\]", pdf).groups())
    assert breite / 72 * 25.4 == pytest.approx(101.3, abs=0.01)
    assert hoehe / 72 * 25.4 == pytest.approx(150, abs=0.01)
    assert b"/Width 2026" in pdf and b"/Height 3000" in pdf


def freistellung_setzen(tmp_path, foto_id, freistellung):
    freistellung.save(tmp_path / "fotos" / SITZUNG / foto_id / "freistellung.png")


def linke_haelfte_person():
    freistellung = Image.new("L", (1000, 800), 0)
    freistellung.paste(255, (0, 0, 500, 800))
    return freistellung


def test_transparenter_hintergrund_im_motiv_png(client, tmp_path):
    foto_id = hochladen(client, halbe_halbe())
    freistellung_setzen(tmp_path, foto_id, linke_haelfte_person())

    bild = motiv_png(client, motiv(foto_id, hintergrund={"art": "transparent"}))

    assert bild.getpixel((50, 80)) == (255, 0, 0, 255)
    assert bild.getpixel((150, 80))[3] == 0


def test_transparent_wird_auf_dem_bogen_weiss(client, tmp_path):
    foto_id = hochladen(client, halbe_halbe())
    freistellung_setzen(tmp_path, foto_id, linke_haelfte_person())
    m = motiv(foto_id, hintergrund={"art": "transparent"})

    bild = Image.open(io.BytesIO(export(client, [m], [("m1", 10, 20)]).content))

    assert nah(bild.getpixel((250, 480)), ROT)
    assert nah(bild.getpixel((350, 480)), WEISS)


def test_farbe_ersetzt_hintergrund(client, tmp_path):
    foto_id = hochladen(client, halbe_halbe())
    freistellung_setzen(tmp_path, foto_id, linke_haelfte_person())

    bild = motiv_png(client, motiv(foto_id, hintergrund={"art": "farbe", "farbe": "#00ff00"}))

    assert bild.getpixel((50, 80)) == (255, 0, 0, 255)
    assert bild.getpixel((150, 80)) == (0, 255, 0, 255)


def test_unschaerfe_staerke_ist_in_mm_unabhaengig_von_der_aufloesung(client, tmp_path):
    foto_id = hochladen(client, halbe_halbe())
    freistellung_setzen(tmp_path, foto_id, Image.new("L", (1000, 800), 0))  # alles Hintergrund
    hg = {"art": "unscharf", "staerke": 1}  # 1 mm

    grob = motiv_png(client, motiv(foto_id, skala=20, hintergrund=hg))  # Kante bei x = 100
    fein = motiv_png(client, motiv(foto_id, skala=40, hintergrund=hg))  # Kante bei x = 200

    # 0,5 mm rechts der Kante: deutlich gemischt und bei beiden Auflösungen gleich
    assert 30 < grob.getpixel((110, 80))[0] < 225
    assert nah(grob.getpixel((110, 80)), fein.getpixel((220, 160)), 12)


def test_ohne_fertige_freistellung_nur_original(client):
    m = motiv(hochladen(client, flaeche("red")), hintergrund={"art": "transparent"})

    antwort = client.post("/api/export/motiv", json={"motiv": m}, headers=H)

    assert antwort.status_code == 409


def test_unbekanntes_motiv_in_kopien_ist_fehler(client):
    m = motiv(hochladen(client, flaeche("red")))

    antwort = client.post(
        "/api/export",
        json={"format": "jpg", "bogen": {"name": "B", "breite_mm": 100, "hoehe_mm": 150}, "motive": [m],
              "kopien": [{"motiv_id": "gibtsnicht", "x_mm": 0, "y_mm": 0}]},
        headers=H,
    )

    assert antwort.status_code == 422


def test_exporte_landen_auch_im_ordner_der_sitzung(client, tmp_path):
    m = motiv(hochladen(client, flaeche("red")))

    pdf = export(client, [m], [("m1", 10, 20)], format="pdf").content
    png = client.post("/api/export/motiv", json={"motiv": m}, headers=H).content

    gespeichert = sorted((tmp_path / "exporte" / SITZUNG).iterdir())
    assert sorted(d.suffix for d in gespeichert) == [".pdf", ".png"]
    assert {d.read_bytes() for d in gespeichert} == {pdf, png}


def test_aufraeumen_loescht_exporte_nach_24_stunden(client, tmp_path):
    export(client, [motiv(hochladen(client, flaeche("red")))], [("m1", 10, 20)])
    alt = next((tmp_path / "exporte" / SITZUNG).iterdir())
    vor_25_stunden = time.time() - 25 * 3600
    os.utime(alt, (vor_25_stunden, vor_25_stunden))

    fotos.aufraeumen(tmp_path)

    assert not (tmp_path / "exporte" / SITZUNG).exists()


def test_anpassung_wirkt_im_export(client):
    foto_id = hochladen(client, flaeche((200, 80, 40)))
    m = motiv(foto_id)
    m["anpassung"] = {"saettigung": -1}

    r, g, b, _ = motiv_png(client, m).getpixel((50, 50))

    assert r == g == b
