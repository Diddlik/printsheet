# 10 Frontend: Vorlagen, Bögen und Export-Dialog
Status: ready-for-agent
Type: task
Blocked by: 08

- Verwaltung der Vorlagen: eigene anlegen, ändern, löschen mit Rückfrage. Mitgelieferte nur ansehen. Live-Vorschau der Form. Felder: Name, Form, Breite/Höhe mm, Eckenradius, Ausrichtungsregel.
- Dasselbe für Bögen
- Export-Dialog: JPG oder PDF, Schnittlinie an/aus mit Farbe und Stärke, Schnittmarken an/aus. Zeigt dpi und Warnungen. Hinweis „Mit 100 % drucken, nicht an Seite anpassen“. Download bzw. Web Share auf dem Handy.
- „Motiv einzeln exportieren“ (PNG) im Kontextmenü des Motivs
- Knopf „Bogen füllen“ am Motiv: Er setzt die Anzahl auf so viele Kopien wie passen. Ermittelt wird das über `/api/layout` mit einer hohen Anzahl, minus dem Überlauf.
