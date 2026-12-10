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


def test_liefert_gebautes_frontend_unter_wurzel_aus(tmp_path, monkeypatch):
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<title>printsheet</title>", encoding="utf-8")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("FRONTEND_DIST", str(dist))
    client = TestClient(create_app())

    antwort = client.get("/")

    assert antwort.status_code == 200
    assert "<title>printsheet</title>" in antwort.text
    assert client.get("/api/health").json()["ok"] is True
