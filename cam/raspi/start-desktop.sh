#!/bin/sh
# Startet den Empfänger in einer Desktop-Sitzung (Ubuntu mit Desktop, auch per RDP).
# Läuft nur einmal, auch wenn es zusätzlich über das Startmenü gestartet wird,
# und startet den Empfänger nach einem Update von selbst neu.
set -a
[ -f /etc/hdcam-raspi.conf ] && . /etc/hdcam-raspi.conf
set +a
exec flock -n "${XDG_RUNTIME_DIR:-/tmp}/hdcam-raspi.lock" sh -c 'while true; do /opt/hdcam-raspi/hdcam-raspi; sleep 2; done'
