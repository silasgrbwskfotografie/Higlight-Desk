# Highlight-Desk Cam: Raspberry Pi als Monitor-Empfänger

Der Raspberry Pi hängt am Monitor des Kameramanns und zeigt dort das Bild, das gerade
gestreamt wird. Bedienung im Einsatz: nur Strom und Netzwerkkabel anstecken. Der Pi startet,
sucht den Sender (Highlight-Desk Cam Sender auf dem Streaming-PC) selbst und zeigt das Bild
im Vollbild. Solange keine Verbindung besteht, steht "Kein Signal" auf dem Monitor. Bricht
die Verbindung ab, verbindet er sich von allein neu.

## Was man braucht

- Raspberry Pi 4 oder Raspberry Pi 5 mit passendem Netzteil
  (Pi 4: 5 V / 3 A USB-C, Pi 5: 5 V / 5 A USB-C)
- microSD-Karte ab 8 GB
- Micro-HDMI-auf-HDMI-Kabel zum Monitor (am Pi den Anschluss **HDMI0** nehmen, direkt neben dem Strom)
- Netzwerkkabel in dasselbe Netz wie der Streaming-PC
- Für die Einrichtung einmal: Tastatur am Pi und Internet über das Netzwerkkabel

Der Pi 4 dekodiert das Video mit seinem Hardware-Decoder. Der Pi 5 hat keinen H.264-Decoder
und dekodiert auf der CPU, das schafft er bei 1080p30 ohne Probleme.

## Einrichtung (einmal, ca. 15 Minuten)

1. **SD-Karte beschreiben:** Am PC den Raspberry Pi Imager starten.
   - Gerät: Raspberry Pi 4 bzw. 5
   - Betriebssystem: *Raspberry Pi OS (other)* → **Raspberry Pi OS Lite (64-bit)**
   - Bei "Einstellungen bearbeiten": Hostname `hdcam-monitor`, Benutzername und Passwort festlegen,
     Zeitzone Europe/Berlin, Tastatur `de`. WLAN leer lassen. Auf Wunsch SSH aktivieren.
2. **Paket auf die Karte legen:** Nach dem Schreiben die SD-Karte einmal ab- und wieder anstecken.
   Windows zeigt das Laufwerk **bootfs**. Die ZIP `Highlight-Desk-Cam-Raspi-VERSION.zip` dorthin
   entpacken, sodass der Ordner `hdcam-raspi` direkt auf bootfs liegt.
3. **Pi starten:** Karte einstecken, Monitor, Tastatur und Netzwerkkabel anschließen, Strom an.
   Beim ersten Start einmal anmelden (Benutzer und Passwort aus Schritt 1).
4. **Installieren:** Diesen Befehl eintippen:

   ```
   sudo bash /boot/firmware/hdcam-raspi/install.sh
   ```

   Das Skript lädt mpv aus dem Internet, kopiert das Programm nach `/opt/hdcam-raspi`, richtet
   den Dienst `hdcam-raspi` ein und schaltet Textausgabe, Cursor und Bildschirmschoner ab.
5. **Neu starten:** `sudo reboot`. Danach zeigt der Monitor "Kein Signal" bzw. das Bild vom Sender.
   Die Tastatur wird nicht mehr gebraucht.

## Im Einsatz

- Auf dem Streaming-PC den Highlight-Desk Cam Sender starten.
- Pi einstecken. Nach ca. 30 Sekunden (Startzeit) erscheint das Bild.
- Wird der Sender beendet oder das Kabel gezogen, zeigt der Pi nach höchstens 5 Sekunden
  "Kein Signal" und verbindet sich automatisch neu, sobald der Sender wieder da ist.
- Der Pi kann einfach ausgesteckt werden. Er schreibt im Betrieb nichts Wichtiges auf die Karte.

## Einstellungen

In der Datei `/etc/hdcam-raspi.conf` (bearbeiten mit `sudo nano /etc/hdcam-raspi.conf`):

| Einstellung | Bedeutung |
|---|---|
| `HDCAM_SENDER=` | Feste IP des Streaming-PCs, z. B. `192.168.178.20`. Leer = automatisch suchen. Nur nötig, wenn der Pi in einem anderen Netzbereich hängt und den Rundruf nicht hört. |
| `HDCAM_HWDEC=v4l2m2m-copy` | Dekodierung. Ruckelt das Bild auf dem Pi 4, `drm-copy` oder `no` (nur CPU) probieren. |
| `HDCAM_UPDATE=1` | Nach Updates auf GitHub suchen. `0` schaltet das ab. |

Danach `sudo systemctl restart hdcam-raspi`.

## Update

Der Pi schaut kurz nach dem Start und danach alle 6 Stunden auf GitHub nach einer
neuen Version (Internet nötig, es werden keine Daten gesendet). Gibt es eine, steht
unten auf dem Bild "Kein Signal" zum Beispiel:

`Update 1.3.0 verfügbar. Installieren im Browser: http://192.168.178.50:9712`

1. Im Sender auf Stop klicken (während ein Bild läuft, wird nie aktualisiert).
2. Die Adresse auf dem Handy oder Notebook im selben Netz öffnen.
3. "Jetzt aktualisieren" klicken. Der Pi lädt die neue Version, prüft sie und startet
   den Empfänger neu (etwa 1 Minute). Einstellungen bleiben erhalten.

