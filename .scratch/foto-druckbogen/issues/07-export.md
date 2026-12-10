# 07 Rendern und Export
Status: resolved
Type: task
Blocked by: 02, 03

`POST /api/export` und `/api/export/motiv` (siehe `../spec.md`). Bewährte Logik aus dem ursprünglichen Skript: Ausschnitt 1:1 aus dem Original, glatte Maske durch Supersampling.
- dpi des Bogens = max(`skala`·25,4) über alle Motive, höchstens 1200. Motive mit weniger dpi werden mit LANCZOS hochgerechnet. Unter 300 dpi kommt eine Warnung in `X-Warnungen`.
- Formen: rechteck (mit `eckenradius_mm`), kreis, oval. Der Ausschnitt mit Drehung wird über eine affine Transformation aus der gedrehten Arbeitskopie genommen.
- Der Hintergrund wird über `hintergrund_anwenden` aus Ticket 05 angewendet, sobald es existiert. Bis dahin gibt es eine eigene Stub-Schnittstelle, die nur „original“ kann. Auf dem Bogen wird „transparent“ zu Weiß.
- Schnittlinie (an, hellgrau, 0,25 mm) entlang der Form, Schnittmarken an den Ecken (aus)
- JPG: Qualität 100, `subsampling=0`, dpi-Metadaten. PDF: Seitengröße exakt in mm, das Bild ohne Neuberechnung eingebettet (img2pdf oder Pillow mit `resolution`).
- Motiv-PNG: eine Kopie, RGBA

## Answer
`backend/app/export.py`: Ausschnitt per Affine 1:1 aus der Arbeitskopie. Nur die Formmaske wird supersampelt (bis 4×, Kante höchstens 8192 px). A4 bei 1200 dpi braucht im Prozess etwa 1 GB Spitze. PDF über Pillow mit `dpi` pro Achse, also Seite exakt in mm, Pixel unverändert, JPEG q100 4:4:4.
Hintergrund über `freistellung.hintergrund_anwenden`. `staerke` ist mm auf dem Motiv (Spec ergänzt). Ohne fertige Freistellung geht nur „original“ (409). Schnittlinie mittig auf der Formkante, Schnittmarken 1–3 mm außerhalb der Ecken.
