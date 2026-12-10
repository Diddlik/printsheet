# 09 Frontend: Zuschnitt-Editor
Status: resolved
Type: task
Blocked by: 08

Overlay (am Handy über den ganzen Bildschirm) mit Konva.js, öffnet sich beim Tippen auf ein Motiv.
- Die Form der Vorlage ist fest in der Mitte, das Foto bewegt sich darunter: ziehen, Mausrad und Pinch zum Zoomen, mit zwei Fingern und per Regler drehen (±15°), Knöpfe für 90°-Schritte. Am Ende entstehen `cx, cy, skala, winkel` (siehe Spec).
- Der Bereich außerhalb der Form ist abgedunkelt. Für Pass DE gibt es Hilfslinien: Bereich der Kopfhöhe 32–36 mm, Augenlinie, Mittellinie.
- Live-dpi-Anzeige, Warnung unter 300 dpi
- Hintergrund wählen (original, Farbe mit Vorgaben weiß/hellgrau und Picker, unscharf mit Regler) mit Vorher/Nachher-Vergleich, solange die Freistellung fertig ist. Sonst ein Hinweis auf den laufenden Vorgang.
- Knopf „Automatisch ausrichten“ (`/api/ausrichtung`), Abbrechen und Übernehmen, Rückgängig im Editor
- Die Umrechnung zwischen Vorschau und Original-Koordinaten als reine Funktionen mit vitest-Tests

## Answer
Editor als Overlay in `frontend/src/lib/Editor.svelte` (Konva für Foto und Abdunklung, Pointer-Gesten, Mausrad, Pfeiltasten, Regler ±15° und 90°-Knöpfe, Pass-DE-Hilfslinien, dpi-Anzeige, Hintergrund mit Vorher/Nachher, Automatisch ausrichten, Rückgängig).
Die Umrechnung steht als reine Funktionen in `frontend/src/lib/ausschnitt.ts` mit vitest-Tests gegen die Abbildung aus `backend/app/export.py`.
`staerke` bei „unscharf“ ist jetzt überall im Frontend mm auf dem Motiv (Standard 1).
