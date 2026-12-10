# Highlight-Desk Cam: Projektdokumentation

Stand: 10.12.2026, Version 1.3.2

Diese Datei fasst zusammen, was im Chat entwickelt, entschieden, getestet und behoben wurde.

## 1. Ziel

Ein zweiteiliges Windows-Programm für den Highlight Desk:

- **Sender** (Highlight-Desk-PC mit OBS): greift die OBS Virtual Camera ab und schickt das Bild über das lokale Netzwerk.
- **Empfänger** (Kommentator-Notebook, Windows 11): zeigt das Bild an.
- **Raspberry Pi Empfänger** (ab 1.1.0, Pi 4 oder Pi 5 am Monitor des Kameramanns): zeigt das Bild im Vollbild, nur Strom und Netzwerkkabel nötig. Code in `src/cmd/raspi`, Skripte und Anleitung in `raspi/`.
- Auf beiden Geräten steht das Bild zusätzlich als Kamera **"Highlight-Desk Cam"** für andere Programme bereit (OBS, Browser, Zoom, Teams, Discord).
- Einfache Oberfläche, wählbar 720p oder 1080p und die Bildrate, Verzögerung unter 1 Sekunde, Ton optional.
- Lieferung als Setup (exe) für beide Teile plus kurze Anleitung.

### Vorgaben

- Antworten kurz und auf Deutsch, in Texten keine Gedankenstriche.
- Immer klar sagen, was nur simuliert und was nicht an einem echten Windows-PC getestet wurde.
- Setup-Datei mit Versionsnummer im Namen, zusätzlich als ZIP.
- Update_Log mit allen Versionen.
- Setup erkennt eine vorhandene Installation und aktualisiert sie.
- Versionsschema: Fehlerbehebungen erhöhen nur die letzte Stelle.

### Umgebung

- Sender-PC: Windows mit OBS Studio, NVIDIA GTX 1060, Treiber 581.57, Bitdefender, zusätzlich Webcam Logitech C925e.
- Kommentator-Notebook: Windows 11, im selben Netz (per Kabel bzw. WLAN). Der Kommentator nutzt es zum Anschauen.

## 2. Technische Entscheidungen

### Übertragung

Geprüft wurden NDI, SRT und WebRTC. Gewählt wurde eine eigene, schlanke Lösung:

- Video: H.264 in MPEG-TS über TCP, Port **9710**.
- Automatische Suche des Senders: UDP-Rundruf auf Port **9711**, alternativ feste IP.
- Datenrate: ca. 3 bis 4 Mbit/s bei 720p30, bis ca. 12 Mbit/s bei 1080p60.
- Grund: keine Zusatzsoftware oder Lizenz (NDI), einfache Firewall-Freigabe, stabile Verbindung im LAN, geringe Verzögerung.

### Aufbau

- Programmiersprache Go, Oberfläche mit lxn/walk, für Windows übersetzt.
- Video-Verarbeitung mit mitgeliefertem **ffmpeg** (gyan.dev essentials_build), immer über festen Pfad, nie aus dem PATH.
- **Sender**: ffmpeg liest die Quelle (DirectShow), skaliert und teilt das Bild auf in: Encoder (Netzwerk), Rohbilder für die eigene virtuelle Kamera und eine kleine Vorschau. Ein Relay verteilt den Strom an alle Empfänger und verwirft Rückstau (max. ca. 0,5 s).
- **Empfänger**: TCP-Strom in eine Warteschlange, die Rückstau verwirft (ca. 0,3 s), Dekodierung mit ffmpeg (NVIDIA CUDA, sonst D3D11, sonst CPU), Anzeige per GDI, Vollbild mit Doppelklick oder F11.
- **Encoder**: Automatisch Intel QuickSync, NVIDIA NVENC, AMD AMF oder Software x264, alle auf niedrige Verzögerung eingestellt (keine B-Frames, jede Sekunde ein Schlüsselbild).
- **Installer**: NSIS, mit Grafikkarten-Prüfung, ffmpeg-Auswahlseite, Firewall-Regeln, Startmenü-Eintrag "Kamera reparieren".
- Gemessene Verzögerung wird in beiden Programmen in der Statuszeile angezeigt.

### ffmpeg-Versionen (ab 1.0.3)

