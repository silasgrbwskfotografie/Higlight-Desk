# Highlight Desk (Hauptsystem)

Python Server (nur Standardbibliothek) mit Weboberfläche, steuert OBS über WebSocket.
Installation nach `C:\Program Files`, Clips nach `Videos\Highlight Desk`, Spielaufnahme nach `Videos\Highlight Desk Aufnahmen`.

### 2.45.0: Speicherort im Highlight Editor
- Unter "Exportieren" gibt es "Ordner wählen". Jeder Ordner geht, auch ein Netzlaufwerk aus dem Explorer.
- Danach landen Clips, Replays und die Clip ZIP direkt dort statt im Download Ordner. Gleiche Namen bekommen (2), (3) usw.
- Auswahl gilt pro Browser und Rechner. Nach einem Browser Neustart fragt Chrome oder Edge beim ersten Klick einmal nach der Erlaubnis.
- Klappt das Speichern nicht, wird normal heruntergeladen. "Zurücksetzen" stellt den Standard wieder her.
- Voraussetzung: Chrome oder Edge und https.

### 2.46.0: Timeouts bei American Football
- Drei Striche unter jedem Teamnamen, jede Auszeit blendet einen aus, zur Halbzeit wieder drei.
- Timeout Einblendung im Scoreboard (Team, verbleibende Timeouts, Viertel).
- Beides schaltbar unter Einstellungen, Anzeige.
- Die Auszeit muss im Tagger Heim oder Gast zugeordnet sein.

### 2.47.0 bis 2.47.2: Neue Football Punkteleiste und Szene
- Leiste im TV Stil: Heim mit Logo und Timeouts, Punkte, Viertel (1ST bis 4TH) in der Mitte, Punkte, Gast gespiegelt.
- Teamfarben als Verlauf, Farbstreifen unter der Leiste, Down und Distance als gelber Reiter über der Mitte.
- Schrift Bahnschrift (bei Windows dabei). Lange Teamnamen werden automatisch kleiner.
- 2.47.1: Leiste deutlich größer, Logos frei stehend ohne Kreis.
- 2.47.1: Einblendungen (Timeout, Touchdown) hängen direkt an der Leiste und fahren dahinter hervor. Down und Distance wird solange ausgeblendet.
- 2.47.2: Einblendungen schmaler, bündig auf dem geraden Teil der Leiste.
- Neue OBS Szene "Spiel Football" mit Leiste unten mittig. Beim ersten Anlegen übernimmt sie Kamera und Aufnahmequellen aus "Spiel". Sponsoren und Übergänge sind auch drin.
- Die Automatik schaltet bei American Football zu Spielbeginn und nach der Halbzeit in "Spiel Football".
- Scoreboard Adresse kann `pos=bc` (unten mittig) und `pos=tc` (oben mittig). Die alte Leiste gibt es mit `style=classic`.

### 2.48.0: Eigenes OBS Theme
- Theme "Highlight Desk": dunkles Grün, grüne Akzente, Stream und Aufnahme in Torinrot.
- Variante von Yami nach dem Muster der Stile, die OBS mitliefert. Braucht OBS 30 oder neuer.
- Highlight Desk kopiert es beim Start nach `%APPDATA%\obs-studio\themes`.
- In OBS: Einstellungen, Darstellung, Thema "Yami", Stil "Highlight Desk". OBS einmal neu starten.
- Von Hand: `Yami_HighlightDesk.ovt` in den Ordner oben kopieren.

### 2.58.0: Einblendungen neu gestaltet
- Gleiche Gestaltung in `scoreboard.html`, `info.html`, `fx.html` und `sponsor.html`, die Farben stehen jeweils oben im CSS. Ohne `color-mix`, `scale:` und `translate:`, weil OBS 30 vermutlich einen älteren Browser mitbringt.
- Scoreboard: Fußball gestapelt (Klasse `fu`), oben links, Einblendungen dort mit `ek()` auf 72 % verkleinert. Höchstens drei Ereignisse untereinander (100, 88, 78 %), siehe `stack()`; Karten haben zwei Plätze (`#kb`, `#kb2`). Handball (Klasse `hb`) oben mittig, Ereignisse als Karte oben links mit Serie und Wurfquote (`handballStats()`). American Football (Klasse `nfl`) unten mittig.
- Prüfstand: `python desk/tests/einblendungen.py`, dann http://localhost:8798. Zeigt alle Einblendungen mit normalen, extremen und leeren Daten. Nach jeder Änderung an einer Einblendung dort ansehen.

