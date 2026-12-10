# printsheet

Web-App: Fotos in Vorlagen zuschneiden und als druckfertigen Bogen in Originalauflösung exportieren. Anforderungen: `REQUIREMENTS.md`.

## Lokal entwickeln

Backend (Python 3.12+):

```sh
cd backend
python -m venv .venv
.venv/Scripts/pip install -r requirements-dev.txt   # Linux/macOS: .venv/bin/pip
.venv/Scripts/python -m pytest
DATA_DIR=../data .venv/Scripts/python -m uvicorn app.main:app --reload --port 8000
```

Frontend (Node 22), Vite leitet `/api` an `localhost:8000` weiter:

```sh
cd frontend
npm install
npm run dev      # http://localhost:5173
npm test
npm run build    # danach liefert das Backend frontend/dist unter / aus
```

## Docker

GitHub Actions baut bei jedem Push auf `main` das Image `ghcr.io/diddlik/printsheet:latest`. Auf dem Ubuntu-Host mit Intel-GPU reicht die `docker-compose.yml`:

```sh
docker compose pull && docker compose up -d
```

Die App läuft dann unter `http://<server-ip>:8080`. Einen anderen Port setzt `PRINTSHEET_PORT` in einer `.env` neben der `docker-compose.yml`. Daten liegen in `./data`. `/dev/dri` wird für die Freistellung per OpenVINO durchgereicht. `GET /api/health` meldet unter `gpu`, ob `GPU` oder `CPU` genutzt wird.
