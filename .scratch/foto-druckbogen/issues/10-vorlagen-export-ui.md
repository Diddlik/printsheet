# 10 Frontend: Vorlagen, Bögen und Export-Dialog
Status: resolved
Type: task
Blocked by: 08

- Verwaltung der Vorlagen: eigene anlegen, ändern, löschen mit Rückfrage. Mitgelieferte nur ansehen. Live-Vorschau der Form. Felder: Name, Form, Breite/Höhe mm, Eckenradius, Ausrichtungsregel.
- Dasselbe für Bögen
- Export-Dialog: JPG oder PDF, Schnittlinie an/aus mit Farbe und Stärke, Schnittmarken an/aus. Zeigt dpi und Warnungen. Hinweis „Mit 100 % drucken, nicht an Seite anpassen“. Download bzw. Web Share auf dem Handy.
- „Motiv einzeln exportieren“ (PNG) im Kontextmenü des Motivs
- Knopf „Bogen füllen“ am Motiv: Er setzt die Anzahl auf so viele Kopien wie passen. Ermittelt wird das über `/api/layout` mit einer hohen Anzahl, minus dem Überlauf.

## Answer

Verwaltung (`Verwaltung.svelte`, Kopfzeile „Vorlagen“) für Vorlagen und Bögen mit Live-Vorschau, mitgelieferte nur ansehen, Löschen mit Rückfrage. Export-Dialog (`ExportDialog.svelte`) mit JPG/PDF, Schnittlinie, Schnittmarken, Druckhinweis, dpi und Warnungen aus `X-Dpi`/`X-Warnungen`, Download bzw. Web Share; 409 ergibt eine verständliche Meldung.
Am Motiv: „Bogen füllen“ (nutzt `fuellen` aus Ticket 08 als eigenen Schritt) und „Motiv einzeln exportieren (PNG)“. Tests: `frontend/src/Export.test.ts`.
