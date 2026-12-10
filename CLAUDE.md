# Highlight Desk: Projektkontext für Claude Code

Dieses Repository bündelt alle Teile von **Highlight Desk**, der Software von Silas Grabowski
(silasgrbwsk. Fotografie, Emden) zur Begleitung von Vereinsspielen: Tagger, OBS Scoreboard,
Banner, Replays, Highlight Editor, Reel, Trainer Analyse, Kommentator Panel, Stream, Viewer.
Hauptsportarten: American Football (Emden Tigers), Fußball, Handball.

Sprache: Antworten, Oberflächen, Logs und Anleitungen immer auf **Deutsch**.
In Texten für Kunden und Social Media **keine Gedankenstriche (–)** verwenden.

## Ordner

| Ordner | Inhalt | Version | Quellcode |
|---|---|---|---|
| `desk/` | Highlight Desk Hauptprogramm: `start.py` (Python Server, nur Standardbibliothek) und alle HTML Seiten, OBS Theme in `obs-theme/`. | 2.48.0 | Ja |
| `desk/hd-tls.exe` | Erzeugt das lokale HTTPS Zertifikat (Go), muss neben start.py liegen. | | Nein, nur exe |
| `cam/src/` | Highlight-Desk Cam Sender und Empfänger (Go, walk GUI, ffmpeg, eigene virtuelle Kamera `hdvcam`, NSIS Installer). Bauen: `cam/src/build.sh`. Doku in `cam/docs/`, Hilfsskripte in `cam/Hilfsskripte/`. ffmpeg (`third_party/ffmpeg/latest` und `7.1.1`) ist nicht im Repo. Raspberry Pi Empfänger: Code `cam/src/cmd/raspi`, Skripte und Anleitung `cam/raspi/` (Bauen: `cam/raspi/build.sh`). | 1.3.2 | Ja |
| `viewer/src/` | Highlight Desk Viewer (Electron, Portable exe + Installer über NSIS, öffnet Viewer-Paket ZIP und `.hdspiel`, Nutzungshinweis). Doku in `viewer/docs/` (u. a. `hdspiel-Format.md`, `Entwicklung.md`). | 3.1.0 | Ja |
| `viewer-creator/` | Viewer Creator: erstellt aus MP4 + CSV das Viewer-Paket (Go, Oberfläche im Browser). Quelle in `src/` (seit 1.2.0 neu gebaut), bauen mit `src/build.sh`. Updates über Release Tags `creator-v`. | 1.3.0 | Ja |
| `android/` | Highlight Desk Training, Android App für das Tablet (Kotlin, Gradle). APK baut GitHub Actions (`.github/workflows/android-apk.yml`). 0.6.0 baut in GitHub Actions, auf dem Tablet noch nicht getestet. Updates über Releases mit Tag `android-v`. | 0.6.0 | Ja |
| `design/` | Logos, Hintergründe, Windows Theme, OBS Theme, Etiketten, Stream Deck Symbole, Werbung. | | Ja |
| `webseite/` | Werbe Webseite für das Highlight Desk (statisch, Inter Schrift). | | Ja |
| `docs/` | `Chat-Doku.md`, Vertrag für Aufträge, `Uebergabe-Prompt.md`. | | Ja |
| `Pakete/` | Fertige Auslieferungen als ZIP (Setups, alte Versionen, Demo, Musik). **Nur lokal**, steht in `.gitignore`, weil GitHub keine Dateien über 100 MB annimmt. | | |

Jeder Ordner hat eine `README.md` (Beschreibung, Versionen, offene Punkte). Eine eigene `CLAUDE.md` pro
Ordner kommt aus der Übergabe des jeweiligen Claude Chats dazu (Hauptprogramm, Coach, Cam, Viewer usw.).
Wenn in einem Ordner gearbeitet wird, zuerst dessen `README.md` und `CLAUDE.md` lesen. Diese Datei hier gilt für alle Teile.

Nicht im Repo: `desk/daten/`, echte `desk/config.json`, ffmpeg, Build Ausgaben, `Pakete/`.

## Fehlende Quellen

- **Setup / Installer** von Highlight Desk (`Highlight-Desk-Setup-VERSION.exe`, Go, Oberfläche über Edge/Chrome): Quelle fehlt.
  Seit 2.46.0 wurden neue Programmdateien nur in die bestehende Setup exe eingesetzt. Ein neuer Installer
  muss neu gebaut werden (z. B. NSIS wie bei Cam und Viewer) und dabei alle Regeln unten erfüllen.
- **hd-tls.exe**: Quelle fehlt.
- **Highlight Desk Film** (QwikCut ähnliche Plattform) und **Coach**: noch nicht im Repo.

Vor einem Neubau zuerst Silas fragen, ob er die Quelle noch hat.

## Aufräumen (erledigt am 04.12.2026)

Doppelte und veraltete Dateien aus der ersten Übernahme sind entfernt (`cam/` Altdateien, `cam/bin/`,
`viewer/bin/`, `branding/` → jetzt `design/logo/`, `desk/statistik.html`). Der Android Workflow liegt in
`.github/workflows/android-apk.yml`.

## Highlight Desk (desk/) Architektur

- `start.py`: lokaler HTTP(S) Server (`ThreadingHTTPServer`), Port 8765, nur Python Standardbibliothek
  (Python 3.8+, Installer nutzt 3.12). Hält Spielstand und Uhr synchron, spricht mit OBS über
  obs-websocket (Port 4455), legt Szenen und Browserquellen selbst an, Replay Puffer, Aufnahme.
  Version steht in `start.py` (`VERSION = "..."`) **und** in `VERSION.txt`. Beide immer gleich halten.