### 2.57.0: Aufstellung im Stream
- Auswahl im Tagger, Anzeige in `fx.html` (OBS Quelle "Highlight-FX", in allen Szenen). Auswahl in `daten/aufstellung.json`, Kader aus dem Spielstand.
- `/api/lineup` (lesen und speichern), `/api/lineup/show` (`side`: h, a, both oder leer, `dur` in Sekunden).

### 2.56.0: Spiel abschließen
- Knopf im Tagger: Aufnahme stoppen, Sicherung, Ordner `DATUM Heim gegen Gast` im Aufnahme Ordner, auf Wunsch Viewer Paket (`/api/finish`, `finish_run`).
- Dateien kommen als Hardlink in den Ordner (kein doppelter Platz), auf ein anderes Laufwerk als Kopie.
- Test: `python desk/tests/test_finish.py` (braucht ffmpeg).

### 2.55.0: Setup, QR-Code, angemeldet bleiben
- Setup und ZIP bauen: `python desk/installer/build.py` (NSIS nötig, ffmpeg über `FFMPEG_DIR` oder `cam/src/third_party/ffmpeg`). Ergebnis in `dist/`.
- `installer/setup.nsi` zeigt die Seiten, die Arbeit machen `install.ps1 -Setup` und `setup_config.py` (config.json, OBS, Zertifikat).
- Test an einer Kopie: `python desk/tests/test_update.py desk`. `tests/test_setup.ps1` läuft nur auf dem GitHub Rechner.
- `.github/workflows/desk-release.yml` baut und testet bei jedem Push auf `main` und legt bei einem Tag `desk-vX.Y.Z` das Release an.
- Seit 2.59.0 ohne Anmeldung, seit 2.59.2 ist der Anmeldecode ganz entfernt (keine Benutzer, keine Sitzungen, keine Rollen). `daten/users.json` und `daten/sessions.json` alter Installationen bleiben liegen und werden ignoriert. `/login` und `/users` leiten zum Tagger.

### 2.54.0: Updates über GitHub
- Prüft beim Start und alle 6 Stunden die Releases `desk-vX.Y.Z` im öffentlichen Repo (2.54.0 selbst: die Tags), zeigt oben "Jetzt aktualisieren".
- Update ersetzt nur Programmdateien aus `desk/`, sichert die alten in `daten/backup/programm-VERSION`, startet neu.
- **Update veröffentlichen:** Version und Update_Log pflegen, committen, nach `main` pushen, dann `git tag desk-vX.Y.Z` und `git push origin desk-vX.Y.Z` (Release baut GitHub).
- Abschalten mit `"update_check": false` in config.json.

### 2.53.0: Einfacher bedienen
- Vorlagen pro Mannschaft in der Vorbereitung (inkl. aktive Sponsoren).
- Meldungen oben mit Lösungsknopf (OBS starten, Passwort prüfen, Aufnahme starten, Sprung zu Technik).
- ? neben Überschriften öffnet den passenden Abschnitt der Anleitung (`/anleitung#t=Titelanfang`).

### 2.52.0: Kamera über Canon CCAPI
- Technik, Karte "Kamera": Akku, Speicherkarte und Temperatur mit Warnung oben auf allen Seiten.
- Belichtung aus der Ferne (ISO, Verschlusszeit, Blende, Weißabgleich) und drei Voreinstellungen (Sonne, Bewölkt, Flutlicht).
- Einstellungen in `daten/kamera.json`. Nur mit nachgebauter Kamera getestet.

### 2.51.0: Spickzettel für den Kommentator
- Kommentator Panel: Markierungen pro Mannschaft im Vergleich und die aktivsten Spieler, live aus dem Tagger.
- Replay Übergang (fx.html) im Broadcast Design.

