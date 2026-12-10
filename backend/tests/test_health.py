import sys
import types

import pytest
from fastapi.testclient import TestClient

from app.main import create_app, gpu_provider


def test_health_meldet_ok_und_gpu_provider(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    client = TestClient(create_app())

    antwort = client.get("/api/health")

    assert antwort.status_code == 200
    daten = antwort.json()
    assert daten["ok"] is True
    assert daten["gpu"] in ("GPU", "CPU")


def test_health_meldet_das_geraet_des_geladenen_modells(tmp_path, monkeypatch):
    """GPU erkannt, aber das Modell läuft dort nicht (UHD 630): health meldet dann CPU."""
    from app import freistellung, main

    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setattr(main, "gpu_provider", lambda: "GPU")
    monkeypatch.setattr(freistellung, "geraet", "CPU")

    assert TestClient(create_app()).get("/api/health").json()["gpu"] == "CPU"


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


def ort_attrappe(monkeypatch, providers, geraete):
    """Ersetzt onnxruntime durch eine Attrappe. Ein eigenes `openvino`-Paket gibt es nicht (Dockerfile)."""
    ort = types.ModuleType("onnxruntime")
    capi = types.ModuleType("onnxruntime.capi")
    state = types.ModuleType("onnxruntime.capi._pybind_state")
    ort.get_available_providers = lambda: providers
    state.get_available_openvino_device_ids = lambda: geraete
    ort.capi, capi._pybind_state = capi, state
    monkeypatch.setitem(sys.modules, "onnxruntime", ort)
    monkeypatch.setitem(sys.modules, "onnxruntime.capi", capi)
    monkeypatch.setitem(sys.modules, "onnxruntime.capi._pybind_state", state)
    monkeypatch.setitem(sys.modules, "openvino", None)


@pytest.mark.parametrize(
    "providers,geraete,erwartet",
    [
        (["OpenVINOExecutionProvider", "CPUExecutionProvider"], ["CPU", "GPU"], "GPU"),
        (["OpenVINOExecutionProvider", "CPUExecutionProvider"], ["CPU"], "CPU"),
        (["CPUExecutionProvider"], ["GPU"], "CPU"),
    ],
)
def test_gpu_erkennung_ueber_die_openvino_geraete_von_onnxruntime(monkeypatch, providers, geraete, erwartet):
    ort_attrappe(monkeypatch, providers, geraete)

    assert gpu_provider() == erwartet
