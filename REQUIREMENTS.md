# Foto-Druckbogen-App – Idee & Anforderungen

Stand: 2026-12-10 · Status: Idee, noch nichts gebaut

Entscheidungen: siehe Abschnitt „Entscheidungen“ unten.

## Ziel

Eine Web-App, die per Docker auf einem Ubuntu-Server im Heimnetz läuft und am PC wie am Handy bedient wird. Man lädt Fotos hoch und wählt eine Vorlage (Pass, Bewerbung, Kreis, …). Den Ausschnitt richtet man per Maus oder Touch aus. Am Ende kommt ein druckfertiger Bogen heraus (z. B. 10×15) in voller Originalauflösung.

Grundlage ist das Skript, das schon funktioniert: Kreis 7 cm, 2× auf 10×15, Gesicht in der Mitte, Auflösung 1:1.

## Begriffe

Siehe [GLOSSARY.md](GLOSSARY.md).

## Muss (MVP)

1. **Fotos hochladen**: per Drag & Drop, mehrere auf einmal, JPG/PNG/HEIC. Die EXIF-Drehung wird beachtet.
2. **Vorlagen**: mitgeliefert sind
   - Pass/Ausweis DE (35×45 mm, biometrisch)
   - Bewerbung (40×60 und 45×60 mm)
   - Kreis (Ø frei wählbar, Standard 7 cm)
   - Quadrat und frei wählbares Rechteck
3. **Eigene Vorlagen**: Form (Rechteck, Kreis, Oval), Breite/Höhe in mm und optional Eckenradius. Landen in einer gemeinsamen Liste auf dem Server.
4. **Papierformate**: 10×15, 13×18, A4, A5 und eigene Formate. Hoch oder quer.
5. **Zuschnitt-Editor**
   - Ausschnitt verschieben (ziehen), zoomen (Mausrad oder Pinch), drehen (Feinkorrektur ±15° und 90°-Schritte)
   - Die Maske der Vorlage (Kreis, Pass-Rahmen) liegt live über dem Bild
   - Hilfslinien für Passfotos: Bereich für die Kopfhöhe, Augenlinie, Mitte
6. **Startausschnitt automatisch**: Das Gesicht wird erkannt und der Ausschnitt nach der Ausrichtungsregel der Vorlage gesetzt. Danach kann man ihn von Hand anpassen.
7. **Layout**: Anzahl pro Bogen ist automatisch (so viele wie passen) oder fest (z. B. 2×). Rand und Abstand zwischen den Kopien sind standardmäßig 3 mm (einstellbar), der Rest wird gleichmäßig verteilt. Weniger ist erlaubt, dann zeigt die App eine Warnung (z. B. zwei Kreise Ø 75 mm auf 10×15 ohne Rand und Abstand). Auf einem Bogen können verschiedene Fotos und Vorlagen liegen.
8. **Export**
   - Bogen: JPG (Qualität 100, ohne Chroma-Subsampling) oder PDF mit exakten Maßen in mm
   - Motiv einzeln: PNG, auch mit transparentem Hintergrund
   - **Keine Qualitätsverluste**: Der Bogen wird in der Auflösung des Originalausschnitts gerendert, die dpi-Angabe wird passend gesetzt. Es gibt einen Mindest-dpi-Wert (z. B. 300) mit Warnung, wenn er unterschritten wird.
   - Schnittlinie (standardmäßig an, hellgrau, 0,25 mm) und Schnittmarken (standardmäßig aus), beides einstellbar
9. **Druckhinweis** beim Export: „Mit 100 % drucken, nicht an Seite anpassen“.
10. **Hintergrund entfernen oder ersetzen**: einfarbig (weiß, hellgrau für Pässe, frei wählbar), transparent (PNG) oder unscharf. Kanten nachbessern (weicher Rand, Haare). Vorher/Nachher-Vergleich. Läuft lokal mit rembg (BiRefNet/U²-Net), kein Cloud-Dienst.
11. **Nutzung im Heimnetz und am Handy**
    - Erreichbar unter `http://<server-ip>:8080` von allen Geräten im LAN
    - Die Oberfläche passt sich an das Handy an (responsive). Touch-Gesten: ziehen, mit zwei Fingern zoomen und drehen.
    - Auf dem Handy direkt aus der Kamera oder Galerie hochladen. HEIC vom iPhone wird unterstützt.
    - Den fertigen Bogen auf dem Handy herunterladen oder teilen (Web Share)
    - Kein Login, keine Profile, keine PIN. Wer im Heimnetz ist, kann die App nutzen.
    - One-Shot-Seite: öffnen, Fotos rein, Bogen bauen, exportieren, fertig. Es gibt keine Projektverwaltung.

