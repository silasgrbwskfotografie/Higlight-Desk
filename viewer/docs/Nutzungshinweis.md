# Nutzungshinweis im Viewer

Ab Version 3.0.0 · Text Stand 21.10.2026


## Ablauf

1. Beim ersten Öffnen eines Viewer-Pakets (ZIP) oder einer `.hdspiel`-Datei legt sich der Nutzungshinweis über den Viewer. Das Video ist bis dahin gesperrt, laufende Videos werden pausiert. Leertaste und Esc kommen nicht daran vorbei.
2. Oben stehen Spiel, Datum, Empfänger und Paket-ID, darunter die Bedingungen und die Kontaktdaten.
3. Der Empfänger setzt das Häkchen „Ich habe den Nutzungshinweis gelesen und nutze die Aufnahmen nur wie beschrieben.“ Erst dann wird **Akzeptieren und Viewer öffnen** aktiv.
4. **Ablehnen** schließt das Spiel wieder und zeigt den Startbildschirm.
5. Nach der Zustimmung bleibt unten links in der Szenenliste der Knopf **§ Nutzungshinweis**. Er zeigt den Text erneut mit „Akzeptiert am … von …“. Auch über die Hilfe (?) erreichbar.
6. Wird dasselbe Paket erneut geöffnet, erscheint kein Hinweis mehr. Ein neues Paket mit neuer Paket-ID muss neu bestätigt werden.

Kein Hinweis erscheint beim Öffnen eines einzelnen Videos oder der `state.json` aus dem Highlight Desk.


## Woher die Angaben kommen

Aus der `.hdspiel`-Datei im Paket, in dieser Reihenfolge:

1. Feld `nutzungshinweis` mit `paketId`, `spiel`, `datum`, `empfaenger`
2. Sonst aus den Spieldaten: Spiel = „Heim gegen Gast“ aus `heim` und `gast`, Datum aus `datum` (aus `2026-10-25` wird `25.10.2026`), Paket-ID aus Datum und Spiel. Der Empfänger heißt dann „Empfänger dieses Pakets“.

Beispiel:

```json
"nutzungshinweis": {
  "paketId": "2026-10-25-grossmidlum-suurhusen",
  "spiel": "FT Groß-Midlum II gegen SV Concordia Suurhusen II",
  "datum": "25.10.2026",
  "empfaenger": "Trainerteam FT Groß-Midlum II"
}
```


## Wo die Zustimmung gespeichert wird

Datei `nutzungshinweis-zustimmungen.json` im Benutzerordner des Viewers (`%APPDATA%\Highlight Desk Viewer`). Pro Paket-ID werden Zeitpunkt, Spiel, Datum, Empfänger, Stand des Textes, Windows-Benutzername und Viewer-Version gespeichert. Es werden keine Daten verschickt. Seit 3.1.0 steht im Hinweis zusätzlich, dass der Viewer bei GitHub nach neuen Programmversionen fragt (ohne Kundendaten, abschaltbar in den Einstellungen).

```json
{
  "2026-10-25-grossmidlum-suurhusen": {
    "zeit": "2026-10-21T10:20:12.261Z",
    "spiel": "FT Groß-Midlum II gegen SV Concordia Suurhusen II",
    "datum": "25.10.2026",
    "empfaenger": "Trainerteam FT Groß-Midlum II",
    "stand": "21.10.2026",
    "benutzer": "Trainer",
    "viewer": "3.0.0"
  }
}
```


## NUTZUNGSHINWEIS.txt im Paketordner

Für den Fall, dass jemand das Video ohne Viewer öffnet, gehört derselbe Text als `NUTZUNGSHINWEIS.txt` in den Paketordner (UTF-8 mit BOM, Zeilenende CRLF). Die Vorlage liegt unter `Quellcode/NUTZUNGSHINWEIS.txt`. Pro Spiel werden nur die Kopfangaben und der Empfänger im Satz „Das Paket ist ausschließlich bestimmt für: …“ ersetzt.

Offener Punkt: Der Export im Highlight Desk legt diese Datei und das Feld `nutzungshinweis` noch nicht automatisch an.


## Text der Bedingungen

**Wem gehören die Aufnahmen?**
Videoaufnahmen, Clips, Standbilder und Spieldaten in diesem Paket wurden von silasgrbwsk. Fotografie (Silas Grabowski) erstellt. Alle Rechte daran liegen bei Silas Grabowski, soweit nichts anderes schriftlich vereinbart ist.

**Wofür darfst du sie nutzen?**
Das Paket ist ausschließlich bestimmt für: *Empfänger*. Erlaubt ist die interne Nutzung zur Spielanalyse, Trainingsvorbereitung und Besprechung mit der eigenen Mannschaft. Eigene Zeichnungen, Szenen und Standbilder für diesen Zweck sind in Ordnung.

**Was ist nicht erlaubt?**
Ohne vorherige schriftliche Zustimmung von Silas Grabowski dürfen die Aufnahmen und Ausschnitte daraus nicht veröffentlicht werden. Das gilt für Instagram, Facebook, TikTok, YouTube, Webseiten, öffentliche Gruppen und Kanäle. Sie dürfen auch nicht an Dritte weitergegeben, verkauft oder für Werbung genutzt werden. Dritte sind zum Beispiel andere Vereine, Spielerberater oder die Presse.

**Persönlichkeitsrechte und Datenschutz**
Auf den Aufnahmen sind Spieler, Schiedsrichter, Betreuer und Zuschauer zu erkennen. Bitte geh sorgsam damit um. Bewahre das Paket so auf, dass Unbefugte keinen Zugriff haben, und lösche es, sobald du es für die Analyse nicht mehr brauchst. Möchte eine abgebildete Person nicht, dass eine Szene gezeigt wird, nimm Rücksicht darauf.

**Veröffentlichung gewünscht?**
Du möchtest einen Clip oder ein Bild posten, zum Beispiel für den Verein? Frag kurz nach. Fertige Highlight-Clips für Social Media gibt es auf Anfrage bei silasgrbwsk. Fotografie.

**Bei Verstößen**
Bei einer Nutzung entgegen diesem Hinweis kann Silas Grabowski verlangen, dass sie sofort beendet und veröffentlichte Inhalte entfernt werden. Weitere Rechte bleiben vorbehalten.

**Kontakt**
silasgrbwsk. Fotografie · Silas Grabowski · Althusiusstraße 2B, 26723 Emden · info@silasgrbwskfotografie.de · +49 170 8180514 · silasgrbwskfotografie.de


## Wichtig

Der Klick dokumentiert, dass der Hinweis gelesen wurde. Er ersetzt keinen Vertrag mit Unterschrift und ist keine Rechtsberatung. Für bezahlte Aufträge gehört die Regelung der Nutzungsrechte zusätzlich in Rechnung oder Vertrag.

Den Text ändern: in `Quellcode/renderer/nutzungshinweis.js` (Funktion `bedingungen`, Konstante `STAND`) und die `NUTZUNGSHINWEIS.txt` anpassen, danach neu bauen. Nach einer Änderung `STAND` hochsetzen.
