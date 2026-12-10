# Changelog · Highlight Desk Viewer

silasgrbwsk. Fotografie

## Version 3.1.0 (10.12.2026)

- Neu: Update über GitHub. Der Viewer prüft kurz nach dem Start und alle 6 Stunden, ob es eine neue Version gibt (Tags `viewer-vX.Y.Z`), und zeigt dann unten rechts einen Hinweis mit "Jetzt aktualisieren" und "Was ist neu".
- Installierte Version: lädt das Setup aus dem Release, prüft Name, Größe und Inhalt, installiert still mit einer Admin-Abfrage und startet neu. Einstellungen und Spiele bleiben erhalten.
- Portable Version: nur Hinweis mit Link zum Herunterladen.
- Kein Update, solange ein Video läuft oder ungespeicherte Änderungen da sind. Abschaltbar in den Einstellungen. Im Nutzungshinweis erwähnt.
- Workflow `.github/workflows/viewer-release.yml` baut Portable, Setup und ZIP beim Tag und hängt sie an das Release.

## Version 3.0.0 (21.10.2026)

- Neu: Nutzungshinweis für Viewer-Pakete. Beim ersten Öffnen eines Pakets legt sich der Hinweis über den Viewer, das Video ist bis dahin gesperrt. Der Empfänger setzt ein Häkchen und klickt "Akzeptieren und Viewer öffnen". "Ablehnen" schließt das Spiel wieder.
- Die Zustimmung wird pro Paket mit Datum, Uhrzeit und Windows-Benutzer auf dem Gerät gespeichert (nutzungshinweis-zustimmungen.json im Benutzerordner des Viewers). Es werden keine Daten verschickt.
- Unten links in der Szenenliste ruft "§ Nutzungshinweis" den Text jederzeit wieder auf, mit Zeitpunkt der Zustimmung. Auch über die Hilfe (?) erreichbar.
- Spiel, Datum, Empfänger und Paket-ID kommen aus der .hdspiel (neues Feld "nutzungshinweis"). Fehlt es, werden Spiel und Datum aus den Spieldaten genommen.
- Behoben: Die Anzeige "Paket wird entpackt" konnte nach dem Entpacken stehen bleiben und das Fenster verdecken.

## Version 2.0.1 (21.10.2026)

- Einzelbild vor/zurück ("Bild", Komma, Punkt): jeder Klick zeigt jetzt genau ein neues Bild, auch bei 25, 30 und 60 Bildern pro Sekunde. Vorher waren teils mehrere Klicks nötig, weil die Bildrate falsch gemessen wurde.
- Die Bildrate wird beim Öffnen unsichtbar im Hintergrund gemessen, der Einzelbild-Schritt stimmt also auch, ohne dass das Video vorher lief
- Schnelle Klicks hintereinander gehen nicht verloren
- Wieder als Installer erhältlich, zusätzlich zur portablen Exe. Der Installer trägt den Viewer bei "Öffnen mit" für ZIP-Pakete ein und verknüpft .hdspiel-Dateien für den Doppelklick.

## Version 2.0.0 (20.10.2026)

- Viewer-Paket (ZIP) aus dem Highlight Desk direkt öffnen: über "Spiel öffnen", per Ziehen ins Fenster oder per "Öffnen mit"
- Das Paket wird automatisch neben der ZIP-Datei entpackt, mit Fortschrittsanzeige. Danach öffnet sich das Spiel sofort.
- Ist das Paket schon entpackt, wird nichts doppelt kopiert und eigene Szenen und Zeichnungen in der .hdspiel bleiben erhalten
- Ist neben der ZIP kein Platz oder keine Schreibberechtigung, wird in den Benutzerordner entpackt
- Große Videos über 4 GB werden unterstützt

## Version 1.0.1 (20.10.2026)

- Viewer ist jetzt ein portables Programm: eine einzelne Exe, keine Installation und keine Adminrechte nötig
- Die Exe zeigt das Highlight-Desk-Icon
- Beim ersten Start wird der Viewer einmalig vorbereitet (einige Sekunden), danach startet er sofort
- Eine neue Version räumt die alte automatisch weg
- .hdspiel-Dateien lassen sich per "Öffnen mit" oder per Ziehen ins Fenster öffnen

## Version 1.0.0 (20.10.2026)

Erste Version.

**Programm**

- Eigenständiges Windows-Programm, eine Setup-Exe, sonst muss nichts installiert werden
- Design wie das Highlight Desk (Farben, Kopfzeile mit Spielstand, Knöpfe, Logo)

**Wiedergabe**

- Komplettes Spielvideo abspielen (MP4/H.264 empfohlen, außerdem MOV, WebM, MKV)
- Spulen: 5 s und 10 s vor/zurück, Einzelbild vor/zurück
- Tempo 0,25x bis 2x, mit J und L auch 0,1x bis 4x
- Szene in Schleife wiederholen, "Zum Ereignis" springt genau auf den Moment
- Zoom 1x, 2x, 3x oder mit dem Mausrad bis 600 %
- Vollbild, Szenenliste ein- und ausblendbar

**Zeitleiste und Szenen**

- Szenen als Markierungen in der Zeitleiste, Heim oben, Gast unten
- Szenenliste an der Seite, Klick springt mit einstellbarem Vorlauf zur Szene
- Filter nach Heim/Gast, Ereignis und Spieler, Suche
- Liste folgt dem Video, aktuelle Szene wird hervorgehoben
- Spielminute aus den Halbzeit-Zeiten (inkl. Nachspielzeit, z. B. 45+2')
- Szenen markieren, bearbeiten und löschen (Taste M)

**Analyse**

- Werkzeuge: Stift, Pfeil, Laufweg, Linie, Kreis, Zone, Spotlight, Text
- 5 Farben, dünn/mittel/dick, Zurück, Alles löschen
- Beim Zeichnen hält das Video automatisch an
- Zeichnungen lassen sich an eine Szene heften und werden mitgespeichert
- Beim Abspielen stoppt das Video an gespeicherten Zeichnungen
- Bild mit Zeichnung als PNG speichern

**Dateien**

- Öffnet .hdspiel-Dateien und den Spielstand aus dem Highlight Desk (daten\state.json)
- Öffnet außerdem replays.csv, eigene CSV/JSON und Videos direkt
- Alle Szenen lassen sich gemeinsam verschieben, falls Video und Szenen nicht zusammenpassen
- Speichern als .hdspiel neben dem Video
- Doppelklick auf eine .hdspiel-Datei öffnet den Viewer

**Installation (nur 1.0.0, ab 1.0.1 portabel)**

- Setup installierte nach C:\Program Files\Highlight Desk Viewer
