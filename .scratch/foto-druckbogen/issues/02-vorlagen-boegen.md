# 02 Domäne, Vorlagen und Bögen
Status: resolved
Type: task
Blocked by: 01

Siehe `../spec.md` (Konventionen, API). `backend/app/domain.py` mit den Typen Vorlage, Bogen, Ausschnitt (Pydantic).
- Mitgelieferte Vorlagen: Pass DE 35×45 (pass_de), Bewerbung 40×60 und 45×60 (bewerbung), Kreis Ø70 (mittig), Quadrat 50×50 (mittig)
- Mitgelieferte Bögen: 10×15, 13×18, A5, A4
- CRUD `/api/vorlagen` und `/api/boegen`, gespeichert in `DATA_DIR/*.json`. Die mitgelieferten sind geschützt (409 bei PUT/DELETE). Prüfung: Maße > 0, Eckenradius ≤ halbe kurze Seite.

## Answer
`app/domain.py` (Vorlage, Bogen, Ausschnitt, mitgelieferte VORLAGEN/BOEGEN) und `app/listen.py` (CRUD für `/api/vorlagen` und `/api/boegen`). Eigene Einträge liegen in `DATA_DIR/vorlagen.json` bzw. `boegen.json`, die mitgelieferten nur im Code (409 bei PUT/DELETE, 404 bei unbekannter id).
Der Server vergibt die id (uuid) und setzt `eingebaut: false`. Ungültige Maße oder ein zu großer Eckenradius geben 422.