### 2.50.0: Generalprobe, Flag Einblendung
- Technik, "Generalprobe starten": Scoreboard in OBS zeigt 30 s alle Einblendungen mit Testdaten, danach Sponsor. Spielstand bleibt unverändert.
- American Football: gelbe FLAG Einblendung bei Penalty Flag (Tagger oder Stream Deck).
- Auto Beenden zählt Trainer Tablets und OBS Seiten als offene Fenster.
- Statistik Reste entfernt, "Vereinsprofile" heißt jetzt "Mannschaftsprofile".

### 2.49.0: Broadcast Design
- Alle Seiten im TV Stil: Bahnschrift, kantige Flächen, grüne Kanten, Senderleiste oben in Heim Rot, Grün und Gast Blau.
- Tagger Kopf mit schräg geteilten Teamfarben, Scoreboard und Einblendungen kantig mit flächigen Teamfarben.
- Design steht in `hd-broadcast.css`, `start.py` setzt es in jede Bedienseite ein (nicht in die OBS Seiten, die haben ihr eigenes CSS).

### Hinweise zum Test
- Leiste und Einblendungen im Browser mit der Demo Ansicht geprüft, Szenen Einrichtung mit einem nachgebauten OBS.
- Nicht in einem echten OBS und nicht mit dem installierten Setup getestet.
- Ab 2.46.0 wurden die neuen Programmdateien in die bestehende Setup exe eingesetzt (Quellcode des Setups war nach einem Zurücksetzen der Umgebung weg). Inhalt geprüft, auf Windows nicht gestartet. Seit 2.55.0 gibt es ein neues Setup mit Quelle.


## 4. Sonstiges aus dem Chat

## Stromversorgung

**Powerstation (AFERIY 2400 W, 2048 Wh) als USV:**
- Nutzbar etwa 1750 Wh. Geschätzter Verbrauch des Setups (PC mit OBS, Monitor, Kommentator Notebook, Router, Kleinkram): 220 bis 310 W.
- Laufzeit grob 5 bis 7 Stunden. Genau: 1750 geteilt durch die angezeigten Watt.
- Umschaltzeit prüfen (unter etwa 20 ms läuft ein PC meist durch) und vorher testen.


## Inhalt dieser ZIP

| Datei / Ordner | Was |
|---|---|
| `Highlight-Desk-Setup-2.48.0-Installer.zip` | Setup für Windows, aktuelle Version (exe in der ZIP) |
| `Highlight-Desk.zip` | Gleiche Version ohne Setup |
| `Update_Log.txt` | Alle Versionen von 1.0.0 bis 2.48.0 mit Änderungen |
| `Yami_HighlightDesk.ovt` | OBS Theme zum Kopieren nach `%APPDATA%\obs-studio\themes` |
| `Football-Leiste-Vorschau.png` | Vorschau der Football Punkteleiste (Demo) |
| `Quellcode highlight-system/` | Kompletter Programmordner |
| `Highlight-Desk-Demo.zip` | Demo Version |
| `Musik-Bibliothek.zip` | Musik für Highlights |
| `Alte Versionen/` | Setups 2.44 bis 2.47.2, erste Tagger und altes Scoreboard |

## Offen
- Football Leiste, Timeouts, Szene "Spiel Football" und OBS Theme in echtem OBS testen.
- Broadcast Design (2.49.0) in echtem OBS und auf dem Tablet ansehen.
- Setup (2.55.0) auf einem echten PC mit Administratorrechten testen.
- Neue Einblendungen (2.58.0) und Aufstellung (2.57.0) in echtem OBS ansehen.
- "Spiel abschließen" (2.56.0) mit echtem OBS und ganzer Spielaufnahme testen.
- Knöpfe "OBS starten" und "Aufnahme starten" (2.53.0) mit echtem OBS testen.
- Kamera Anbindung (2.52.0) mit der echten R7 testen: welche Einstellungen gehen im Videomodus, Akku und Temperatur Werte.

Bei SmartScreen oder Defender: "Weitere Informationen", dann "Trotzdem ausführen".