- Seiten (alles einzelne HTML Dateien mit eingebettetem CSS/JS): `login`, `tagger`, `scoreboard`
  (OBS Browserquelle, `pos=bc|tc`, `style=classic`), `replays`, `highlights` (Highlight Editor + Reel),
  `trainer` (Analyse Seite, ohne Login), `kommentator`, `kommentar`, `stream`, `export`, `sponsoren`,
  `sponsor`, `vereine` (Mannschaftsprofile), `vorbereitung`, `sicherung`, `technik`,
  `handy`, `users`, `info`, `anleitung`, `fx`.
- `hd-health.js`: Warnleiste (Speicherplatz, OBS Aufnahme) und Auto Beenden, wenn alle Fenster zu sind.
- `mp4fix.py`: Reparatur von MP4 Dateien.
- `streamdeck/`: Tastenbilder für das Elgato Stream Deck XL (nur American Football: Down und
  Distance, Run/Pass/Defense/Special Teams für Heim und Gast).
- `Musik/`, `anleitung/`: Inhalte, die mit installiert werden.
- Laufzeitdaten in `daten/` (state.json, vereine.json, users.json, replays.csv, replay_map.json,
  tls/, backup/, server.log).
- Viewer Austauschformat `.hdspiel` (JSON, `"format": "highlight-desk-spiel"`), Viewer-Paket als ZIP.

Design (dunkles Thema): `--bg:#0a0e0c`, `#131a16`, Akzent grün `#19b45a` (laut design/README.md), Heim rot `--home:#c8202f`,
Gast blau `--away:#1470b8`. Football Scoreboard Schrift: Bahnschrift.
Werbematerial immer mit dem echten Design und Logo aus diesem Repo, nichts neu erfinden.
FT Groß-Midlum Clips bekommen im Highlight Editor immer den roten Hintergrund.

## Regeln von Silas (immer einhalten)

**Versionen**
- Kleine Anpassungen und Änderungen im Hintergrund (HTTPS, Auto Beenden, Prozessname, Bugfixes):
  hintere Zahlen hochzählen (2.47.0 → 2.47.1).
- Neue Funktionen, die der Benutzer sieht: mittlere/vordere Zahl (2.47.0 → 2.48.0, große Sprünge → 3.0.0).
- Jede Version bekommt einen Eintrag oben in `Update_Log.txt` (Datum, was neu/geändert, was wie geprüft wurde,
  ehrlich vermerken wenn nur im Browser/Demo und nicht mit echtem OBS getestet).

**Auslieferung**
- Highlight Desk immer als Setup exe **und** als ZIP ausgeben.
- Setup Name: `Highlight-Desk-Setup-VERSION.exe`, `Update_Log.txt` immer beilegen.
- Installation nach `C:\Program Files\Highlight Desk`, Clips nach `Videos\Highlight Desk`,
  Spielaufnahme nach `Videos\Highlight Desk Aufnahmen`. Setup erkennt Updates selbst und behält
  Spielstände, Vereine, Replays und config.json.
- Start im Standard Browser mit der IP des Geräts statt localhost.
- Standard OBS WebSocket Passwort: `highlight-desk`, änderbar in den Einstellungen unter System.
- Installer lassen die ffmpeg Version wählen (neueste oder 7.1.1) und prüfen automatisch, welche läuft.
  Der Streaming PC "highlight-desk" hat eine GTX 1060 6GB mit Treiber 581.57: NVENC geht nur mit ffmpeg 7.1.1.
- Updates für Highlight Desk (ab 2.54.0): Installierte Programme prüfen beim Start die GitHub Tags `desk-vX.Y.Z`.
  Ein Tag ist eine Veröffentlichung an alle Geräte, also nur nach Silas' Freigabe setzen und pushen.
- Viewer: Portable exe und zusätzlich Installer. An Kunden: eine ZIP mit Viewer, eine separate ZIP mit dem Spiel.
- Silas kann exe Dateien aus dem Chat oft nicht herunterladen. Bei Claude Code einfach lokal in einen
  Ordner `dist/` bauen.

**Funktionen / Wünsche**
- Mannschaftsprofile statt Vereinsprofile. Keinen Fussball.de Import für Mannschaften, keine Internet Logosuche.
- Trainer Seite ohne Login, erreichbar unter `192.168.178.199/trainer` im WLAN "Higlight-Desk".
- Domain: `highlight-desk.silasgrbwskfotografie.de` (ohne Portangabe).
- Exporte im Highlight Editor: Speicherort wählbar, auch Netzlaufwerk.

## Hardware und Umgebung

- Streaming/OBS PC "highlight-desk" (Windows, per Kabel), Kommentator Notebook Lenovo 13w Yoga Gen 2 (Windows 11).
- Entwicklungs PC "silas-pc" (Windows, Git und Node.js installiert).
- Kamera Canon R7 → Feelworld F5 Pro X → HDMI ca. 10 m → Elgato Capture Card. OBS Studio 30.2+.
- Netz: Telekom LTE+ Router, lokales WLAN für Trainer Tablets.

## Arbeitsweise

- Vor größeren Umbauten kurz den Plan nennen. Nach Änderungen Version + Update_Log pflegen.
- Testen: `cd desk && python start.py` (läuft ohne OBS; legt `daten/` an). Mit `config.example.json`
  als Vorlage für `config.json`.
- Nichts aus `daten/` oder echte Passwörter committen.
