# Stufe 1: Frontend bauen
FROM node:22-bookworm-slim AS frontend
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stufe 2: Python-Runtime mit OpenVINO und Intel-Compute-Runtime (legacy, für UHD 630 / Gen9.5, siehe ADR 0001)
FROM ubuntu:22.04
ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    DATA_DIR=/data \
    FRONTEND_DIST=/app/frontend/dist

RUN apt-get update \
 && apt-get install -y --no-install-recommends software-properties-common gpg-agent ca-certificates wget ocl-icd-libopencl1 \
 && add-apt-repository -y ppa:deadsnakes/ppa \
 && apt-get update \
 && apt-get install -y --no-install-recommends python3.12 python3.12-venv \
 && rm -rf /var/lib/apt/lists/*

# Intel-Compute-Runtime, letzter Stand des legacy1-Zweigs (unterstützt Gen8–Gen11).
# Nur der OpenCL-Teil: Das GPU-Plugin von OpenVINO spricht die iGPU über OpenCL an. intel-level-zero-gpu-legacy1
# fehlt bewusst. Seine Abhängigkeiten löst apt unter jammy zwar auf (libc6 2.35, libstdc++6 12.3, igc-core
# aus diesem Ordner), aber ohne den Level-Zero-Loader (libze1/level-zero), den jammy nicht mitbringt, wird
# es nie geladen. Es wäre nur Ballast.
RUN mkdir /tmp/neo && cd /tmp/neo \
 && wget -q https://github.com/intel/intel-graphics-compiler/releases/download/igc-1.0.17537.20/intel-igc-core_1.0.17537.20_amd64.deb \
 && wget -q https://github.com/intel/intel-graphics-compiler/releases/download/igc-1.0.17537.20/intel-igc-opencl_1.0.17537.20_amd64.deb \
 && wget -q https://github.com/intel/compute-runtime/releases/download/24.35.30872.22/intel-opencl-icd-legacy1_24.35.30872.22_amd64.deb \
 && wget -q https://github.com/intel/compute-runtime/releases/download/24.35.30872.22/libigdgmm12_22.5.0_amd64.deb \
 && apt-get update && apt-get install -y --no-install-recommends ./*.deb \
 && rm -rf /tmp/neo /var/lib/apt/lists/*

WORKDIR /app
RUN python3.12 -m venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH
COPY backend/requirements.txt backend/requirements.txt
# Kein eigenes `openvino`-Paket: onnxruntime-openvino 1.22 bringt OpenVINO 2025.1 samt GPU-Plugin in
# onnxruntime/capi mit. Ein zweites Paket hieße doppelte Bibliotheken (~100 MB) und mögliche Versionskonflikte.
# Die GPU-Erkennung in /api/health fragt deshalb onnxruntime (get_available_openvino_device_ids).
RUN pip install --no-cache-dir -r backend/requirements.txt
# Freistellungs-Modell BiRefNet-portrait (rembg `birefnet-portrait`), Pfad änderbar über FREISTELLUNG_MODELL
RUN mkdir /models \
 && wget -q -O /models/birefnet-portrait.onnx https://github.com/danielgatis/rembg/releases/download/v0.0.0/BiRefNet-portrait-epoch_150.onnx \
 && echo "c3a64a6abf20250d090cd055f12a3b67  /models/birefnet-portrait.onnx" | md5sum -c -
ENV FREISTELLUNG_MODELL=/models/birefnet-portrait.onnx
# Gesichtserkennung YuNet (OpenCV Zoo), Pfad änderbar über GESICHT_MODELL
RUN mkdir -p /models \
 && wget -q -O /models/face_detection_yunet_2023mar.onnx https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx \
 && echo "4ae92eeb150c82ce15ac80738b3b8167  /models/face_detection_yunet_2023mar.onnx" | md5sum -c -
ENV GESICHT_MODELL=/models/face_detection_yunet_2023mar.onnx
COPY backend/app backend/app
COPY --from=frontend /src/frontend/dist frontend/dist

WORKDIR /app/backend
EXPOSE 8080
VOLUME /data
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
