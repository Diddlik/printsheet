# 08 Frontend: Arbeitsbereich
Status: resolved
Type: task
Blocked by: 01

Siehe REQUIREMENTS.md (UI/UX, Seitenaufbau, Start) und `../spec.md` (API). Ein typisierter API-Client `frontend/src/lib/api.ts` für die ganze API aus der Spec. Bis die Backend-Tickets fertig sind, wird mit Mocks getestet.
- Store der Sitzung (Svelte-Store), gespeichert in IndexedDB bzw. localStorage, Knopf „Neu“, Rückgängig/Wiederholen (Snapshots)
- Start: große Upload-Fläche (Ziehen, Datei wählen, `capture` für Kamera), Fortschritt beim Upload. Danach kommt sofort ein Motiv mit der zuletzt genutzten Vorlage und dem Ausschnitt aus `/api/ausrichtung`.
- Mitte: Bogen-Live-Vorschau in echten Proportionen (Vorschaubilder mit Maske der Form und Hintergrund-Vorschau im Canvas oder SVG). Kopien lassen sich per Pointer-Events von Hand verschieben, mit Einrasten an Rändern und Nachbarn.
- Seite (Desktop) bzw. unten (Handy): Fotos (mit Status der Freistellung) und Motive (Vorlage wählen, Anzahl −/+, Duplizieren, Löschen, Hintergrund wählen)
- Bogen wählen und drehen. Rand und Abstand einstellbar, standardmäßig 3/3. Die automatische Anordnung ruft `/api/layout` auf.
- Überlauf: Kopien rot neben dem Bogen, Export gesperrt, Knöpfe zum Lösen (Anzahl verringern, größerer Bogen, Bogen drehen)
- Exportknopf immer sichtbar
- Responsiv, touchfreundlich, barrierearm, auf Deutsch. Sorgfältiges visuelles Design.

## Answer
API-Client `frontend/src/lib/api.ts`, Sitzungs-Store `frontend/src/lib/sitzung.ts` (localStorage, Rückgängig/Wiederholen, Überlauf lösen) und Arbeitsbereich mit SVG-Bogenvorschau, Einrasten (`einrasten.ts`), Motiv-, Foto- und Bogen-Leiste.
Einstiegspunkte für 09/10: `sitzung.editorMotiv` / `motivBearbeiten(id)` / `motivAendern(id, …)` und `sitzung.exportDialog` / `exportOeffnen()` / `exportDaten()`. Die Overlays werden in `App.svelte` eingehängt.
