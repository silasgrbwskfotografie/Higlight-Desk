# Highlight-Desk Cam 1.2.0: Kurzanleitung

**Was ist das?**

Der Sender schickt das OBS-Bild über das Netzwerk an das Notebook des Kommentators.
Dort zeigt der Empfänger das Bild an. Auf beiden Geräten erscheint außerdem
die Kamera "Highlight-Desk Cam", die man in Zoom, Teams, OBS oder im Browser auswählen kann.


## 1. Installation (einmalig)
- Sender-PC (highlight-desk): Highlight-Desk-Cam-Sender-Setup-1.0.8.exe ausführen
- Kommentator-Notebook: Highlight-Desk-Cam-Empfaenger-Setup-1.0.8.exe ausführen

Das Setup prüft kurz die Grafikkarte und schlägt die passende ffmpeg-Version vor
(neueste oder 7.1.1). Auf dem Sender-PC mit GTX 1060 ist das 7.1.1, weil NVENC mit
dem Treiber 581.57 nur damit funktioniert. Die Empfehlung einfach übernehmen.

Das Setup fragt nach Administratorrechten. Das ist nötig für die virtuelle Kamera
und die Firewall-Freigabe. Danach gibt es eine Verknüpfung auf dem Desktop.

Falls Windows SmartScreen warnt ("Der Computer wurde durch Windows geschützt"):
"Weitere Informationen" und dann "Trotzdem ausführen" klicken.
Die Programme sind nicht digital signiert.


## 2. Vor dem Spiel
- Beide Geräte müssen im selben Netzwerk sein (Sender per Kabel, Notebook im 5 GHz WLAN
  desselben Routers ist ideal).
- In OBS unten rechts auf "Virtuelle Kamera starten" klicken.


## 3. Sender starten
- "Highlight-Desk Cam Sender" öffnen.
- Quelle: "OBS Virtual Camera" (ist vorausgewählt).
- Auflösung und Bildrate wählen. Empfehlung: 1280 x 720 mit 30 fps.
- Encoder und ffmpeg-Version auf "Automatisch" lassen. Neben dem Encoder steht,
  was gerade aktiv ist, z. B. "NVIDIA NVENC mit ffmpeg 7.1.1".
- "Start" klicken. Unter Status steht "Läuft" und unten ist die Vorschau zu sehen.
- Unter "Empfänger" sieht man, wer verbunden ist.


## 4. Empfänger starten (Kommentator)
- "Highlight-Desk Cam Empfänger" öffnen.
- Der Sender wird automatisch gefunden und verbunden.
- Doppelklick ins Bild oder F11: Vollbild. Esc: zurück.
- Findet er den Sender nicht: oben bei "oder IP" die IP-Adresse eintragen, die im
  Sender unter "Eigene IP" steht, und auf "Verbinden" klicken.


## Updates
- Sender und Empfänger schauen kurz nach dem Start und alle 6 Stunden auf GitHub nach
  einer neuen Version. Gibt es eine, erscheint oben eine Leiste mit "Jetzt aktualisieren"
  und "Was ist neu".
- Aktualisiert wird nur nach dem Klick und nur, wenn gerade nichts läuft (Sender gestoppt,
  Empfänger getrennt). Windows fragt einmal nach Administratorrechten, danach startet
  das Programm von selbst neu. Einstellungen bleiben erhalten.
- Abschalten: im Sender "Automatisch nach Updates suchen", im Empfänger unten
  "Nach Updates suchen".


## 5. Kamera "Highlight-Desk Cam" in anderen Programmen
- In Zoom, Teams, OBS (Quelle "Videoaufnahmegerät") oder im Browser einfach die
  Kamera "Highlight-Desk Cam" auswählen.
- Solange kein Bild kommt, zeigt sie ein Ersatzbild "Kein Signal".
- Der Sender bzw. Empfänger muss dafür geöffnet sein und laufen.
- Wichtig: In OBS auf dem Sender-PC die Kamera "Highlight-Desk Cam" NICHT in die
  laufende Szene einbauen, sonst entsteht eine Bild-Schleife.
- Die Windows Kamera-App findet die Kamera nicht (sie kennt nur moderne Kameras).
- Programme, die schon vor der Installation offen waren (OBS, Browser, Discord),
  einmal neu starten, damit sie die Kamera sehen.


## 6. Wenn etwas nicht klappt
- "Quelle nicht gefunden": In OBS die virtuelle Kamera starten, dann "Aktualisieren".
- Schwarzes Bild oder OBS-Logo: Die virtuelle Kamera in OBS läuft nicht.
- Grünes Bild: Farbformat auf "Automatisch" lassen, der Sender wechselt dann von selbst.
  Sonst unter "Farbformat" YUY2 oder NV12 wählen.
- "Highlight-Desk Cam" fehlt in Zoom, Teams oder OBS: Im Startmenü
  "Kamera reparieren" ausführen. Der Bericht landet auf dem Desktop.
- "NVIDIA-Treiber zu alt für NVENC": ffmpeg-Version "7.1.1" oder Encoder
  "Software (x264)" wählen. Bei "Automatisch" passiert das von selbst.
- "Encoder startet nicht": Bei Encoder "Software (x264)" wählen.
- Der Sender startet nicht endlos neu. Scheitert der Start auch mit dem Ersatz,
  hält er an und zeigt den Grund an. Details stehen im Log.
- Bild ruckelt oder hängt: 720p und 30 fps wählen, WLAN prüfen (5 GHz, nah am Router).
- Kein Sender gefunden: IP von Hand eintragen. Prüfen, ob beide im selben Netz sind.
- Beide Programme haben unten einen Knopf "Log". Die Log-Datei liegt unter
  %LOCALAPPDATA%\Highlight-Desk Cam\ und hilft bei der Fehlersuche.


## Technik
- Übertragung: H.264 in MPEG-TS über TCP, Port 9710. Suche im Netz: UDP Port 9711.
- Datenrate: ca. 3 bis 4 Mbit/s bei 720p30, bis ca. 12 Mbit/s bei 1080p60.
- Erwartete Verzögerung im lokalen Netz: ca. 0,2 bis 0,4 Sekunden.
- Virtuelle Kamera: eigene DirectShow-Kamera auf Basis der OBS Virtual Camera
  (Open Source), Dateien unter C:\Program Files\Highlight-Desk Cam\Kamera.
- Deinstallieren: Windows Einstellungen, Apps. Die Kamera wird mit dem letzten
  der beiden Teile entfernt.
