# Highlight-Desk Cam: Update Log

## Version 1.3.2 (10.12.2026)
- Sender und Empfänger: Flackern jetzt an der Ursache behoben. Die Statuszeilen (Datenrate, Empfänger, IP) ändern sich jede Sekunde, und jedes Mal wurde das ganze Fenster neu angeordnet. Jetzt wird nur noch der Text getauscht. Die Änderung aus 1.3.1 ist zurückgenommen, sie ließ stattdessen die Einstellungen flackern.
- Sender: Wurde das Programm nicht über das Setup installiert, steht bei Grafikkarte jetzt "nicht geprüft" statt "keine NVIDIA-Karte erkannt".
- Geprüft: Setups gebaut, Sender startet. Das Flackern ist NICHT mit laufender Kamera nachgeprüft.

## Version 1.3.1 (10.12.2026)
- Sender und Empfänger: Die Vorschau bzw. das Bild flackerte jede Sekunde, weil das Fenster beim Aktualisieren der Statuszeile über das Bild malte. Behoben.
- Geprüft: für Windows gebaut, Programm startet. Das Flackern selbst ist NICHT mit einer Kamera nachgeprüft.

## Version 1.3.0 (10.12.2026)
- Neu: Raspberry-Pi-Empfänger auf einem Linux mit Desktop (zum Beispiel Ubuntu-Test-VM per RDP). install.sh erkennt den Desktop und richtet den Empfänger als festes Programm ein: Eintrag im Startmenü, Start nach jeder Anmeldung, Neustart nach einem Update. Das Bild erscheint im Fenster über die einfache Ausgabe x11, die auch ohne Grafikbeschleunigung läuft. Auf dem Pi ohne Desktop bleibt alles wie bisher.
- Startet mpv nicht, verbindet sich der Empfänger erst nach 5 Sekunden neu statt jede Sekunde. Vorher flackerte dadurch die Anzeige im Sender.
- Geprüft: automatische Tests (mpv-Einstellungen mit und ohne Desktop), Syntax von install.sh und start-desktop.sh, Paket gebaut. NICHT in der VM getestet: Einrichtung im Desktop, Startmenü, Autostart, Bild über x11.

## Version 1.2.2 (10.12.2026)
- Raspberry-Pi-Empfänger: Läuft er in einer Desktop-Sitzung (zum Beispiel per RDP auf eine Ubuntu-Test-VM), zeigt er das Bild in einem normalen Fenster statt direkt auf dem Bildschirm. Auf dem Pi ohne Desktop ändert sich nichts.
- Raspberry-Pi-Empfänger: Beendet sich mpv unerwartet, steht seine Fehlermeldung jetzt im Log (vorher wurde sie verschluckt).
- Geprüft: automatischer Test der mpv-Einstellungen mit und ohne Desktop, für linux/amd64 gebaut. NICHT in einer echten RDP-Sitzung getestet.

## Version 1.2.1 (10.12.2026)
- Update: Die geladene Datei (Setup bzw. Pi-Programm) wird zusätzlich mit der SHA-256-Prüfsumme verglichen, die GitHub zu jedem Anhang angibt. Eine beschädigte Datei mit richtiger Größe wird so erkannt und nicht installiert. Meldet der Server beim Download einen anderen Dateinamen als erwartet, wird ebenfalls abgebrochen.
- Geprüft: automatische Tests auf Windows mit nachgebautem GitHub (richtige Datei, falsche Prüfsumme bei gleicher Größe, anderer Dateiname vom Server, dazu alle Tests aus 1.2.0 für core, Raspberry Pi und Windows-Oberfläche). Für linux/arm64 gebaut. NICHT gegen das echte GitHub und nicht auf einem Raspberry Pi getestet.

