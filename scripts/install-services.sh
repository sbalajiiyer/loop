#!/usr/bin/env bash
# Installs Loop's always-on services on the Pi for the current user and folder.
# Safe to run again after updates.   bash ~/loop/scripts/install-services.sh
set -euo pipefail
cd "$(dirname "$0")/.."
DIR=$(pwd)
U=$(id -un)
RFKILL=$(command -v rfkill || echo /usr/sbin/rfkill)
# Where the dashboard listens: LOOP_HOST in .env. 127.0.0.1 = this Pi only (reach it through Tailscale);
# 0.0.0.0 = any device on the home Wi-Fi at http://<pi-address>:8800 (no login, so only on a trusted network).
LOOP_HOST=$(grep -E '^LOOP_HOST=' .env 2>/dev/null | cut -d= -f2 || true)
LOOP_HOST=${LOOP_HOST:-127.0.0.1}
BTCTL=$(command -v bluetoothctl || echo /usr/bin/bluetoothctl)

echo "== Bluetooth on at every boot"
sudo tee /etc/systemd/system/loop-bluetooth-on.service >/dev/null <<UNIT
[Unit]
Description=Unblock and power on Bluetooth for Loop
After=bluetooth.service
Requires=bluetooth.service

[Service]
Type=oneshot
ExecStart=$RFKILL unblock bluetooth
ExecStart=/bin/sleep 2
ExecStart=$BTCTL power on
RemainAfterExit=yes

[Install]
WantedBy=multi-user.target
UNIT

echo "== Loop services for user $U in $DIR"
for s in loop-server loop-collector; do
  sed -e "s#^User=.*#User=$U#" -e "s#/home/pi/loop#$DIR#g" "deploy/$s.service" \
    | sudo tee "/etc/systemd/system/$s.service" >/dev/null
done
sudo sed -i "s#--host [0-9.]*#--host $LOOP_HOST#" /etc/systemd/system/loop-server.service
# During the trial the collector only listens: it never asks the strap for, or acknowledges, stored history.
sudo sed -i 's#whoop_mg run$#whoop_mg run --no-history#' /etc/systemd/system/loop-collector.service
sudo sed -i 's#^After=bluetooth.target$#After=bluetooth.target loop-bluetooth-on.service#' /etc/systemd/system/loop-collector.service

sudo systemctl daemon-reload
sudo systemctl enable --now loop-bluetooth-on loop-server loop-collector
sudo systemctl restart loop-server loop-collector

echo "== Nightly backup at 03:15"
chmod +x deploy/backup.sh
( crontab -l 2>/dev/null | grep -v 'deploy/backup.sh' || true; echo "15 3 * * * $DIR/deploy/backup.sh" ) | crontab -

sleep 3
echo "dashboard listens on $LOOP_HOST:8800"
for s in loop-bluetooth-on loop-server loop-collector; do
  printf '%-20s %s\n' "$s" "$(systemctl is-active "$s")"
done
