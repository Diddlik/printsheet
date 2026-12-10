import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app import ausrichtung, export, fotos, freistellung, layout, listen  # noqa: F401  ausrichtung registriert sich an fotos.nach_upload

STANDARD_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


def gpu_provider() -> str:
    """'GPU', wenn der OpenVINO-Provider da ist und eine GPU sieht, sonst 'CPU' (ADR 0001).
    Fragt die in onnxruntime-openvino mitgelieferten OpenVINO-Bibliotheken, kein eigenes `openvino`-Paket."""
    try:
        import onnxruntime
        from onnxruntime.capi import _pybind_state

        if "OpenVINOExecutionProvider" in onnxruntime.get_available_providers() and any(
            d.startswith("GPU") for d in _pybind_state.get_available_openvino_device_ids()
        ):
            return "GPU"
    except Exception:
        pass
    return "CPU"


def create_app() -> FastAPI:
    app = FastAPI(title="printsheet")
    app.state.data_dir = Path(os.environ.get("DATA_DIR", "/data"))
    gpu = gpu_provider()

    @app.get("/api/health")
    def health():
        # Erkannt ist nicht gleich nutzbar: Sobald das Modell geladen ist, zählt das Gerät, auf dem es läuft.
        return {"ok": True, "gpu": freistellung.geraet or gpu}

    app.include_router(listen.router)
    app.include_router(layout.router)
    app.include_router(export.router)
    fotos.einbinden(app)
    freistellung.vorladen()
    freistellung.unfertige_einplanen(app.state.data_dir / "fotos")
    ausrichtung.einbinden(app)

    dist = Path(os.environ.get("FRONTEND_DIST", STANDARD_DIST))
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")

    return app


app = create_app()
