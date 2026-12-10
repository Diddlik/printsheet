# Spec: Foto-Druckbogen-App (MVP)

Die Anforderungen und Entscheidungen stehen in `REQUIREMENTS.md`, die Begriffe in `GLOSSARY.md`, die Entscheidung zur GPU in `docs/adr/0001-*`. Diese Spec legt nur fest, wie das Repo aufgebaut ist und wie Backend und Frontend miteinander reden. So lassen sich die Tickets parallel bauen.

## Repo-Layout

```
backend/            Python 3.12, FastAPI, Pillow; Paket `app`, Tests in backend/tests (pytest)
  app/main.py       FastAPI-App, liefert unter / das gebaute Frontend aus (frontend/dist)
  app/domain.py     Vorlage, Bogen, Ausschnitt, Motiv (reine Daten + Geometrie, ohne I/O)
frontend/           Vite + Svelte 5 + TypeScript, Konva.js; Tests mit vitest
Dockerfile          mehrstufig: Node baut das Frontend, Python-Runtime mit OpenVINO + Intel-Compute-Runtime (legacy)
docker-compose.yml  Port 8080, Volume ./data:/data, devices /dev/dri
```

`DATA_DIR` (Standard `/data`, in Tests ein tmp-Ordner) enthält `fotos/<sitzung>/<foto_id>/…`, `exporte/<sitzung>/…` (jeder Export als Datei, gelöscht nach 24 h wie die Fotos) und `vorlagen.json`, `boegen.json`.

## Konventionen

- Alle Maße in der API sind **mm** (float). Pixel gibt es nur bei Fotos.
- **Ausschnitt** = `{cx, cy, skala, winkel}`. `cx`/`cy` ist der Mittelpunkt in Pixeln des **EXIF-gedrehten Originals**. `skala` ist Foto-Pixel pro mm der Vorlage. `winkel` ist in Grad, im Uhrzeigersinn. Die echte Auflösung eines Motivs ist `skala * 25.4` dpi.
- **Vorlage** = `{id, name, form: "rechteck"|"kreis"|"oval", breite_mm, hoehe_mm, eckenradius_mm, regel: "pass_de"|"bewerbung"|"mittig", eingebaut: bool}`
- **Bogen** = `{id, name, breite_mm, hoehe_mm, eingebaut: bool}` (Ausrichtung = Vertauschen von Breite und Höhe im Client)
- **Motiv** (im Client, zum Rendern gesendet) = `{id, foto_id, vorlage: Vorlage, ausschnitt, hintergrund, anpassung?, anzahl}`
- **Anpassung** = `{helligkeit, kontrast, schatten, lichter, saettigung, waerme, schaerfe}`, je -1..1 (schaerfe 0..1), fehlend oder 0 = unverändert. Wird im Export auf den Ausschnitt angewendet, vor dem Hintergrund: Tonkurve → Farbmatrix → Unscharf-Maskieren (Radius 0,15 mm auf dem Motiv). Die Vorschau rechnet dieselben Formeln als SVG-Filter (`backend/app/anpassung.py` ↔ `frontend/src/lib/anpassung.ts`, gemeinsame Testwerte).
- **Hintergrund** = `{art: "original"|"farbe"|"transparent"|"unscharf", farbe?: "#rrggbb", staerke?: number, kante_mm?: number}`. `staerke` (nur „unscharf“) ist der Radius der Unschärfe in **mm auf dem Motiv** (Standard 1), damit Vorschau und Export bei jeder Auflösung gleich aussehen. Pixel = `staerke * skala`. `kante_mm` (alle Arten außer „original“) ist der weiche Rand der Freistellung („Kanten nachbessern“, REQUIREMENTS Muss 10) in mm auf dem Motiv (Standard 0,3), umgerechnet wie `staerke`: Die Freistellung wird mit diesem Radius weichgezeichnet, bevor der Hintergrund eingesetzt wird. Die Vorschau im Browser zeigt das angenähert (SVG-Weichzeichner auf der Freistellung).
- Die Sitzung schickt bei jedem Request den Header `X-Sitzung: <uuid>` (erzeugt im Client und in IndexedDB/localStorage gespeichert).

## API

| Methode | Pfad | Inhalt |
|---|---|---|
| GET | `/api/health` | `{ok: true, gpu: "GPU"\|"CPU"}` |
| GET/POST | `/api/vorlagen` | Liste / anlegen |
| PUT/DELETE | `/api/vorlagen/{id}` | ändern / löschen (409 bei `eingebaut`) |
| GET/POST | `/api/boegen` | wie Vorlagen |
| PUT/DELETE | `/api/boegen/{id}` | wie Vorlagen |
| POST | `/api/fotos` | multipart `datei` (JPG/PNG/HEIC) → `Foto` |
| GET | `/api/fotos/{id}` | `Foto` (aktueller Stand der Freistellung) |
| GET | `/api/fotos/{id}/vorschau` | JPEG, lange Kante ≤ 1600 px, EXIF-gedreht |
| GET | `/api/fotos/{id}/freistellung` | Freistellung als PNG (Graustufen) in Vorschaugröße (404 solange nicht fertig) |
| POST | `/api/ausrichtung` | `{foto_id, vorlage}` → `Ausschnitt` (nach der Ausrichtungsregel, Fallback mittig) |
| POST | `/api/layout` | `{bogen, motive:[{id, vorlage, anzahl}], rand_mm, abstand_mm}` → `{kopien:[{motiv_id, x_mm, y_mm}], ueberlauf:[{motiv_id, anzahl}]}` |
| POST | `/api/export` | `{format:"jpg"\|"pdf", bogen, motive, kopien, schnittlinie:{an, farbe, staerke_mm}, schnittmarken:{an}}` → Datei. Header `X-Dpi`, `X-Warnungen` (JSON) |
| POST | `/api/export/motiv` | `{motiv}` → PNG (eine Kopie, Hintergrund transparent möglich) |

`Foto` = `{id, breite_px, hoehe_px, vorschau_skala, gesicht: {x,y,w,h, augen:[[x,y],[x,y]]} | null, freistellung: "wartet"|"laeuft"|"fertig"|"fehler"}` (Koordinaten in Pixeln des Originals; `vorschau_skala` = Vorschau-Pixel pro Original-Pixel).

Kopien-Positionen (`x_mm`, `y_mm`) sind die linke obere Ecke der Vorlage auf dem Bogen. Hand-verschobene Kopien schickt der Client direkt beim Export mit. `/api/layout` wird nur für die automatische Anordnung aufgerufen.
