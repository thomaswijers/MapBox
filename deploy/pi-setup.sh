#!/bin/bash
# Installs what the app needs besides its own files. deploy.bat runs this on
# every deploy; each step only does something when it's still needed.
# (The Wi-Fi hotspot has its own one-time script: setup-hotspot.sh.)

if ! python3 -c "import qrcode" 2>/dev/null; then
  echo "Installing python3-qrcode (for the QR codes on the welcome screen)..."
  apt-get install -y python3-qrcode || echo "Could not install python3-qrcode (no internet?). The app needs it: try again with internet."
fi

# Keep the hotspot's name settings (dnsmasq-mapbox.conf) up to date once the hotspot is set up.
# (Windows line endings are removed first: copied from the PC, the file may have them.)
if [ -d /etc/dnsmasq.d ]; then
  tr -d '\r' < "$(dirname "$0")/dnsmasq-mapbox.conf" > /tmp/mapbox-dnsmasq.conf
  if ! cmp -s /tmp/mapbox-dnsmasq.conf /etc/dnsmasq.d/mapbox.conf; then
    echo "Updating the hotspot's name settings..."
    cp /tmp/mapbox-dnsmasq.conf /etc/dnsmasq.d/mapbox.conf
    systemctl restart dnsmasq
  fi
  rm -f /tmp/mapbox-dnsmasq.conf
fi
