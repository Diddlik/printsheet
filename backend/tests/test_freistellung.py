import io
import threading
import time
import uuid

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import fotos, freistellung
from app.fotos import Foto
from app.domain import Hintergrund
from app.freistellung import hintergrund_anwenden
from app.main import create_app

ROT, BLAU = (255, 0, 0), (0, 0, 255)


def person_links():
    """4×1-Bild: links 2 px Person (rot), rechts 2 px Hintergrund (blau)."""
    rgb = Image.new("RGB", (4, 1), BLAU)
    rgb.paste(ROT, (0, 0, 2, 1))
    freistellung = Image.new("L", (4, 1), 0)
    freistellung.paste(255, (0, 0, 2, 1))
    return rgb, freistellung


def pixel(bild):
    return [bild.getpixel((x, 0)) for x in range(bild.width)]


def test_original_laesst_bild_unveraendert():
    rgb, freistellung = person_links()

    ergebnis = hintergrund_anwenden(rgb, freistellung, Hintergrund(art="original"), skala=1)

    assert ergebnis.mode == "RGBA"
    assert pixel(ergebnis) == [(*ROT, 255)] * 2 + [(*BLAU, 255)] * 2


def test_farbe_ersetzt_hintergrund():
    rgb, freistellung = person_links()

    ergebnis = hintergrund_anwenden(rgb, freistellung, Hintergrund(art="farbe", farbe="#00ff00", kante_mm=0), skala=1)

    assert pixel(ergebnis) == [(*ROT, 255)] * 2 + [(0, 255, 0, 255)] * 2


def test_transparent_macht_hintergrund_durchsichtig():
    rgb, freistellung = person_links()

    ergebnis = hintergrund_anwenden(rgb, freistellung, Hintergrund(art="transparent", kante_mm=0), skala=1)

    assert [p[3] for p in pixel(ergebnis)] == [255, 255, 0, 0]
    assert pixel(ergebnis)[:2] == [(*ROT, 255)] * 2


def test_unscharf_weicht_nur_den_hintergrund_auf():
    rgb = Image.new("RGB", (21, 1), BLAU)
    rgb.paste(ROT, (10, 0, 11, 1))  # rote Linie im Hintergrund, Person ist Pixel 0
    rgb.putpixel((0, 0), (0, 255, 0))
    freistellung = Image.new("L", (21, 1), 0)
    freistellung.putpixel((0, 0), 255)

    ergebnis = hintergrund_anwenden(rgb, freistellung, Hintergrund(art="unscharf", staerke=3, kante_mm=0), skala=1)

    assert ergebnis.getpixel((0, 0)) == (0, 255, 0, 255)
    rot, _, blau, alpha = ergebnis.getpixel((10, 0))
    assert 0 < rot < 255 and blau > 0 and alpha == 255
    assert ergebnis.getpixel((11, 0))[0] > 0


def test_kante_macht_den_rand_der_freistellung_weich_in_mm():
    rgb = Image.new("RGB", (20, 1), BLAU)
    rgb.paste(ROT, (0, 0, 10, 1))
    freistellung = Image.new("L", (20, 1), 0)
    freistellung.paste(255, (0, 0, 10, 1))
    hg = Hintergrund(art="farbe", farbe="#00ff00", kante_mm=1)

    hart = hintergrund_anwenden(rgb, freistellung, hg.model_copy(update={"kante_mm": 0}), skala=2)
    weich = hintergrund_anwenden(rgb, freistellung, hg, skala=2)

    assert [p[:3] for p in pixel(hart)[9:11]] == [ROT, (0, 255, 0)]
    _, gruen_links, _, _ = weich.getpixel((9, 0))  # Person bekommt etwas vom neuen Hintergrund
    _, gruen_rechts, blau_rechts, _ = weich.getpixel((10, 0))  # alter Hintergrund scheint etwas durch
    assert 0 < gruen_links < 255 and 0 < blau_rechts and gruen_rechts < 255
    assert weich.getpixel((0, 0))[:3] == ROT and weich.getpixel((19, 0))[:3] == (0, 255, 0)


def test_kante_ist_standardmaessig_0_3_mm():
    assert Hintergrund().kante_mm == 0.3


def test_unbekannte_art_gibt_fehler():
    rgb, freistellung = person_links()

    with pytest.raises(ValueError):
        hintergrund_anwenden(rgb, freistellung, Hintergrund.model_construct(art="bild"), skala=1)


# --- BiRefNet: Vor- und Nachverarbeitung ----------------------------------------


def test_vorbereiten_skaliert_auf_1024_teilt_durch_maximum_und_normalisiert():
    bild = Image.new("RGB", (300, 200), (100, 100, 100))  # Maximum 100 → alle Pixel 1.0

    tensor = freistellung.vorbereiten(bild)

    assert tensor.shape == (1, 3, 1024, 1024) and tensor.dtype == np.float32
    erwartet = [(1 - 0.485) / 0.229, (1 - 0.456) / 0.224, (1 - 0.406) / 0.225]
    assert tensor[0, :, 500, 500] == pytest.approx(erwartet, rel=1e-5)


