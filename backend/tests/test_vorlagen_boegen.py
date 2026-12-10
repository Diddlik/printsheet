import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    return TestClient(create_app())


def test_mitgelieferte_vorlagen(client):
    vorlagen = {v["id"]: v for v in client.get("/api/vorlagen").json()}

    assert vorlagen["pass_de"] == {
        "id": "pass_de",
        "name": "Pass DE 35×45",
        "form": "rechteck",
        "breite_mm": 35.0,
        "hoehe_mm": 45.0,
        "eckenradius_mm": 0.0,
        "regel": "pass_de",
        "eingebaut": True,
    }
    kurz = {(v["form"], v["breite_mm"], v["hoehe_mm"], v["regel"]) for v in vorlagen.values()}
    assert kurz == {
        ("rechteck", 35, 45, "pass_de"),
        ("rechteck", 40, 60, "bewerbung"),
        ("rechteck", 45, 60, "bewerbung"),
        ("kreis", 70, 70, "mittig"),
        ("rechteck", 50, 50, "mittig"),
    }
    assert all(v["eingebaut"] for v in vorlagen.values())


EIGENE = {"name": "Oval 30×40", "form": "oval", "breite_mm": 30, "hoehe_mm": 40}


def test_eigene_vorlage_anlegen_bleibt_gespeichert(client, tmp_path):
    antwort = client.post("/api/vorlagen", json={**EIGENE, "eingebaut": True})

    assert antwort.status_code == 201
    neu = antwort.json()
    assert neu["id"] and neu["eingebaut"] is False
    assert neu["regel"] == "mittig"
    neuer_client = TestClient(create_app())
    assert neu in neuer_client.get("/api/vorlagen").json()
    assert (tmp_path / "vorlagen.json").exists()


@pytest.mark.parametrize(
    "aenderung",
    [{"breite_mm": 0}, {"hoehe_mm": -5}, {"eckenradius_mm": 15.1}, {"eckenradius_mm": -1}, {"form": "kreis"}],
)
def test_ungueltige_vorlage_wird_abgelehnt(client, aenderung):
    antwort = client.post("/api/vorlagen", json={**EIGENE, **aenderung})

    assert antwort.status_code == 422


def test_eckenradius_genau_halbe_kurze_seite_ist_erlaubt(client):
    assert client.post("/api/vorlagen", json={**EIGENE, "eckenradius_mm": 15}).status_code == 201


def test_eigene_vorlage_aendern_und_loeschen(client):
    id_ = client.post("/api/vorlagen", json=EIGENE).json()["id"]

    geaendert = client.put(f"/api/vorlagen/{id_}", json={**EIGENE, "name": "Neu", "id": "x"})
    assert geaendert.status_code == 200
    assert geaendert.json()["id"] == id_ and geaendert.json()["name"] == "Neu"
    assert {"Neu"} == {v["name"] for v in client.get("/api/vorlagen").json() if v["id"] == id_}

    assert client.delete(f"/api/vorlagen/{id_}").status_code == 204
    assert id_ not in {v["id"] for v in client.get("/api/vorlagen").json()}


def test_mitgelieferte_vorlage_ist_geschuetzt(client):
    assert client.put("/api/vorlagen/pass_de", json=EIGENE).status_code == 409
    assert client.delete("/api/vorlagen/pass_de").status_code == 409
    assert "pass_de" in {v["id"] for v in client.get("/api/vorlagen").json()}


def test_unbekannte_vorlage_gibt_404(client):
    assert client.put("/api/vorlagen/gibtsnicht", json=EIGENE).status_code == 404
    assert client.delete("/api/vorlagen/gibtsnicht").status_code == 404


def test_mitgelieferte_boegen(client):
    boegen = client.get("/api/boegen").json()

    assert {(b["name"], b["breite_mm"], b["hoehe_mm"]) for b in boegen} == {
        ("10×15", 100, 150),
        ("13×18", 130, 180),
        ("A5", 148, 210),
        ("A4", 210, 297),
    }
    assert all(b["eingebaut"] for b in boegen)


def test_eigener_bogen_crud_und_schutz(client, tmp_path):
    bogen = {"name": "Quer", "breite_mm": 200, "hoehe_mm": 100}
    neu = client.post("/api/boegen", json=bogen)
    assert neu.status_code == 201
    id_ = neu.json()["id"]
    assert (tmp_path / "boegen.json").exists()

    assert client.put(f"/api/boegen/{id_}", json={**bogen, "name": "Neu"}).json()["name"] == "Neu"
    assert client.post("/api/boegen", json={**bogen, "breite_mm": 0}).status_code == 422

    eingebaut_id = client.get("/api/boegen").json()[0]["id"]
    assert client.put(f"/api/boegen/{eingebaut_id}", json=bogen).status_code == 409
    assert client.delete(f"/api/boegen/{eingebaut_id}").status_code == 409

    assert client.delete(f"/api/boegen/{id_}").status_code == 204
    assert len(client.get("/api/boegen").json()) == 4