## Soll (nach dem MVP)

- Eigenes Bild als Hintergrund
- ~~Bild anpassen~~: umgesetzt als Anpassung im Editor (Helligkeit, Kontrast, Schatten, Lichter, Sättigung, Wärme, Schärfe, Auto, Schwarzweiß). Wirkt pro Motiv, das Foto bleibt unverändert.
- Prüfung auf biometrische Regeln (Kopfhöhe 32–36 mm, Gesicht gerade, Augen offen) als Ampel. Nur als Hinweis, keine Garantie.
- Mehrere Bögen pro Sitzung (mehrseitiges PDF)
- Vorschau mit Lineal und Maßen in mm
- Vorlagen-Sammlung als JSON zum Import und Export

## Kann (Ideen)

- Rahmen, Text oder Datum auf dem Motiv
- Batch: viele Fotos mit derselben Vorlage, je ein Bogen
- Als PWA auf dem Handy-Startbildschirm installieren
- Automatisch alte Uploads löschen (z. B. nach 30 Tagen)

## Nicht-funktionale Anforderungen

- **UI/UX hat oberste Priorität**: Die Oberfläche ist sorgfältig durchdacht und soll das beste Nutzungserlebnis bieten. Das heißt:
  - Der schnellste Weg zum Ergebnis ist der naheliegende. Gute Standardwerte, möglichst wenige Klicks bis zum Export.
  - Live-Vorschau des Bogens in echten Proportionen, jede Änderung ist sofort sichtbar
  - Touch und Maus gleichwertig (große Bedienelemente, Gesten, keine Hover-Funktionen, die man nur mit der Maus erreicht)
  - Lange Vorgänge (Upload, Freistellung, Export) zeigen ihren Fortschritt und blockieren die Bedienung nicht
  - Klare Fehlermeldungen und Warnungen, die direkt bei der Ursache stehen
  - Rückgängig/Wiederholen
  - Barrierearm (Kontrast, Tastatur, Screenreader-Labels)

- **Läuft komplett im Heimnetz**, keine Cloud. Fotos verlassen das LAN nicht. Die App ist nicht für das Internet gedacht (kein Portfreigabe-Setup).
- **Start**: `docker compose up -d` auf dem Ubuntu-Host mit GPU. Lauscht auf `0.0.0.0:8080`.
- Die Hintergrund-Entfernung läuft auf der Intel-GPU (OpenVINO, `/dev/dri` in den Container durchreichen). Fehlt die GPU, läuft sie auf der CPU. Das Modell (~170 MB) liegt im Docker-Image oder im Volume, damit es offline funktioniert.
- Original-Fotos werden nie verändert. Exporte landen in einem eigenen Ordner.
- Große Fotos (12–50 MP) müssen flüssig laufen. Der Editor arbeitet mit einer verkleinerten Vorschau, der Export rendert in voller Auflösung.
- Oberfläche auf Deutsch (später i18n möglich)
- Server: Docker auf Ubuntu. Clients: jeder aktuelle Browser (Desktop, iOS, Android).

## Technik (entschieden)

| Teil | Vorschlag | Grund |
|---|---|---|
| Backend | Python + FastAPI | Pillow-Logik aus dem bestehenden Skript weiter nutzbar |
| Bildverarbeitung | Pillow (+ OpenCV/MediaPipe für die Gesichtserkennung) | Die bisherige OpenCV-5-Version ohne Haar-Cascade hat versagt, deshalb MediaPipe oder YuNet prüfen |
| Frontend | Svelte + Konva.js | Klein und schnell, Ziehen/Zoomen/Drehen mit Touch fertig vorhanden |
| Speicher | Ordner `data/` (temporäre Uploads, Vorlagen als JSON) | Keine Datenbank nötig |
| Hintergrund | rembg mit BiRefNet-portrait oder u2net_human_seg (onnxruntime-openvino, Intel-GPU) | Lokal, gut bei Personen und Haaren |
| Docker | 1 Image, Port 8080, Volume für `data/`, Gerät `/dev/dri` | Einfach |

