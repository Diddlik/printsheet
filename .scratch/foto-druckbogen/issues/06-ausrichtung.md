# 06 Gesichtserkennung und Ausrichtungsregeln
Status: resolved
Type: task
Blocked by: 02, 03

- Gesichtserkennung mit OpenCV YuNet (`cv2.FaceDetectorYN`, ONNX-Modell beim Docker-Build nach `/models`). Ergebnis ist das größte Gesicht samt Augen, gespeichert über den Hook `nach_upload` in `Foto.gesicht`.
- `POST /api/ausrichtung` (siehe `../spec.md`) mit reinen Funktionen je Regel:
  - `pass_de`: Kopfhöhe (Kinn bis Scheitel ≈ Gesichtsbox × 1,45 nach oben erweitert) = 34 mm auf 45 mm Höhe, Augenlinie bei ca. 48 % von oben, horizontal mittig
  - `bewerbung`: Kopfhöhe ca. 45 % der Vorlagenhöhe, Gesichtsmitte bei ca. 40 % von oben
  - `mittig`: Gesichtsmitte im Zentrum, Gesichtsbreite ca. 32 % der Vorlagenbreite (Platz für Haare bzw. Mütze)
  - Danach wird der Ausschnitt in das Foto eingepasst: kein leerer Rand, notfalls `skala` verkleinern bzw. die Mitte verschieben
  - Ohne Gesicht: zentriert und so groß wie möglich

## Answer

`backend/app/ausrichtung.py`: YuNet (`opencv-python-headless==4.14.*`, Modell per Dockerfile nach `/models`, Pfad `GESICHT_MODELL`) schreibt das größte Gesicht per Hook `nach_upload` über `foto.aktualisieren(gesicht=...)`.
Regeln `pass_de`, `bewerbung`, `mittig` und `einpassen` sind reine Funktionen; `POST /api/ausrichtung` nutzt sie, ohne Gesicht zentriert und maximal groß.
Integrationstest mit echtem Foto läuft nur, wenn Testfoto und Modell vorhanden sind.
