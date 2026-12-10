# 01 Grundgerüst: Backend, Frontend, Docker
Status: resolved
Type: task
Blocked by: –

Siehe `../spec.md` (Repo-Layout).
- `backend/` mit FastAPI-App, `GET /api/health`, `DATA_DIR` aus der Umgebung, pytest läuft (`backend/requirements.txt`, `backend/requirements-dev.txt`)
- `frontend/` mit Vite + Svelte 5 + TS + vitest. Die leere Seite „Foto-Druckbogen“ ruft `/api/health` auf. Vite leitet `/api` im Dev-Modus an das Backend weiter.
- Das Backend liefert `frontend/dist` unter `/` aus
- `Dockerfile` (mehrstufig) und `docker-compose.yml` (8080, `./data:/data`, `/dev/dri`). Basis Ubuntu 22.04 mit Intel-Compute-Runtime im „legacy“-Zweig für die UHD 630 (Gen9.5) und `onnxruntime-openvino`, siehe ADR 0001. Das Image muss lokal nicht gebaut werden, Dockerfile und Compose-Datei sollen aber stimmen. `/api/health.gpu` meldet, ob der OpenVINO-GPU-Provider verfügbar ist.
- Kurze `README.md`: lokal entwickeln, Docker starten

Fertig, wenn: `pytest` grün ist, `npm test` und `npm run build` im Ordner `frontend` grün sind.

## Answer
Backend (FastAPI, `/api/health` mit GPU-Erkennung über OpenVINO, Auslieferung von `frontend/dist`), Frontend (Vite 8 + Svelte 5 + TS + vitest) und Docker (Ubuntu 22.04, Python 3.12, Compute-Runtime legacy1 24.35.30872.22, onnxruntime-openvino 1.22.0 / openvino 2025.1.0) stehen.
Name laut Nachtrag: printsheet (Seitentitel, Compose-Service, Image). Pfad des Frontends per `FRONTEND_DIST` einstellbar.
