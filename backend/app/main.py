import os
from pathlib import Path

from fastapi import FastAPI


def gpu_provider() -> str:
    """'GPU', wenn OpenVINO eine GPU sieht und der OpenVINO-Provider da ist, sonst 'CPU' (ADR 0001)."""
    try:
        import onnxruntime
        import openvino

        if "OpenVINOExecutionProvider" in onnxruntime.get_available_providers() and any(
            d.startswith("GPU") for d in openvino.Core().available_devices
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
        return {"ok": True, "gpu": gpu}

    return app


app = create_app()
