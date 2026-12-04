# Highlight Desk Training (Android App, Tablet)

Training mit Kamera oder Capture Card auf externe SSD aufnehmen und auswerten. Letzte Version 0.5.1 (`Highlight-Desk-Training-0.5.1.zip`, Android Studio Projekt).

| Version | Inhalt |
|---|---|
| 0.3.0 | Analyse im Vollbild wie im Highlight Desk (Schleife A/B, Merkliste, Zum Ereignis, Zeichnen) |
| 0.4.0 | USB Kamera (UVC) über "Extern (USB)". Hat gebaut. |
| 0.5.0 | Clip pro Play |
| 0.5.1 | Analyse zeigt alle Plays der aktuellen Session |

**Clip pro Play (0.5.0):**
- Feld "Play" optional (frei oder aus `playbook.txt` im SSD Ordner, ein Play pro Zeile).
- Offense Run, Offense Pass, Defense Run, Defense Pass oder Special Teams startet sofort einen eigenen Clip.
- Danach nur Ergebnis Knöpfe (z. B. Touchdown, Komplett, Unvollständig, Sack, Interception, Fumble). Ein Tipp beendet und speichert.
- Dateiname: `007 Offense Run Power.mp4`, fortlaufend.
- Ein Ordner pro Session mit `Plays.csv` (Nr, Seite, Typ, Play, Ergebnis, Datei, Dauer).
- "Neue Session" setzt den Zähler zurück.

**Analyse (0.5.1):**
- Links alle Plays der Session, Tipp lädt den Clip.
- Filter Alle, Offense, Defense, Allgemein, Merkliste. "Marker zurück/weiter" springt zum vorherigen oder nächsten Play.
- "Session neu laden" holt neue Plays nach. Es wird die zuletzt aufgenommene Session gezeigt.

**Offen:** 0.5.0 und 0.5.1 sind nicht kompiliert und nicht getestet. Ideen: Filter nach Typ und Ergebnis, Sessionauswahl, Playbook richtig einpflegen.

## Inhalt dieser ZIP

| Datei / Ordner | Was |
|---|---|
| `Highlight-Desk-Training-0.5.1.zip` | Aktuelle Version, Android Studio Projekt |
| `Highlight-Desk-Training-0.5.0.zip`, `-0.4.0.zip` | Ältere Versionen |
| `Quellcode 0.5.1/` | Projekt schon entpackt |

Bauen: Ordner in Android Studio öffnen, Build, APK aufs Tablet (Samsung SM-P610). Bei Buildfehlern die Zeile an Claude schicken.
