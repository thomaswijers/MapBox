#!/bin/bash
# Lets Sheikah Map Tool and the Sheikah Slate's Wi-Fi (hostapd, dnsmasq) start without waiting for
# NetworkManager, which takes over 20 seconds at boot. NetworkManager itself is not
# changed, so the Ethernet cable and SSH over it keep working as before.
#
# Run on the Pi:  sudo bash /opt/mapbox/deploy/faster-boot.sh
# Put it back:    sudo bash /opt/mapbox/deploy/faster-boot.sh undo
# Both take effect at the next restart.
set -e
export SYSTEMD_PAGER=cat  # don't stop and wait for a key when showing results
ETC=/etc/systemd/system
BACKUP=/root/boot-backup
MARK="# Made by Sheikah Map Tool's faster-boot.sh"
MADE_BY_US="^# Made by .* faster-boot.sh"  # also under its old name

if [ "$(id -u)" -ne 0 ]; then
  echo "Run this with sudo."; exit 1
fi

if [ "$1" = "undo" ]; then
  for unit in hostapd dnsmasq; do
    if grep -qs "$MADE_BY_US" "$ETC/$unit.service"; then rm "$ETC/$unit.service"; fi
  done
  if [ -f "$BACKUP/mapbox.service" ]; then cp "$BACKUP/mapbox.service" "$ETC/mapbox.service"; fi
  systemctl enable getty@tty1.service
  systemctl daemon-reload
  echo "Put back. Restart the Pi to use it."
  exit 0
fi

# Check everything before changing anything.
for unit in hostapd dnsmasq; do
  if [ ! -f "/usr/lib/systemd/system/$unit.service" ]; then
    echo "$unit.service not found; nothing changed."; exit 1
  fi
  if [ -e "$ETC/$unit.service" ] && ! grep -qs "$MADE_BY_US" "$ETC/$unit.service"; then
    echo "$ETC/$unit.service is already there; nothing changed."; exit 1
  fi
done
if [ ! -f "$ETC/mapbox.service" ]; then
  echo "mapbox.service not found; nothing changed."; exit 1
fi

mkdir -p "$BACKUP"
if [ ! -f "$BACKUP/mapbox.service" ]; then cp -a "$ETC/mapbox.service" "$BACKUP/"; fi

# A drop-in can't remove an "After=", so each Wi-Fi service gets its own copy without
# the network targets. They still wait for mapbox-wifi-address.service.
for unit in hostapd dnsmasq; do
  {
    echo "$MARK"
    sed -E -e '/^(After|Wants|Requires)=/ s/(^|[= ])network(-online)?\.target/\1/g' \
           -e '/^(After|Wants|Requires)=[[:space:]]*$/d' "/usr/lib/systemd/system/$unit.service"
  } > "$ETC/$unit.service"
done
sed -i '/^After=network\.target/d' "$ETC/mapbox.service"

# The login prompt on the screen starts late in the boot and would wipe the welcome
# screen. (With a keyboard, Ctrl+Alt+F2 still gives a login.)
systemctl disable getty@tty1.service

systemctl daemon-reload
for unit in hostapd dnsmasq mapbox; do
  echo "== $unit"
  systemd-analyze verify "$ETC/$unit.service" || true
  systemctl show "$unit" -p After -p FragmentPath -p UnitFileState
done
echo "Done. Restart the Pi to use it."
