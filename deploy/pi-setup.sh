#!/bin/bash
# Installs what the app needs besides its own files. deploy.bat runs this on
# every deploy; each step only does something when it's still needed.
# (The Wi-Fi hotspot has its own one-time script: setup-hotspot.sh.)

if ! python3 -c "import qrcode" 2>/dev/null; then
  echo "Installing python3-qrcode (for the QR codes on the welcome screen)..."
  apt-get install -y python3-qrcode || echo "Could not install python3-qrcode (no internet?); the welcome screen will show text only."
fi