Klappt etwas nicht (kein Internet, Datei beschädigt), steht das auf der Seite und die
bisherige Version läuft weiter. Die vorige Programmdatei bleibt als
`/opt/hdcam-raspi/hdcam-raspi.alt` liegen.

Von Hand geht es weiterhin: neue ZIP wie in Schritt 2 auf bootfs entpacken (alten Ordner
ersetzen) und `sudo bash /boot/firmware/hdcam-raspi/install.sh` erneut ausführen.

## Vorab testen auf einer Ubuntu-VM (ohne Raspberry Pi)

Das Paket enthält das Programm auch für normale PCs (x86_64). So lässt sich alles in einer
virtuellen Maschine (Hyper-V oder VirtualBox) ausprobieren, bevor ein Pi gekauft wird.

1. **VM anlegen:** Ubuntu Server 24.04 LTS (ohne Desktop, kommt dem Raspberry Pi OS Lite am
   nächsten). 2 CPU-Kerne, 2 GB RAM, 15 GB Festplatte. Bei der Installation "OpenSSH server" ankreuzen.
   - Hyper-V: VM der Generation 2, unter "Sicherheit" die Vorlage *Microsoft UEFI-Zertifizierungsstelle* wählen.
   - VirtualBox: Grafikcontroller *VMSVGA*.
2. **Netzwerk:** Die VM muss im selben Netz wie der Streaming-PC hängen, sonst kommt der Rundruf
   des Senders nicht an. Hyper-V: *externer virtueller Switch* (nicht "Default Switch").
   VirtualBox: *Netzwerkbrücke* (nicht NAT). Geht das nicht, später `HDCAM_SENDER` fest eintragen.
3. **Paket kopieren und installieren** (in PowerShell auf dem PC, IP der VM zeigt `ip -4 a` in der VM):

   ```
   scp Highlight-Desk-Cam-Raspi-VERSION.zip benutzer@IP-DER-VM:
   ```

   Dann in der VM:

   ```
   sudo apt install -y unzip
   unzip Highlight-Desk-Cam-Raspi-*.zip
   sudo bash hdcam-raspi/install.sh
   ```

4. **Bildausgabe für die VM umstellen:** Eine VM hat keine Grafikbeschleunigung. In
   `/etc/hdcam-raspi.conf` die Zeile `HDCAM_VO=drm` setzen, dann `sudo systemctl restart hdcam-raspi`.
   Das Bild erscheint im Konsolenfenster der VM (nicht im SSH-Fenster).
5. **Prüfen:** Sender starten und beenden, Netzwerk der VM trennen. Erwartet: Bild, dann
   "Kein Signal", dann von selbst wieder Bild. Mitlesen per SSH: `journalctl -u hdcam-raspi -f`.

**Mit Desktop und RDP (Bild im Fenster):** Den Dienst abschalten und das Programm in einem
Terminal der RDP-Sitzung starten, dann öffnet sich ein Fenster:

```
sudo systemctl disable --now hdcam-raspi
HDCAM_HWDEC=no /opt/hdcam-raspi/hdcam-raspi
```

Beenden mit Strg+C. Zurück zum Dienst: `sudo systemctl enable --now hdcam-raspi`.

Wichtig:
- Die Verzögerung in der VM ist **nicht aussagekräftig**: dort dekodiert die CPU, und die Anzeige
  läuft über die virtuelle Grafik. Gemessen wird erst auf dem echten Pi.
- Bei Ubuntu **mit** Desktop gehört der Bildschirm dem Desktop. Zum Testen den Desktop beenden:
  `sudo systemctl isolate multi-user.target` (zurück mit `sudo systemctl isolate graphical.target`).
- Aufräumen: `sudo systemctl disable --now hdcam-raspi`.

## Fehlersuche

| Problem | Lösung |
|---|---|
| Monitor bleibt schwarz, kein "Kein Signal" | Kabel an **HDMI0**? Monitor vor dem Pi einschalten. Log ansehen (unten). |
| Dauerhaft "Kein Signal" | Läuft der Sender? Hängt der Pi im selben Netz? Windows-Firewall auf dem Streaming-PC muss TCP 9710 und UDP 9711 erlauben (macht das Sender-Setup). Notfalls `HDCAM_SENDER` fest eintragen. |
| Bild ruckelt oder springt | Netzwerkkabel statt WLAN, auf dem Pi 4 `HDCAM_HWDEC` ändern (siehe oben). |
| Was macht der Pi gerade? | Mit Tastatur `Strg+Alt+F2` drücken, anmelden, `journalctl -u hdcam-raspi -f` eingeben. Zurück zum Bild mit `Strg+Alt+F1`. |

Technik: Programm `hdcam-raspi` (Go, Quellcode in `cam/src/cmd/raspi`) nutzt die Sender-Suche
und das Protokoll aus `cam/src/core` und gibt den Videostrom an mpv weiter, das ohne Desktop
direkt auf dem Bildschirm (DRM/KMS) mit minimaler Pufferung anzeigt.
Bauen auf dem PC: `cam/raspi/build.sh` (braucht nur Go), Ergebnis in `cam/raspi/dist/`.