Ablauf: Der Editor schickt nur die Parameter des Ausschnitts (Mittelpunkt, Zoom, Winkel) zum Backend. Das Backend rendert den Bogen aus dem Original. So geht keine Qualität verloren.

## Entscheidungen

| Frage | Entscheidung |
|---|---|
| Nutzung | Im Heimnetz, auch vom Handy |
| Hintergrund-Austausch | Im MVP |
| Server | Ubuntu-Host mit Docker und GPU |
| Benutzer | Kein Login, keine Profile. One-Shot-Seite ohne Projektverwaltung. |
| Mischen | Auf einem Bogen können verschiedene Fotos **und** verschiedene Vorlagen liegen |
| Sitzung | Der Stand bleibt im Browser des Geräts erhalten (auch beim Neuladen), bis man auf „Neu“ tippt. Der Server löscht hochgeladene Fotos nach 24 h. |
| Eigene Vorlagen | Eine gemeinsame Liste auf dem Server für alle Geräte |
| Gleichzeitig | Jedes Gerät arbeitet für sich, keine geteilten Bögen |
| Hintergrund | Wird pro Motiv eingestellt. Die Freistellung wird einmal pro Foto berechnet. |
| Bögen pro Sitzung | Einer im MVP. Mehrseitiges PDF kommt später. |
| GPU | Intel UHD (10. Generation, iGPU), über OpenVINO. Fehlt die GPU, läuft es auf der CPU (siehe ADR 0001). |
| Layout | Zuerst automatisch angeordnet, danach können einzelne Motive von Hand verschoben werden (mit Einrasten) |
| Anzahl | Ein Motiv hat eine Anzahl (z. B. Pass ×4), alle Kopien haben denselben Ausschnitt. „Duplizieren“ macht daraus ein eigenes Motiv. |
| Bogen-Auflösung | Richtet sich nach dem schärfsten Motiv (höchstens 1200 dpi). Liegt ein Motiv unter 300 dpi, gibt es eine Warnung. |
| Hintergrund im MVP | Original, Farbe, transparent, unscharf. Ein eigenes Bild als Hintergrund kommt später. |
| Freistellungs-Modell | BiRefNet-portrait. Startet direkt nach dem Upload im Hintergrund, der Fortschritt ist am Foto sichtbar. |
| Überlauf | Kopien, die nicht passen, erscheinen rot neben dem Bogen. Der Export ist gesperrt, bis das gelöst ist. Knöpfe zum Lösen: Anzahl verringern, größerer Bogen, Bogen drehen. |
| Seitenaufbau | Ein Arbeitsbereich: Bogen-Live-Vorschau in der Mitte, Fotos und Motive daneben bzw. unten am Handy. Der Editor öffnet sich als Overlay (am Handy über den ganzen Bildschirm). Der Export-Knopf ist immer sichtbar. |
| Start | Große Upload-Fläche (Ziehen bzw. Kamera/Galerie), Bogen 10×15 hochkant. Nach dem Upload kommt sofort ein Motiv mit der zuletzt genutzten Vorlage. |
| Startausschnitt | Jede Vorlage hat eine Ausrichtungsregel (Pass DE biometrisch, Bewerbung Kopf und Schultern, sonst Gesicht mittig mit Platz für Haare bzw. Mütze) |
| Abstände | Rand und Abstand zwischen den Kopien standardmäßig 3 mm, der Rest wird gleichmäßig verteilt. Beides einstellbar; unter 3 mm mit Warnung. |
| Schnitthilfen | Hellgraue Schnittlinie (0,25 mm) standardmäßig an, Schnittmarken standardmäßig aus |
| Export | Bogen als JPG oder als PDF mit exakten Maßen in mm. „Motiv einzeln exportieren“ als PNG (nur dort gibt es den Hintergrund transparent). |
| Gemeinsame Listen | Eigene Vorlagen und Bögen können von allen Geräten geändert und gelöscht werden (mit Rückfrage). Die mitgelieferten sind geschützt. |
| Technik | FastAPI + Pillow + onnxruntime-openvino; Frontend Svelte + Konva.js |
| Passformate | Nur DE (35×45 mm, biometrisch) |
| Ausgabe | Nur Export als Datei (JPG/PNG/PDF), kein Direktdruck |

## Offene Fragen

Keine. Alle Fragen sind geklärt (Grilling vom 2026-12-10).
