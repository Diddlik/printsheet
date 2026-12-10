# 04 Automatische Anordnung
Status: resolved
Type: task
Blocked by: 02

`POST /api/layout` (siehe `../spec.md`). Reine Funktion `anordnen(bogen, motive, rand_mm, abstand_mm)` in `backend/app/layout.py`.
- Gemischte Vorlagen: Regal-Packen (shelf packing), sortiert nach Höhe, ohne Drehen der Vorlagen
- Rand mindestens `rand_mm`, Abstand zwischen Kopien mindestens `abstand_mm` (Standard je 3). Der übrige Platz wird gleichmäßig verteilt, in der Zeile horizontal und zwischen den Zeilen vertikal.
- Beispiel: 2× Kreis Ø70 auf 10×15 hochkant ergibt beide horizontal zentriert und vertikal gleich verteilt (wie im ursprünglichen Skript)
- Was nicht passt, kommt nach `ueberlauf` (pro Motiv die Anzahl der Kopien, die nicht passen). Teilweise passende Motive kommen mit so vielen Kopien wie möglich auf den Bogen.

## Answer
`anordnen` in `backend/app/layout.py`: Kopien nach Höhe absteigend, First-Fit in Zeilen (Zeilenhöhe = höchste Kopie), Überzähliges pro Motiv in `ueberlauf`. Freier Platz geht gleich auf alle Lücken (Rand und Abstände) je Zeile bzw. zwischen den Zeilen; niedrigere Kopien liegen vertikal mittig in ihrer Zeile.
`POST /api/layout` mit `rand_mm`/`abstand_mm` Standard 3; Tests in `backend/tests/test_layout.py`.