## Version 1.2.0 (10.12.2026)
- Neu: Update über GitHub. Sender und Empfänger prüfen kurz nach dem Start und danach alle 6 Stunden, ob es auf GitHub eine neuere Version gibt (Releases mit dem Tag cam-vX.Y.Z, keine Entwürfe oder Vorabversionen). Ohne Internet läuft alles still weiter.
- Gibt es eine neue Version, erscheint oben eine Leiste mit "Jetzt aktualisieren" und "Was ist neu". Installiert wird nur nach dem Klick und nur, wenn der Sender gestoppt bzw. der Empfänger getrennt ist. Das neue Setup wird geladen, Name, Größe und Inhalt werden geprüft, dann läuft es still (/S). Windows fragt einmal nach Administratorrechten, danach startet das Programm neu. Schlägt etwas fehl, gibt es eine Meldung und die bisherige Version läuft weiter.
- Neue Einstellung: "Automatisch nach Updates suchen" (Sender) bzw. "Nach Updates suchen" (Empfänger).
- Raspberry Pi: prüft ebenfalls alle 6 Stunden. Der Hinweis steht unten auf dem Bild "Kein Signal" mit der Adresse http://<IP des Pi>:9712. Dort startet "Jetzt aktualisieren" das Update (nie, solange ein Bild läuft): neue Programmdatei laden, prüfen (Größe, Programmformat, Startprobe mit Versionsabfrage), austauschen, Dienst startet neu. Die alte Datei bleibt als hdcam-raspi.alt liegen. Abschaltbar mit HDCAM_UPDATE=0 in /etc/hdcam-raspi.conf.
- Neu: GitHub Workflow, der bei einem Tag cam-vX.Y.Z beide Setups und das Raspberry-Pi-Paket baut (ffmpeg wird dabei von gyan.dev bzw. GitHub geladen) und an das Release hängt.
- Geprüft: automatische Tests auf Windows mit einem nachgebauten GitHub (Versionsvergleich, Entwürfe, Vorabversionen, fremde Präfixe, kein Netz, falscher Name, falsche Größe, kaputter Inhalt). Pi-Update an einer Programmkopie unter Windows durchgespielt (Hinweisseite, Klick, Austausch, kaputter Download lässt alte Version stehen). Sender-Kopie mit nachgebautem GitHub gestartet: Leiste erscheint, Klick mit beschädigtem Setup zeigt die Fehlermeldung. Setup-Start ohne Admin-Abfrage mit Ersatz-Setup getestet. NICHT getestet: echte Windows-Abfrage nach Administratorrechten mit dem echten Setup, der Workflow auf GitHub (NSIS-Build unter Linux), ein Raspberry Pi und eine Ubuntu-VM.

## Version 1.1.1 (04.12.2026)
- Raspberry Pi Empfänger lässt sich zum Testen auch auf einem PC oder in einer virtuellen Maschine mit Ubuntu Server (x86_64) installieren. Das Paket enthält dafür beide Programmversionen, install.sh wählt selbst die passende.
- Neue Einstellung HDCAM_VO in /etc/hdcam-raspi.conf: gpu (Standard, Raspberry Pi) oder drm (ohne Grafikbeschleunigung, z. B. in einer VM).
- Anleitung: neuer Abschnitt "Vorab testen auf einer Ubuntu-VM".
- Geprüft: automatische Tests auf Windows wie in 1.1.0, Build für linux/arm64 und linux/amd64, Syntaxprüfung von install.sh. NICHT in einer echten Ubuntu-VM und nicht auf einem Raspberry Pi getestet.

## Version 1.1.0 (04.12.2026)
- Neu: Raspberry Pi als Monitor-Empfänger (Pi 4 und Pi 5, Raspberry Pi OS Lite 64 Bit, Netzwerkkabel). Der Pi hängt am Monitor des Kameramanns, sucht den Sender selbst, zeigt das Bild im Vollbild und "Kein Signal", solange keine Verbindung besteht. Bricht die Verbindung ab, verbindet er sich von allein neu (spätestens nach 5 Sekunden ohne Daten).
- Anzeige mit mpv direkt auf dem Bildschirm (DRM/KMS, ohne Desktop) mit minimaler Pufferung. Pi 4 dekodiert mit dem Hardware-Decoder, Pi 5 auf der CPU.
- Einrichtung mit einem Installationsskript (install.sh) und systemd-Dienst, Anleitung im Paket. Paket: Highlight-Desk-Cam-Raspi-1.1.0.zip.
- Sender und Empfänger für Windows sind unverändert (nur neue Versionsnummer).
- Geprüft: automatische Tests auf Windows gegen den echten Sender-Code (Suche per Rundruf, Relay, Kopfzeile, Weitergabe des Stroms, Neuverbindung bei Hänger und Abbruch), mpv dabei durch ein Testprogramm ersetzt. Für linux/arm64 gebaut. NICHT auf einem echten Raspberry Pi getestet: mpv-Ausgabe, Hardware-Dekodierung, Installationsskript, Startverhalten und die tatsächliche Verzögerung sind ungeprüft.

