# 03 Foto-Upload und Sitzung
Status: resolved
Type: task
Blocked by: 01

Siehe `../spec.md` (`/api/fotos*`, `X-Sitzung`).
- Upload von JPG, PNG, HEIC (pillow-heif). EXIF-Drehung wird angewendet. Das Original bleibt unverändert gespeichert, dazu eine gedrehte Arbeitskopie (verlustfrei, z. B. PNG oder TIFF) und eine Vorschau (≤1600 px).
- Fotos sind nach `X-Sitzung` getrennt. Fremde Sitzungen bekommen 404.
- Bilder, die keine sind: 415. Größenlimit 60 MB.
- Ein Aufräumjob löscht Fotos, die älter als 24 h sind (beim Start und dann stündlich)
- Ein Hook `nach_upload(foto)` als einfache Registrierung (Liste von Callbacks, die in einem Hintergrund-Thread laufen). Die Tickets 05 und 06 hängen sich dort ein. Das Feld `gesicht` bleibt null und `freistellung` bleibt „wartet“, bis diese Tickets fertig sind.

## Answer
`backend/app/fotos.py`: Ablage unter `fotos/<sitzung>/<foto_id>/` mit `original.*`, `arbeitskopie.png` (EXIF-gedreht, verlustfrei), `vorschau.jpg` und `foto.json`. Ungültige UUIDs geben 400, eine fremde Sitzung 404, ein Nicht-Bild 415 und mehr als 60 MB 413.
Hook: `fotos.nach_upload.append(cb)`. `cb(foto)` läuft im Hintergrund-Thread, setzt `foto.gesicht` oder `foto.freistellung` und ruft `foto.speichern()` auf. `fotos.aufraeumen()` läuft beim Start und dann stündlich.
