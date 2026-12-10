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
    [{"breite_mm": 0}, {"hoehe_mm": -5}, {"eckenradius_mm": 15.1}, {"eckenradius_mm": -1}],
)
def test_ungueltige_vorlage_wird_abgelehnt(client, aenderung):
    antwort = client.post("/api/vorlagen", json={**EIGENE, **aenderung})

    assert antwort.status_code == 422


def test_eckenradius_genau_halbe_kurze_seite_ist_erlaubt(client):
    assert client.post("/api/vorlagen", json={**EIGENE, "eckenradius_mm": 15}).status_code == 201
