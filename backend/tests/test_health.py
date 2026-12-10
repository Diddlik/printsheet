from fastapi.testclient import TestClient

from app.main import create_app


def test_health_meldet_ok_und_gpu_provider(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    client = TestClient(create_app())

    antwort = client.get("/api/health")

    assert antwort.status_code == 200
    daten = antwort.json()
    assert daten["ok"] is True
    assert daten["gpu"] in ("GPU", "CPU")