- Mitgeliefert: **ffmpeg 9.0.2** (neueste) in `ffmpeg\latest\` und **ffmpeg 7.1.1** in `ffmpeg\7.1.1\`.
- Grund: ffmpeg 9 braucht für NVENC einen NVIDIA-Treiber ab 610. Für die GTX 1060 (Pascal) gibt es nur noch 581.x. Fehlermeldung war "Required: 13.1 Found: 13.0".
- Setup prüft NVENC mit beiden Versionen und empfiehlt die passende. Die Wahl wird gespeichert.
- Sender testet den Encoder vor dem Start und wechselt bei Bedarf auf die andere Version oder auf x264. Kein endloses Neustarten.
- Bestätigt auf dem Sender-PC: "NVIDIA NVENC mit ffmpeg 7.1.1".

### Virtuelle Kamera

| Version | Lösung | Ergebnis |
|---|---|---|
| 1.0.0 bis 1.0.1 | AkVirtualCamera 9.4.1 mit eigenem Setup | Setup brach mit Code 2 ab |
| 1.0.2 | AkVirtualCamera direkt installiert | Kamera wurde nicht gefunden |
| 1.0.4 | AkVirtualCamera selbst gebaut und korrigiert (nur DirectShow, Verbindung über 127.0.0.1 statt 0.0.0.0) | registriert, aber als "(none)" gelistet |
| 1.0.7 | Pin als Aufnahme-Pin (IKsPropertySet), Verbindungsaufbau verbessert | in ffmpeg ok, aber OBS stürzte ab, Browser blendeten alle Kameras aus |
| **1.0.8** | **Eigene Kamera auf Basis der OBS Virtual Camera** (DirectShow, kein Dienst, Bild über gemeinsamen Speicher) | **funktioniert** (Rückmeldung 27.10.2026) |

Details zur Kamera ab 1.0.8:

- Dateien: `C:\Program Files\Highlight-Desk Cam\Kamera\x64` und `\x86` (`hdcam-vcam.dll`, `hdcam-vcam-feed.exe`, `placeholder.png`).
- Eigene CLSID `{7D2A5C1E-4B8F-4E2A-9C61-3F0D8A6B2E55}`, eigener Speicherbereich `HighlightDeskCamVideo`, unabhängig von der OBS Virtual Camera.
- Formate: 1280x720 und 1920x1080 mit 30 und 60 fps, jeweils NV12, I420 und YUY2. Andere Größen werden skaliert.
- Ersatzbild "Kein Signal" im Highlight Desk Design, wenn kein Bild kommt oder etwa 2 Sekunden lang kein neues Bild kommt.
- Das Setup entfernt die alte AkVirtualCamera vollständig.
- Lizenz: OBS Studio GPLv2 oder später, libdshowcapture LGPL 2.1. Quelltext im Ordner `hdvcam` des Quellcodes 1.0.8.

## 3. Versionsverlauf (Kurzfassung)

Die vollständige Liste steht in `Update_Log.md`.

- **1.0.0** Erste Version: Sender, Empfänger, Setup, automatische Suche, Encoder-Auswahl.
- **1.0.1** Highlight Desk Logo als Programmsymbol, Ersatzbild "Kein Signal".
- **1.0.2** Kamera direkt installiert statt AkVirtualCamera-Setup (Code 2), Kamera-Protokoll.
- **1.0.3** Zwei ffmpeg-Versionen, NVENC-Prüfung im Setup, Encoder-Test und Fallback, verständliche Fehlermeldungen.
- **1.0.4** Selbst gebaute, korrigierte AkVirtualCamera.
- **1.0.5** Grünes Bild behoben (automatischer Wechsel des Farbformats), "Kamera reparieren".
- **1.0.6** Kein Fehler mehr beim Überschreiben der Kamera-DLL während eines Updates.
- **1.0.7** Kamera als Aufnahmegerät erkennbar (IKsPropertySet).
- **1.0.8** Neue virtuelle Kamera auf Basis der OBS Virtual Camera, alte Kamera wird entfernt.
- **1.1.0** Raspberry Pi als Monitor-Empfänger (mpv auf DRM/KMS, systemd-Dienst, Installationsskript).
- **1.1.1** Pi-Empfänger auch auf Ubuntu x86_64 (VM) testbar, Einstellung HDCAM_VO.
- **1.2.0** Update über GitHub Releases (Tag `cam-vX.Y.Z`) für Sender, Empfänger und Raspberry Pi, Release-Workflow `.github/workflows/cam-release.yml`.
- **1.2.1** Update prüft zusätzlich die SHA-256-Prüfsumme und den Dateinamen vom Server.
- **1.2.2** Pi-Empfänger zeigt in einer Desktop-Sitzung (RDP) ein Fenster.
- **1.3.0** Pi-Empfänger als festes Programm auf Linux mit Desktop (Startmenü, Autostart, Fenster über x11).
- **1.3.1** Flackern der Vorschau in Sender und Empfänger behoben.
- **1.3.2** Flackern an der Ursache behoben (kein Neu-Anordnen bei Statustexten), Grafikkarte "nicht geprüft" ohne Setup.

## 4. Probleme und Lösungen

| Problem | Ursache | Lösung |
|---|---|---|
| AkVirtualCamera-Setup bricht mit Code 2 ab | Fremd-Setup scheitert auf dem Sender-PC | Dateien direkt installieren (1.0.2) |
| Kamera wird nicht angezeigt | AkVirtualCamera wählte unter Windows 11 Media Foundation statt DirectShow und verband sich mit 0.0.0.0 | selbst gebaut und korrigiert (1.0.4) |
| NVENC startet nicht | Treiber 581.57 zu alt für ffmpeg 9 | ffmpeg 7.1.1 zusätzlich, automatische Auswahl (1.0.3) |
| Grünes Bild aus der OBS Virtual Camera | falsches Farbformat bei der Übergabe | automatischer Wechsel YUY2, NV12, I420 (1.0.5) |
| "Fehler beim Überschreiben AkVirtualCamera.dll" | DLL war in einem Programm geladen | alte Datei umbenennen, beim Neustart löschen (1.0.6) |
| Smart App Control blockiert das Setup | Programme sind nicht digital signiert | Smart App Control ausschalten oder Code-Signatur kaufen |
| Falscher Hinweis "Kamera konnte nicht angelegt werden" | zu lange Ausgabe des Kamera-Werkzeugs | mit 1.0.8 entfallen |
| Kamera "(none)", "Could not RenderStream" | Kamera wies sich nicht als Aufnahmegerät aus | IKsPropertySet ergänzt (1.0.7) |
| OBS stürzt beim Öffnen der Kameraliste ab, Browser blenden alle Kameras aus | AkVirtualCamera beim Auflisten der Geräte | Kamera komplett ersetzt (1.0.8) |
| ca. 1 Sekunde Verzögerung | noch offen, siehe Abschnitt 6 | Pufferung in OBS deaktivieren, Messwerte prüfen |

## 5. Was getestet wurde

**Nur simuliert** (Linux mit Wine bzw. Linux-Testprogrammen):

- Sender und Empfänger im Zusammenspiel, gemessene Verzögerung ca. 70 ms.
- Ausfälle und Neustarts, Encoder-Fallback, Grünbild-Erkennung.
- Neue Kamera: Registrierung, Auflisten, Bildübergabe mit richtigen Farben, 720p und 1080p, Ersatzbild, Setup entfernt alte Kamera.

**Auf echter Hardware bestätigt** (Rückmeldungen im Chat):

- NVENC mit ffmpeg 7.1.1 auf dem Sender-PC.
- AkVirtualCamera 1.0.7: Testbild kam in ffmpeg mit richtigen Farben an (später durch 1.0.8 ersetzt).
- Version 1.0.8 funktioniert, mit ca. 1 Sekunde Verzögerung.

**Raspberry Pi Empfänger (1.1.0), nur simuliert:** automatische Tests auf Windows gegen den echten Sender-Code (Suche, Relay, Weitergabe, Neuverbindung), mpv durch ein Testprogramm ersetzt. Nicht auf einem echten Pi geprüft: mpv-Ausgabe, Hardware-Dekodierung, install.sh, Start nach dem Einschalten, Verzögerung.

**Nicht an einem echten Windows-PC geprüft:**

- Neue Kamera in Zoom, Teams, Discord und allen Browsern.
- Zusammenspiel mit Bitdefender im Detail.
- Grünbild-Korrektur am Sender mit echter OBS Virtual Camera.
- Echte Verzögerung aufgeschlüsselt nach Sender, Netzwerk und Anzeige.

## 6. Offene Punkte

1. **Verzögerung von ca. 1 Sekunde**: Werte aus der Statuszeile nötig ("Verzögerung im Sender" und "Verzögerung ca." im Empfänger) und die Angabe, wo die Sekunde zu sehen ist. Sofort-Tipp: in OBS bei der Quelle "Videoaufnahmegerät" die Pufferung auf "Deaktivieren" stellen. Danach gezielte Version 1.0.9.
2. Virtuelle Kamera im Setup optional machen (beim Empfänger standardmäßig aus).
3. Ton des Kommentators: Empfehlung ist ein Mikrofon (Kabel oder Funk) direkt am Sender-PC.
4. Optional Code-Signatur, damit Smart App Control und SmartScreen nicht warnen.
5. Raspberry Pi Empfänger auf echter Hardware prüfen (Pi 4 und Pi 5): Bild, Dekodierung, Verzögerung im Vergleich zum Windows-Empfänger.

## 7. Inhalt dieses Pakets

| Ordner / Datei | Inhalt |
|---|---|
| `Projektdokumentation.md` | diese Datei |
| `Anleitung.md` | Kurzanleitung 1.0.8 |
| `Update_Log.md` | alle Versionen 1.0.0 bis 1.0.8 |
| `Quellcode/` | Quellcode aller Versionen als ZIP, Version 1.0.8 zusätzlich entpackt |
| `Hilfsskripte/` | Diagnose- und Test-Skripte aus der Fehlersuche (beziehen sich teilweise noch auf die alte AkVirtualCamera bis 1.0.7) |
| `Diagnose/` | Kamera-Protokoll, Kamera-Bericht und Screenshots aus der Fehlersuche |

Die Setup-Dateien (je ca. 54 MB) sind nicht enthalten. Sie lassen sich aus dem Quellcode 1.0.8 mit `build.sh` neu bauen (Go, mingw-w64, NSIS, ffmpeg-Builds von gyan.dev nötig).

## 8. Bauen

```
# Virtuelle Kamera (DLL und Übergabeprogramm, x64 und x86)
hdvcam/build.sh

# Programme und Setups
./build.sh
```

Voraussetzungen: Go mit `GOOS=windows`, mingw-w64 (posix), NSIS, rsrc, ffmpeg 9.0.2 und 7.1.1 unter `third_party/ffmpeg/latest` bzw. `third_party/ffmpeg/7.1.1`.
