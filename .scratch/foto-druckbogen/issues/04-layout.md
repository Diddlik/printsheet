# 04 Automatische Anordnung
Status: ready-for-agent
Type: task
Blocked by: 02

`POST /api/layout` (siehe `../spec.md`). Reine Funktion `anordnen(bogen, motive, rand_mm, abstand_mm)` in `backend/app/layout.py`.
- Gemischte Vorlagen: Regal-Packen (shelf packing), sortiert nach Höhe, ohne Drehen der Vorlagen
- Rand mindestens `rand_mm`, Abstand zwischen Kopien mindestens `abstand_mm` (Standard je 3). Der übrige Platz wird gleichmäßig verteilt, in der Zeile horizontal und zwischen den Zeilen vertikal.
- Beispiel: 2× Kreis Ø70 auf 10×15 hochkant ergibt beide horizontal zentriert und vertikal gleich verteilt (wie im ursprünglichen Skript)
- Was nicht passt, kommt nach `ueberlauf` (pro Motiv die Anzahl der Kopien, die nicht passen). Teilweise passende Motive kommen mit so vielen Kopien wie möglich auf den Bogen.