## Version 1.0.8 (26.10.2026)
- Virtuelle Kamera komplett ersetzt. Die bisherige AkVirtualCamera hat auf manchen PCs OBS beim Öffnen der Kameraliste abstürzen lassen und in Chrome, Edge, Opera und Discord alle Kameras ausgeblendet ("wird von einer anderen Anwendung genutzt"). Neu ist eine eigene Kamera "Highlight-Desk Cam" auf Basis der OBS Virtual Camera, die in OBS, Browsern, Zoom und Teams bewährt ist. Sie läuft ohne Hintergrunddienst und ohne Netzwerkverbindung, das Bild kommt über einen gemeinsamen Speicherbereich.
- Setup: entfernt die alte AkVirtualCamera vollständig (abmelden, Dateien löschen, ggf. nach Neustart).
- Setup: Kein falscher Hinweis "Kamera konnte nicht angelegt werden" mehr.
- Kamera bietet 1280 x 720 und 1920 x 1080 mit 30 und 60 fps an (NV12, I420, YUY2). Andere Größen werden automatisch angepasst.
- Kamera zeigt das Ersatzbild "Kein Signal", wenn Sender bzw. Empfänger nicht läuft oder etwa 2 Sekunden kein Bild mehr kommt (statt eines eingefrorenen Bildes).
- Laufen Sender und Empfänger auf demselben PC, nutzt nur das zuerst gestartete Programm die Kamera. Das zweite meldet das im Log.
- "Kamera reparieren" an die neue Kamera angepasst.

## Version 1.0.7 (26.10.2026)
- Virtuelle Kamera: "Highlight-Desk Cam" ließ sich in Programmen nicht öffnen. Die Kamera wurde zwar registriert, wies sich aber nicht als Aufnahmegerät aus (fehlende Schnittstelle IKsPropertySet). Deshalb haben OBS, Zoom, Teams, Chrome und ffmpeg sie ignoriert oder als "(none)" angezeigt. Das ist jetzt eingebaut.
- Virtuelle Kamera: Verbindungsaufbau mit Programmen verbessert, die das Bildformat erst beim Verbinden bestätigen (z. B. ffmpeg). Vorher scheiterte das mit "Could not RenderStream to connect pins".

## Version 1.0.6 (26.10.2026)
- Setup: Kein Fehler "Fehler beim Überschreiben der Datei AkVirtualCamera.dll" mehr bei einem Update. Ist die Kamera gerade in OBS, Zoom, Teams oder im Browser geöffnet, wird die alte Datei beiseite gelegt und beim nächsten Neustart gelöscht. Die Programme sollten danach einmal neu gestartet werden.

## Version 1.0.5 (26.10.2026)
- Sender: Grünes Bild behoben. Liefert die Quelle (z. B. OBS Virtual Camera) ein Bild ohne Farbanteile, erkennt der Sender das nach etwa 3 Sekunden und startet automatisch mit dem nächsten Farbformat neu (YUY2, NV12, I420). Das funktionierende Format wird gemerkt.
- Sender: neue Einstellung "Farbformat" (Automatisch, YUY2, NV12, I420), daneben steht das aktive Format.
- Neu im Startmenü: "Kamera reparieren" (Sender und Empfänger). Prüft die virtuelle Kamera, legt sie bei Bedarf neu an, registriert sie und schreibt einen Bericht (hdcam-kamera-bericht.txt) auf den Desktop.

## Version 1.0.4 (26.10.2026)
- Virtuelle Kamera repariert: Die bisher mitgelieferte AkVirtualCamera 9.4.1 hat unter Windows 11 die Kamera nicht als DirectShow-Gerät registriert (sie hielt das System fälschlich für Media Foundation) und ihre interne Verbindung an die Adresse 0.0.0.0 gestellt, die Windows ablehnt. Mitgeliefert wird jetzt eine selbst gebaute AkVirtualCamera 9.4.1 mit beiden Korrekturen (nur DirectShow, Verbindung über 127.0.0.1).
- Setup: registriert die Kamera zusätzlich direkt über regsvr32 (64 und 32 Bit) und schreibt das Ergebnis in setup-kamera.log.

