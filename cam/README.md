# Highlight-Desk Cam

Überträgt das Bild der OBS Virtual Camera vom Streaming-PC ins lokale Netz
(H.264 in MPEG-TS, TCP 9710, Suche per UDP 9711).

| Teil | Code | Ausgabe |
|---|---|---|
| Sender (Windows, Streaming-PC) | `src/cmd/sender` | `Highlight-Desk-Cam-Sender-Setup-VERSION.exe` |
| Empfänger (Windows, Kommentator) | `src/cmd/receiver` | `Highlight-Desk-Cam-Empfaenger-Setup-VERSION.exe` |
| Raspberry Pi Empfänger (Monitor Kameramann) | `src/cmd/raspi`, Skripte in `raspi/` | `hdcam-raspi-arm64`, `Highlight-Desk-Cam-Raspi-VERSION.zip` |

Version: steht in `src/core/proto.go` (`Version = "..."`), zurzeit **1.3.2**.
Dokumentation: `docs/Projektdokumentation.md`, `docs/Anleitung.md`, `docs/Update_Log.md`,
Pi: `raspi/Anleitung.md`.

## Bauen

- Lokal: `src/hdvcam/build.sh`, dann `src/build.sh` (Go, mingw-w64, NSIS, rsrc, ffmpeg unter
  `src/third_party/ffmpeg/latest` und `7.1.1`). Pi-Paket: `raspi/build.sh` (nur Go).
- Auf GitHub: Workflow `.github/workflows/cam-release.yml`, startet bei einem Tag `cam-vX.Y.Z`.

## Update veröffentlichen

Alle Geräte (Sender, Empfänger, Raspberry Pi) prüfen alle 6 Stunden die GitHub Releases
mit dem Tag-Präfix `cam-v` und bieten ein neueres Release zum Installieren an.

1. Version in `src/core/proto.go` erhöhen (Regeln in der `CLAUDE.md` im Wurzelordner).
2. Eintrag oben in `docs/Update_Log.md` **und** `src/dist/Update_Log.txt`. Der Abschnitt aus
   `docs/Update_Log.md` wird der Text des Releases ("Was ist neu").
3. Committen und nach `main` pushen.
4. Erst nach Freigabe durch Silas den Tag setzen und pushen, z. B.:
   `git tag cam-v1.3.2` und `git push origin cam-v1.3.2`.
   Der Tag muss genau zur Version in `proto.go` passen, sonst bricht der Workflow ab.
5. Der Workflow baut beide Setups und das Pi-Paket und veröffentlicht das Release.
   Ab dann sehen alle Geräte den Hinweis.

Ein Release, das nicht an alle gehen soll, im Workflow-Ergebnis auf GitHub als
"Pre-release" markieren oder löschen: Vorabversionen und Entwürfe werden ignoriert.

Die Anhänge müssen genau so heißen, die Programme suchen danach:
`Highlight-Desk-Cam-Sender-Setup-X.Y.Z.exe`, `Highlight-Desk-Cam-Empfaenger-Setup-X.Y.Z.exe`,
`hdcam-raspi-arm64` (und `hdcam-raspi-amd64` für Tests in einer VM).

## Offene Punkte

- Verzögerung von ca. 1 Sekunde (siehe Projektdokumentation, Abschnitt 6).
- Update: echte Admin-Abfrage mit dem echten Setup, der Workflow auf GitHub und der Pi sind
  noch nicht an echter Hardware geprüft.
