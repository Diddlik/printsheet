# 03 Foto-Upload und Sitzung
Status: ready-for-agent
Type: task
Blocked by: 01

Siehe `../spec.md` (`/api/fotos*`, `X-Sitzung`).
- Upload von JPG, PNG, HEIC (pillow-heif). EXIF-Drehung wird angewendet. Das Original bleibt unverändert gespeichert, dazu eine gedrehte Arbeitskopie (verlustfrei, z. B. PNG oder TIFF) und eine Vorschau (≤1600 px).
- Fotos sind nach `X-Sitzung` getrennt. Fremde Sitzungen bekommen 404.
- Bilder, die keine sind: 415. Größenlimit 60 MB.
- Ein Aufräumjob löscht Fotos, die älter als 24 h sind (beim Start und dann stündlich)
- Ein Hook `nach_upload(foto)` als einfache Registrierung (Liste von Callbacks, die in einem Hintergrund-Thread laufen). Die Tickets 05 und 06 hängen sich dort ein. Das Feld `gesicht` bleibt null und `freistellung` bleibt „wartet“, bis diese Tickets fertig sind.