def test_auswerten_sigmoid_min_max_und_zurueck_auf_die_originalgroesse():
    logits = np.full((1024, 1024), -10, dtype=np.float32)
    logits[:, 512:] = 10  # rechte Hälfte Person
    logits[0, 0] = -20  # Minimum → 0

    ergebnis = freistellung.auswerten(logits, (40, 20))

    assert (ergebnis.mode, ergebnis.size) == ("L", (40, 20))
    assert ergebnis.getpixel((5, 10)) <= 1
    assert ergebnis.getpixel((35, 10)) == 255


def test_auswerten_bei_gleichen_logits_ohne_division_durch_null():
    ergebnis = freistellung.auswerten(np.zeros((1024, 1024), dtype=np.float32), (4, 4))

    assert ergebnis.getextrema() == (0, 0)


# --- Warteschlange und API ----------------------------------------------------

SITZUNG = {"X-Sitzung": str(uuid.uuid4())}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setattr(fotos, "nach_upload", [freistellung.einplanen])
    return TestClient(create_app())


def hochladen(client, groesse=(40, 20)):
    puffer = io.BytesIO()
    Image.new("RGB", groesse, "red").save(puffer, format="PNG")
    return client.post("/api/fotos", files={"datei": ("f.png", puffer.getvalue())}, headers=SITZUNG).json()


def warten(bedingung):
    for _ in range(100):
        if bedingung():
            return True
        time.sleep(0.05)
    return False


def status(client, foto_id):
    return client.get(f"/api/fotos/{foto_id}", headers=SITZUNG).json()["freistellung"]


def test_freistellung_wird_nach_upload_berechnet(client, monkeypatch):
    groessen = []

    def fake(bild):
        groessen.append(bild.size)
        return Image.new("L", bild.size, 255)

    monkeypatch.setattr(freistellung, "modell", fake)

    foto = hochladen(client, (3200, 2000))

    assert warten(lambda: status(client, foto["id"]) == "fertig")
    assert groessen == [(3200, 2000)]
    antwort = client.get(f"/api/fotos/{foto['id']}/freistellung", headers=SITZUNG)
    assert antwort.status_code == 200
    assert antwort.headers["content-type"] == "image/png"
    freistellung_png = Image.open(io.BytesIO(antwort.content))
    assert (freistellung_png.size, freistellung_png.mode) == ((1600, 1000), "L")


def test_hook_kehrt_sofort_zurueck(tmp_path, monkeypatch):
    weiter = threading.Event()

    def langsam(bild):
        weiter.wait(5)
        return Image.new("L", bild.size, 255)

    monkeypatch.setattr(freistellung, "modell", langsam)
    Image.new("RGB", (40, 20)).save(tmp_path / "arbeitskopie.png")
    foto = Foto("x", 40, 20, 1.0, ordner=tmp_path)
    foto.speichern()

    start = time.monotonic()
    freistellung.einplanen(foto)

    assert time.monotonic() - start < 0.5
    assert warten(lambda: Foto.laden(tmp_path).freistellung == "laeuft")
    weiter.set()
    assert warten(lambda: Foto.laden(tmp_path).freistellung == "fertig")


def test_nur_ein_job_gleichzeitig(client, monkeypatch):
    laufend, maximal = [0], [0]
    lock = threading.Lock()

    def zaehlend(bild):
        with lock:
            laufend[0] += 1
            maximal[0] = max(maximal[0], laufend[0])
        time.sleep(0.1)
        with lock:
            laufend[0] -= 1
        return Image.new("L", bild.size, 255)

    monkeypatch.setattr(freistellung, "modell", zaehlend)
    ids = [hochladen(client)["id"] for _ in range(3)]

    assert all(warten(lambda i=i: status(client, i) == "fertig") for i in ids)
    assert maximal[0] == 1


def test_fehler_im_modell_setzt_status_fehler(client, monkeypatch):
    def kaputt(bild):
        raise RuntimeError("GPU weg")

    monkeypatch.setattr(freistellung, "modell", kaputt)

    foto = hochladen(client)

    assert warten(lambda: status(client, foto["id"]) == "fehler")
    assert client.get(f"/api/fotos/{foto['id']}/freistellung", headers=SITZUNG).status_code == 404


@pytest.mark.parametrize("stand", ["wartet", "laeuft"])
def test_beim_start_kommen_unfertige_freistellungen_wieder_in_die_warteschlange(tmp_path, monkeypatch, stand):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setattr(freistellung, "modell", lambda bild: Image.new("L", bild.size, 255))
    ordner = tmp_path / "fotos" / str(uuid.uuid4()) / str(uuid.uuid4())
    ordner.mkdir(parents=True)
    Image.new("RGB", (40, 20)).save(ordner / "arbeitskopie.png")
    Foto(ordner.name, 40, 20, 1.0, freistellung=stand, ordner=ordner).speichern()

    create_app()

    assert warten(lambda: Foto.laden(ordner).freistellung == "fertig")
