#!/usr/bin/env bash
# One-time setup on the Raspberry Pi. Run from anywhere:  bash ~/loop/scripts/setup-pi.sh
# Installs system packages, the Python environment and a sample-data database,
# then checks Bluetooth and prints the address to open in a browser.
set -euo pipefail
cd "$(dirname "$0")/.."

echo "== 1/4 System packages"
sudo apt-get update
sudo apt-get install -y python3-venv bluez
sudo usermod -aG bluetooth "$USER"

echo "== 2/4 Python environment (slow on a small Pi; let it run)"
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt

echo "== 3/4 Sample data (a few minutes on a Zero)"
LOOP_DB=data/demo.sqlite .venv/bin/python -m loop.tools.seed_demo

echo "== 4/4 Bluetooth"
if bluetoothctl show | grep -qE 'Powered: yes'; then echo "Bluetooth: OK"; else echo "Bluetooth: NOT READY"; bluetoothctl show || true; fi

ip=$(hostname -I | awk '{print $1}')
cat <<MSG

Setup finished. To see the dashboard with sample data, run:
  cd $(pwd) && LOOP_DB=data/demo.sqlite .venv/bin/uvicorn loop.server:app --host 0.0.0.0 --port 8800
then open  http://$ip:8800  on a computer or phone on the same Wi-Fi. Ctrl+C stops it.
MSG
