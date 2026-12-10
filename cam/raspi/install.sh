#!/bin/bash
# Richtet einen Raspberry Pi (Raspberry Pi OS Lite, 64 Bit) als Monitor-Empfänger
# für Highlight-Desk Cam ein. Aufruf im entpackten Ordner: sudo bash install.sh
# Kann für ein Update einfach erneut ausgeführt werden.
set -e
cd "$(dirname "$0")"

if [ "$(id -u)" != 0 ]; then
	echo "Bitte mit sudo starten: sudo bash install.sh"
	exit 1
fi
# aarch64 = Raspberry Pi, x86_64 = PC oder VM mit Ubuntu Server (zum Testen)
case "$(uname -m)" in
aarch64) BIN=hdcam-raspi-arm64 ;;
x86_64) BIN=hdcam-raspi-amd64 ;;
*)
	echo "Dieses Paket braucht Raspberry Pi OS Lite in der 64-Bit-Version (gefunden: $(uname -m))."
	exit 1
	;;
esac

echo "== mpv installieren (Internet nötig) =="
apt-get update
apt-get install -y --no-install-recommends mpv

echo "== Programm nach /opt/hdcam-raspi kopieren =="
systemctl stop hdcam-raspi 2>/dev/null || true
install -d /opt/hdcam-raspi
install -m 755 $BIN /opt/hdcam-raspi/hdcam-raspi
install -m 644 kein-signal.png /opt/hdcam-raspi/kein-signal.png
# Einstellungen bei einem Update behalten
[ -f /etc/hdcam-raspi.conf ] || install -m 644 hdcam-raspi.conf /etc/hdcam-raspi.conf
install -m 644 hdcam-raspi.service /etc/systemd/system/hdcam-raspi.service
install -m 755 start-desktop.sh /opt/hdcam-raspi/start-desktop.sh

# Mit Desktop (z. B. Ubuntu-Test-VM per RDP): Programm im Fenster, Start nach der Anmeldung
if [ "$(systemctl get-default 2>/dev/null)" = graphical.target ]; then
	echo "== Desktop gefunden: Start nach der Anmeldung und Eintrag im Startmenü =="
	systemctl disable --now hdcam-raspi.service 2>/dev/null || true
	for d in /usr/share/applications /etc/xdg/autostart; do
		cat >"$d/hdcam-raspi.desktop" <<'DESK'
[Desktop Entry]
Type=Application
Name=Highlight-Desk Cam Empfänger
Comment=Zeigt das Bild des Highlight-Desk Cam Senders
Exec=/opt/hdcam-raspi/start-desktop.sh
Icon=/opt/hdcam-raspi/kein-signal.png
Terminal=false
Categories=AudioVideo;Video;
DESK
	done
	echo
	echo "Fertig. Der Empfänger startet ab jetzt nach jeder Anmeldung von selbst."
	echo "Jetzt sofort starten: im Startmenü \"Highlight-Desk Cam Empfänger\" öffnen."
	exit 0
fi

echo "== Bildschirm: keine Textausgabe, kein Cursor, kein Abschalten =="
CMDLINE=/boot/firmware/cmdline.txt
[ -f "$CMDLINE" ] || CMDLINE=/boot/cmdline.txt
# nur auf dem Pi, Ubuntu auf dem PC hat keine cmdline.txt
if [ -f "$CMDLINE" ] && ! grep -q "vt.global_cursor_default=0" "$CMDLINE"; then
	cp "$CMDLINE" "$CMDLINE.vor-hdcam"
	sed -i -e 's/console=tty1/console=tty3/' \
		-e '1 s/$/ quiet loglevel=3 logo.nologo consoleblank=0 vt.global_cursor_default=0/' "$CMDLINE"
fi
systemctl disable getty@tty1.service 2>/dev/null || true

systemctl daemon-reload
systemctl enable hdcam-raspi.service
systemctl restart hdcam-raspi.service

echo
echo "Fertig. Der Empfänger startet ab jetzt bei jedem Einschalten von selbst."
echo "Zum Abschluss einmal neu starten: sudo reboot"
echo "Log ansehen: journalctl -u hdcam-raspi -f"
