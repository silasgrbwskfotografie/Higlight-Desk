# Highlight Desk Viewer · Kurzanleitung

silasgrbwsk. Fotografie · Version 3.1.0


## 1. Starten

Es gibt den Viewer in zwei Varianten, beide können dasselbe.

**Portabel:** `Highlight-Desk-Viewer-Portable-3.1.0.exe` per Doppelklick starten. Keine Installation, keine Adminrechte. Die Exe kann überall liegen: Desktop, Downloads oder USB-Stick. Beim ersten Start wird der Viewer einige Sekunden vorbereitet, danach startet er sofort.

**Installer:** `Highlight-Desk-Viewer-Setup-3.1.0.exe` ausführen. Legt eine Verknüpfung auf dem Desktop und im Startmenü an, `.hdspiel`-Dateien öffnen sich danach per Doppelklick. Ein neuer Installer aktualisiert eine vorhandene Installation.

Meldet Windows „Der Computer wurde durch Windows geschützt“: auf **Weitere Informationen** und dann **Trotzdem ausführen** klicken.


## 2. Spiel öffnen

Viewer starten, **Spiel öffnen** klicken und das Viewer-Paket (`… Viewer-Paket.zip`) auswählen. Das Paket muss vorher **nicht** entpackt werden. Der Viewer entpackt es selbst in einen Ordner neben der ZIP-Datei, zeigt dabei einen Fortschrittsbalken und öffnet danach das Spiel. Beim nächsten Mal geht das sofort, weil nichts doppelt entpackt wird.

Statt „Spiel öffnen“ kann die ZIP-Datei auch ins Fenster gezogen werden.

Bereits entpackt? Dann die `.hdspiel`-Datei öffnen. Das Video muss im selben Ordner liegen.

Tipp: Rechtsklick auf ZIP oder `.hdspiel`, **Öffnen mit**, **Andere App auswählen** und die Viewer-Exe wählen.


## 3. Nutzungshinweis

Beim ersten Öffnen eines Spiels erscheint der Nutzungshinweis. Häkchen setzen und **Akzeptieren und Viewer öffnen** klicken. Der Text ist danach jederzeit über **§ Nutzungshinweis** unten links aufrufbar, mit Datum und Uhrzeit der Zustimmung.


## 4. Ansehen

Links stehen alle Szenen. Ein Klick springt direkt hin (3 Sekunden vorher). In der Zeitleiste sind die Szenen markiert: oben Heim, unten Gast. Mit der Maus über eine Markierung fahren zeigt die Szene.

| Taste | Funktion |
|---|---|
| Leertaste | Abspielen / Pause |
| Pfeil links / rechts | 5 Sekunden zurück / vor |
| Umschalt + Pfeil links / rechts | 10 Sekunden |
| Komma / Punkt | Einzelbild zurück / vor |
| Pfeil hoch / runter | vorherige / nächste Szene |
| J / K / L | langsamer / Pause / schneller |
| Q | Szene in Schleife |
| F | Vollbild |
| B | Szenenliste ein / aus |
| Mausrad, + / - / 0 | Zoom, zurücksetzen |
| M | Szene an dieser Stelle markieren |
| Strg + S | Speichern |
| ? | Hilfe |


## 5. Analysieren

**Zeichnen** (Taste D) öffnet die Werkzeuge. Beim Zeichnen hält das Video an.

| Taste | Werkzeug |
|---|---|
| P | Stift (Freihand) |
| A | Pfeil |
| W | Laufweg (gestrichelt mit Pfeilspitze) |
| L | Linie |
| E | Kreis um einen Spieler |
| R | Zone |
| S | Spotlight (Rest wird abgedunkelt) |
| T | Text |
| 1 bis 5 | Farbe: Rot, Gelb, Weiß, Grün, Blau |
| Strg + Z | Zurück |
| C | Zeichnung löschen |
| Strg + D | Zeichnung an die Szene heften |
| Esc | Zeichnen beenden |

**An Szene heften** speichert die Zeichnung an der Szene. Beim Abspielen hält das Video genau an dieser Stelle an und zeigt die Zeichnung, mit der Leertaste geht es weiter.

**Bild speichern** (Strg + P) legt ein Standbild mit Zeichnung als PNG ab.


## 6. Spiel aus dem Highlight Desk

Das Spielvideo und die Datei `daten\state.json` aus dem Highlight Desk in einen Ordner legen und `state.json` im Viewer öffnen. Liegt im Ordner nur ein Video, wird es automatisch genommen, sonst fragt der Viewer nach dem Video. Mit **Speichern** entsteht daraus eine `.hdspiel`-Datei zum Weitergeben.


## 7. Spiel verschicken

Im Highlight Desk **Paket mit Video herunterladen (ZIP)** wählen und die ZIP-Datei zum Beispiel per WeTransfer, Google Drive oder USB-Stick weitergeben. Der Empfänger startet die Viewer-Exe und öffnet die ZIP-Datei.


## 8. Wenn etwas hakt

| Problem | Lösung |
|---|---|
| Video lässt sich nicht abspielen | Am besten MP4 mit H.264. HEVC/H.265 wird nicht abgespielt. OBS-Aufnahmen im MKV-Format über „Datei, Aufnahmen remuxen“ in MP4 umwandeln. |
| Video nicht gefunden | Video und `.hdspiel` müssen im selben Ordner liegen. Sonst fragt der Viewer nach dem Video. |
| Szenen passen zeitlich nicht | Oben auf die Teamnamen klicken (Spielinfos) und alle Szenen um X Sekunden verschieben. |
| Zu wenig Speicherplatz | Ein ganzes Spiel ist mehrere GB groß. Der Viewer sagt, wie viel Platz zum Entpacken nötig ist. |

Fragen: info@silasgrbwskfotografie.de


## Updates

Der installierte Viewer meldet sich unten rechts, wenn es eine neue Version gibt. Ein Klick auf „Jetzt aktualisieren“ lädt sie, Windows fragt einmal nach der Freigabe, danach startet der Viewer neu. Spiele und Einstellungen bleiben erhalten. Die portable Version zeigt nur einen Link zum Herunterladen. Wer das nicht möchte, schaltet es in den Einstellungen unter „Nach neuen Versionen suchen“ aus. Dabei wird nur bei GitHub nachgefragt, es werden keine Daten gesendet.