## Version 1.0.3 (26.10.2026)
ffmpeg und NVIDIA-Encoder
- Sender und Empfänger liefern jetzt zwei ffmpeg-Versionen mit (gyan.dev essentials_build): die neueste (9.0.2) in ffmpeg\latest\ und 7.1.1 in ffmpeg\7.1.1\. Grund: ffmpeg 9 braucht für NVENC einen NVIDIA-Treiber ab 610, für die GTX 1060 (Pascal) gibt es nur noch 581.x.
- Das Programm nutzt immer das mitgelieferte ffmpeg über einen festen Pfad, nie ein ffmpeg aus dem PATH.
- Setup: prüft vor der Installation die Grafikkarte (nvidia-smi: Name und Treiber) und testet NVENC zuerst mit der neuesten Version, dann mit 7.1.1.
- Setup (Empfänger): prüft zusätzlich die Hardware-Dekodierung (NVIDIA CUDA, sonst D3D11, sonst CPU).
- Setup: neue Auswahlseite "ffmpeg-Version" mit Empfehlung für diesen PC und Ergebnis der Prüfung. Die Empfehlung lässt sich überstimmen.
- Setup: Die Wahl wird gespeichert und bei einem Update übernommen. Neu geprüft wird nur, wenn sich Grafikkarte oder Treiber geändert haben.
- Sender: Einstellung "ffmpeg-Version" (Automatisch, 7.1.1, Neueste). Neben dem Encoder steht, welcher Encoder mit welcher ffmpeg-Version aktiv ist.
- Sender: Vor dem Start wird der Encoder kurz getestet. Scheitert NVENC, wird automatisch die andere ffmpeg-Version genommen, geht NVENC mit keiner Version, der CPU-Encoder (x264).
- Sender: Kein endloses Neustarten mehr. Scheitert der echte Start, gibt es genau einen Wechsel auf den CPU-Encoder, danach eine klare Meldung und Stopp. Nur ein bereits laufender Strom wird bei kurzen Aussetzern der Quelle bis zu 30 Sekunden lang neu gestartet.
- Empfänger: Einstellung "ffmpeg" (Automatisch, 7.1.1, Neueste), Anzeige der aktiven Dekodierung. Klappt die Hardware-Dekodierung nicht, wird automatisch auf die CPU gewechselt.

Fehlermeldungen
- Im Status steht nicht mehr die letzte ffmpeg-Zeile, sondern die erste aussagekräftige (mit "Error", "does not support", "not found" oder "Invalid").
- Bekannte Fälle werden übersetzt, z. B. "NVIDIA-Treiber zu alt für NVENC mit dieser ffmpeg-Version" oder "OBS Virtual Camera nicht gefunden. Ist die virtuelle Kamera in OBS gestartet?".
- Das vollständige Protokoll bleibt über "Log öffnen" erreichbar.

## Version 1.0.2 (25.10.2026)
- Setup: Die virtuelle Kamera wird jetzt direkt installiert, ohne das separate AkVirtualCamera-Setup. Dieses brach auf dem Sender-PC mit Code 2 ab.
- Setup: Die Einrichtung der Kamera wird in setup-kamera.log im Programmordner protokolliert.
- Setup: Ist die Kamera schon vorhanden (Update oder zweiter Teil auf demselben PC), wird sie nur aktualisiert statt neu angelegt.

## Version 1.0.1 (25.10.2026)
- Highlight Desk Logo als Programmsymbol für Sender, Empfänger und beide Setups.
- Ersatzbild "Kein Signal" der Kamera im Highlight Desk Design mit Logo.
- Anzeige ohne Bild (Vorschau im Sender, Bildfläche im Empfänger) zeigt das Logo auf dunklem Hintergrund.

## Version 1.0.0 (25.10.2026)
Erste Version.

Sender
- Greift eine Kamera-Quelle ab (Standard: "OBS Virtual Camera") und sendet sie per H.264 ins lokale Netzwerk.
- Auflösung 720p oder 1080p, Bildrate 25, 30, 50 oder 60 fps.
- Encoder automatisch (Intel QuickSync, NVIDIA NVENC, AMD AMF, sonst Software x264) oder fest wählbar.
- Stellt das Bild auf Wunsch auch auf dem Sender als Kamera "Highlight-Desk Cam" bereit.
- Kleine Vorschau, Anzeige der verbundenen Empfänger und der Datenrate.
- Quelle "Testbild" zum Ausprobieren ohne OBS.
- Startet ffmpeg bei Abbruch der Quelle automatisch neu.

Empfänger
- Findet den Sender automatisch im Netzwerk, alternativ feste IP-Adresse.
- Zeigt das Bild an (Doppelklick oder F11 für Vollbild, Esc zurück).
- Stellt das Bild als Kamera "Highlight-Desk Cam" für Zoom, Teams, OBS und Browser bereit.
- Verbindet sich bei Abbruch selbst neu und setzt zurück, wenn das Bild hinterherhängt.

Setup
- Installiert nach C:\Program Files\Highlight-Desk Cam\Sender bzw. \Empfaenger.
- Erkennt eine vorhandene Version und aktualisiert sie.
- Installiert AkVirtualCamera (Open Source) und legt die Kamera "Highlight-Desk Cam" an.
- Gibt das Programm in der Windows-Firewall frei.
