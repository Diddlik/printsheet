# printsheet

Fotos in Vorlagen zuschneiden und als druckfertigen Bogen exportieren, in Originalauflösung. Zum Beispiel zwei Kreise mit 7 cm Durchmesser auf einem 10×15-Foto, Passbilder nach deutscher Vorgabe oder Bewerbungsfotos.

printsheet läuft als Docker-Container im Heimnetz und wird im Browser bedient, am PC wie am Handy. Es gibt kein Login und keine Cloud: Die Fotos bleiben auf deinem Server und werden nach 24 Stunden gelöscht.

![Bogen 13×18 mit vier Passbildern auf hellgrauem Hintergrund und einem Kreis](docs/screenshot-bogen.jpg)

![Editor mit Ausschnitt in Kreisform und Reglern für Helligkeit, Kontrast, Schatten, Wärme und Schärfe](docs/screenshot-editor.jpg)

## Funktionen

- **Hochladen** per Ziehen und Ablegen, Dateiauswahl oder direkt aus der Handykamera. JPG, PNG und HEIC, die EXIF-Drehung wird beachtet.
- **Vorlagen**: Pass DE 35×45, Bewerbung 40×60 und 45×60, Kreis Ø 70, Quadrat 50×50. Eigene Vorlagen als Rechteck (mit Eckenradius), Kreis oder Oval.
- **Bögen**: 10×15, 13×18, A5, A4 und eigene Formate, hochkant oder quer.
- **Automatischer Ausschnitt**: Das Gesicht wird erkannt und nach der Regel der Vorlage platziert, beim Pass mit Hilfslinien für Kopfhöhe und Augen.
- **Editor**: verschieben, zoomen und drehen mit Maus, Tastatur oder zwei Fingern. Die Auflösung in dpi ist immer sichtbar, unter 300 dpi gibt es eine Warnung.
- **Bild anpassen**: Helligkeit, Kontrast, Schatten, Lichter, Sättigung, Wärme und Schärfe, dazu Auto, Schwarzweiß und ein Vorher-Vergleich. Das Foto selbst bleibt unverändert.
- **Hintergrund ersetzen**: weiß, hellgrau, eigene Farbe, transparent oder unscharf, mit weicher Kante. Die Freistellung läuft lokal mit BiRefNet.
- **Layout**: Kopien werden automatisch verteilt und lassen sich von Hand verschieben. Verschiedene Fotos und Vorlagen passen auf einen Bogen. Rand und Abstand sind standardmäßig 3 mm, weniger ist mit Warnung erlaubt.
- **Export** als JPG oder PDF in der Auflösung des schärfsten Motivs (bis 1200 dpi), wahlweise mit Schnittlinie und Schnittmarken. Einzelne Motive auch als PNG.
- **Rückgängig und Wiederholen** für alle Schritte. Die Sitzung übersteht ein Neuladen der Seite.

## Installation

Voraussetzung ist ein Linux-Host mit Docker und Docker Compose. GitHub Actions baut das Image bei jedem Push auf `main` und bei jedem Release und legt es unter `ghcr.io/diddlik/printsheet` ab.

```sh
mkdir printsheet && cd printsheet
curl -fsSLO https://raw.githubusercontent.com/Diddlik/printsheet/main/docker-compose.yml
docker compose up -d
```

Die App ist dann unter `http://<server-ip>:8080` erreichbar. Ein Update holt man mit:

```sh
docker compose pull && docker compose up -d
```

Ein fester Stand statt `latest` ist mit dem Release-Tag möglich, zum Beispiel `ghcr.io/diddlik/printsheet:v1.0.0`.

### Einstellungen

| Variable | Standard | Bedeutung |
| --- | --- | --- |
| `PRINTSHEET_PORT` | `8080` | Port auf dem Host. Am einfachsten in einer `.env` neben der `docker-compose.yml`. |
| `DATA_DIR` | `/data` | Fotos und Exporte im Container. Die Compose-Datei legt sie nach `./data`. |
| `FREISTELLUNG_MODELL` | `/models/birefnet-portrait.onnx` | ONNX-Modell für die Freistellung, im Image enthalten. |
| `GESICHT_MODELL` | `/models/face_detection_yunet_2023mar.onnx` | ONNX-Modell für die Gesichtserkennung, im Image enthalten. |

### GPU und Speicher

Die Compose-Datei reicht `/dev/dri` durch. Die Freistellung versucht zuerst die Intel-GPU über OpenVINO und nimmt sonst die CPU. `GET /api/health` meldet, welches Gerät wirklich rechnet.

Auf älteren iGPUs wie der UHD 630 kann OpenVINO das Modell nicht übersetzen, dort läuft die Freistellung auf der CPU. Das dauert rund 40 bis 50 Sekunden pro Foto und braucht kurzzeitig etwa 7,5 GB RAM. Ohne `/dev/dri` funktioniert alles genauso, nur eben auf der CPU. Details stehen in [ADR 0001](docs/adr/0001-hintergrund-openvino-intel-gpu.md).

## Entwicklung

Backend mit Python 3.12 (FastAPI, Pillow, OpenCV, onnxruntime):

```sh
cd backend
python -m venv .venv
.venv/bin/pip install -r requirements-dev.txt     # Windows: .venv\Scripts\pip
.venv/bin/python -m pytest
DATA_DIR=../data .venv/bin/python -m uvicorn app.main:app --reload --port 8000
```

Frontend mit Node 22 (Svelte 5, Vite, Konva). Vite leitet `/api` an `localhost:8000` weiter:

```sh
cd frontend
npm install
npm run dev      # http://localhost:5173
npm test
npm run build    # danach liefert das Backend frontend/dist unter / aus
```

Ohne die beiden Modelle läuft die App trotzdem: Die Gesichtserkennung setzt den Ausschnitt dann mittig, die Freistellung meldet einen Fehler und nur der Original-Hintergrund ist möglich.

## Dokumentation

- [REQUIREMENTS.md](REQUIREMENTS.md): Anforderungen und Entscheidungen
- [GLOSSARY.md](GLOSSARY.md): Begriffe wie Motiv, Vorlage, Bogen und Anpassung
- [docs/adr](docs/adr): Architekturentscheidungen
- [.scratch/foto-druckbogen/spec.md](.scratch/foto-druckbogen/spec.md): API und Datenmodell

## Bildnachweis

Das Beispielfoto in den Screenshots ist ein offizielles NASA-Porträt von Eileen Collins ([Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Commander_Eileen_Collins_-_GPN-2000-001177.jpg), gemeinfrei).
