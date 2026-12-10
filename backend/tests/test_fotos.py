import io
import os
import threading
import time
import uuid

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import fotos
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


def test_fremde_sitzung_bekommt_404(client):
    foto = hochladen(client, bild()).json()
    fremd = {"X-Sitzung": str(uuid.uuid4())}

    assert client.get(f"/api/fotos/{foto['id']}", headers=fremd).status_code == 404
    assert client.get(f"/api/fotos/{foto['id']}/vorschau", headers=fremd).status_code == 404


@pytest.mark.parametrize("sitzung", ["../../etc", "..", "abc", ""])
def test_ungueltige_sitzung_wird_abgewiesen(client, tmp_path, sitzung):
    assert hochladen(client, bild(), sitzung=sitzung).status_code == 400
    assert client.get(f"/api/fotos/{uuid.uuid4()}", headers={"X-Sitzung": sitzung}).status_code == 400
    assert not (tmp_path / "fotos").exists() or list((tmp_path / "fotos").iterdir()) == []


def test_ungueltige_foto_id_wird_abgewiesen(client):
    hochladen(client, bild())

    assert client.get("/api/fotos/..%2F..%2Fx", headers={"X-Sitzung": SITZUNG}).status_code in (400, 404)
    assert client.get("/api/fotos/keine-uuid", headers={"X-Sitzung": SITZUNG}).status_code == 400


@pytest.mark.parametrize("daten", [b"kein bild", bild(format="GIF")], ids=["text", "gif"])
def test_kein_erlaubtes_bild_gibt_415(client, tmp_path, daten):
    assert hochladen(client, daten).status_code == 415
    assert not (tmp_path / "fotos" / SITZUNG).exists()


def test_datei_ueber_60_mb_wird_abgewiesen(client, tmp_path):
    zu_gross = bild() + b"\0" * (60 * 1024 * 1024)

    assert hochladen(client, zu_gross).status_code == 413
    assert not (tmp_path / "fotos" / SITZUNG).exists()


def test_nach_upload_hook_laeuft_im_hintergrund_und_kann_foto_aendern(client, monkeypatch):
    fertig = threading.Event()
    threads = []

    def freistellen(foto):
        threads.append(threading.current_thread())
        assert Image.open(foto.arbeitskopie).size == (400, 200)
        foto.freistellung = "fertig"
        foto.speichern()
        fertig.set()

    monkeypatch.setattr(fotos, "nach_upload", [freistellen])

    foto = hochladen(client, bild()).json()

    assert fertig.wait(5)
    assert threads[0] is not threading.main_thread()
    aktuell = client.get(f"/api/fotos/{foto['id']}", headers={"X-Sitzung": SITZUNG}).json()
    assert aktuell["freistellung"] == "fertig"


def test_aufraeumen_loescht_fotos_aelter_als_24_stunden(client, tmp_path):
    alt = hochladen(client, bild()).json()["id"]
    neu = hochladen(client, bild()).json()["id"]
    vor_25_stunden = time.time() - 25 * 3600
    for datei in (tmp_path / "fotos" / SITZUNG / alt).iterdir():
        os.utime(datei, (vor_25_stunden, vor_25_stunden))

    fotos.aufraeumen(tmp_path / "fotos")

    assert client.get(f"/api/fotos/{alt}", headers={"X-Sitzung": SITZUNG}).status_code == 404
    assert client.get(f"/api/fotos/{neu}", headers={"X-Sitzung": SITZUNG}).status_code == 200


def test_aufraeumen_entfernt_leere_sitzungen_und_verkraftet_fehlenden_ordner(client, tmp_path):
    fotos.aufraeumen(tmp_path / "fotos")
    hochladen(client, bild())

    fotos.aufraeumen(tmp_path / "fotos", max_alter_s=-1)

    assert list((tmp_path / "fotos").iterdir()) == []


@pytest.mark.parametrize("format,name", [("PNG", "foto.png"), ("HEIF", "IMG_0001.HEIC")])
def test_upload_png_und_heic(client, format, name):
    antwort = hochladen(client, bild(format=format, groesse=(300, 100)), name=name)

    assert antwort.status_code == 200
    assert antwort.json()["breite_px"] == 300


def test_aktualisieren_aendert_nur_genannte_felder(tmp_path):
    import threading
    from app.fotos import Foto

    foto = Foto(id="x", breite_px=10, hoehe_px=10, vorschau_skala=1.0, ordner=tmp_path)
    foto.speichern()
    andere = Foto.laden(tmp_path)

    t = [threading.Thread(target=foto.aktualisieren, kwargs={"gesicht": {"x": 1}}),
         threading.Thread(target=andere.aktualisieren, kwargs={"freistellung": "fertig"})]
    for th in t: th.start()
    for th in t: th.join()

    ergebnis = Foto.laden(tmp_path)
    assert ergebnis.gesicht == {"x": 1}
    assert ergebnis.freistellung == "fertig"
