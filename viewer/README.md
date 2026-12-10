# Highlight Desk Viewer

**Version 3.1.0** · silasgrbwsk. Fotografie · Stand 10.12.2026

Der Highlight Desk Viewer ist ein eigenständiges Windows-Programm zum Ansehen und Analysieren kompletter Spielaufnahmen. Er zeigt das ganze Spielvideo mit allen markierten Szenen in einer Zeitleiste und einer Szenenliste an der Seite. Dazu kommen Analyse-Werkzeuge zum Spulen, Zoomen und Zeichnen. Gedacht ist er für Trainer und Vereine, die ein Spiel aus dem Highlight Desk als Paket bekommen.

Das Programm ist mit Electron gebaut (HTML, CSS, JavaScript). Für den Empfänger ist es eine einzelne Exe, er muss sonst nichts installieren.


## Inhalt dieses Pakets

```
Highlight-Desk-Viewer-Projekt/
  README.md                    diese Übersicht
  Programm/
    Highlight-Desk-Viewer-Portable-3.1.0.exe   ohne Installation
    Highlight-Desk-Viewer-Setup-3.1.0.exe      Installer
  Dokumentation/
    Kurzanleitung.md           Bedienung für Trainer und Empfänger
    hdspiel-Format.md          das Dateiformat .hdspiel und das Viewer-Paket (ZIP)
    Nutzungshinweis.md         Ablauf und Text des Nutzungshinweises
    Konverter-Prompt.md        Prompt für ein Programm, das MP4 + CSV in .hdspiel umwandelt
    Entwicklung.md             Aufbau des Quellcodes, Bauen, Tests, offene Punkte
    CHANGELOG.md               alle Versionen und Änderungen
  Quellcode/
    main.js, preload.js, zip.js, package.json
    renderer/  index.html, app.js, styles.css, nutzungshinweis.js, silas-logo.png
    build/     icon.ico, icon.png
    portable.nsi, installer.nsi, build.sh
    LIESMICH.txt, Update_Log.txt, NUTZUNGSHINWEIS.txt
```


## Funktionen auf einen Blick

| Bereich | Was der Viewer kann |
|---|---|
| Öffnen | Viewer-Paket (ZIP) direkt öffnen, ohne vorher zu entpacken. Außerdem `.hdspiel`, `state.json` aus dem Highlight Desk, `replays.csv`, eigene CSV/JSON und Videos. Per Knopf, Ziehen ins Fenster oder „Öffnen mit“. |
| Ansehen | Ganzes Spielvideo, Szenenliste links mit Minute, Titel, Spieler und Spielstand, Zeitleiste mit Markierungen (oben Heim, unten Gast), Spielminute inklusive Nachspielzeit |
| Filtern | Heim/Gast, Ereignis, Spieler, Freitextsuche, nur Szenen mit Zeichnung |
| Spulen | 5 s und 10 s vor/zurück, Einzelbild vor/zurück (genau ein Bild pro Klick), Tempo 0,25x bis 2x (per Taste 0,1x bis 4x), Szene in Schleife, „Zum Ereignis“ |
| Analyse | Stift, Pfeil, Laufweg, Linie, Kreis, Zone, Spotlight, Text in 5 Farben und 3 Stärken, Zoom 1x bis 6x, Zeichnungen an Szenen heften, Standbild als PNG |
| Bearbeiten | Szenen markieren, bearbeiten, löschen, Spielinfos ändern, alle Szenen zeitlich verschieben, Speichern als `.hdspiel` |
| Updates | Sucht bei GitHub nach neuen Versionen. Installierte Version: Klick auf „Jetzt aktualisieren“. Portable: Link zum Herunterladen. Abschaltbar in den Einstellungen. |
| Nutzungshinweis | Vor dem ersten Ansehen eines Pakets muss der Empfänger die Nutzungsbedingungen bestätigen |
| Design | Wie das Highlight Desk: dunkles Grün-Schwarz, rot-blaue Kopfzeile mit Spielstand, grüner Akzent, H-Logo, Logo silasgrbwsk. Fotografie |


## Zwei Varianten

| | Portable | Installer |
|---|---|---|
| Datei | `Highlight-Desk-Viewer-Portable-3.1.0.exe` | `Highlight-Desk-Viewer-Setup-3.1.0.exe` |
| Installation | keine, keine Adminrechte | nach `C:\Program Files\Highlight Desk Viewer` |
| Erster Start | entpackt sich einmalig nach `%LOCALAPPDATA%\Highlight Desk Viewer\Programm\<Version>` | sofort |
| Verknüpfungen | keine | Desktop und Startmenü |
| `.hdspiel` per Doppelklick | erst nach „Öffnen mit“ | ja, wird verknüpft |
| ZIP-Pakete | ins Fenster ziehen oder „Öffnen mit“ | Viewer steht bei „Öffnen mit“ |
| Update | Hinweis mit Link, neue Exe räumt die alte Version weg | Hinweis im Viewer, ein Klick aktualisiert (einmal Admin-Freigabe) |

Beide Varianten enthalten dasselbe Programm. Einstellungen, zuletzt geöffnete Spiele und Zustimmungen zum Nutzungshinweis liegen in `%APPDATA%\Highlight Desk Viewer`.


## Update veröffentlichen

1. Änderungen in `viewer/src/` machen, Version in `viewer/src/package.json` erhöhen (Regeln in der `CLAUDE.md` im Wurzelordner).
2. Eintrag oben in `viewer/src/Update_Log.txt` und in `viewer/docs/CHANGELOG.md`.
3. Test: `python viewer/tests/fake_github.py 8799` starten, dann `node viewer/tests/update_test.js viewer/src 8799`.
4. Committen und nach `main` pushen.
5. Erst nach Freigabe durch Silas den Tag setzen, zum Beispiel für 3.1.0:
   `git tag viewer-v3.1.0` und `git push origin viewer-v3.1.0`.
   Der Workflow „Viewer Release bauen“ baut Portable, Setup und ZIP und legt das Release an.
   Danach sehen alle installierten Viewer das Update innerhalb von 6 Stunden.

Der Tag muss genau zur Version in `package.json` passen, sonst bricht der Workflow ab.
Ein Release als Entwurf oder Vorabversion wird von den Viewern nicht angeboten.


## Ablauf vom Spiel zum Trainer

1. Im Highlight Desk wird das Spiel aufgenommen und getaggt.
2. Im Highlight Desk unter Einstellungen, System, „Spiel für den Viewer“ wird das Paket erstellt: `<Spiel> Viewer-Paket.zip`.
3. Das ZIP geht per WeTransfer, Google Drive oder USB-Stick an den Trainer, zusammen mit der Viewer-Exe.
4. Der Trainer startet den Viewer und öffnet die ZIP-Datei. Der Viewer entpackt sie selbst.
5. Beim ersten Öffnen bestätigt der Trainer den Nutzungshinweis, danach ist das Spiel frei.


## Hinweis zum Herunterladen

Die Claude-App lässt `.exe`-Dateien nicht direkt herunterladen. Die Programme werden deshalb immer in einer ZIP-Datei ausgeliefert. Nach dem Herunterladen entpacken (Rechtsklick, „Alle extrahieren“).

Windows zeigt bei nicht signierten Programmen beim ersten Start „Der Computer wurde durch Windows geschützt“. Dann auf „Weitere Informationen“ und „Trotzdem ausführen“ klicken.


## Kontakt

silasgrbwsk. Fotografie · Silas Grabowski · Althusiusstraße 2B, 26723 Emden
info@silasgrbwskfotografie.de · +49 170 8180514
