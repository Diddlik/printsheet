# 05 Freistellung (BiRefNet-portrait, OpenVINO)
Status: ready-for-agent
Type: task
Blocked by: 03

Siehe ADR 0001. Hängt sich an `nach_upload`. Ablauf: Status „laeuft“, dann Maske in voller Auflösung als PNG speichern, dann „fertig“ (bei Fehler „fehler“).
- onnxruntime mit Providern `["OpenVINOExecutionProvider" (device_type GPU), "CPUExecutionProvider"]` und Fallback. Das Modell BiRefNet-portrait als ONNX (rembg-Modell `birefnet-portrait`) wird beim Docker-Build nach `/models` geladen. Ein Modellpfad über eine Umgebungsvariable ist möglich.
- Eine Warteschlange mit 1 Worker (die iGPU kann nur einen Job gleichzeitig)
- `GET /api/fotos/{id}/freistellung` liefert die Maske in Vorschaugröße
- Funktion `hintergrund_anwenden(rgb, maske, hintergrund) -> RGBA` für original, farbe, transparent und unscharf (Gaußscher Weichzeichner, `staerke`). Ticket 07 nutzt sie.
- In Tests wird das Modell durch ein Fake ersetzt. Das echte Modell darf in CI nicht geladen werden.
