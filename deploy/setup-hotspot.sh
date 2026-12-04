#!/bin/bash
# Makes the Pi run its own Wi-Fi network:
#   hostapd  runs the Wi-Fi network itself
#   dnsmasq  gives phones an address, and points every website name at the Pi
#            so phones open the Sheikah Map Tool page by themselves
#   the Pi itself is always at 10.42.0.1 on that network.
# NetworkManager keeps the Ethernet port, so SSH over the cable keeps working.
# On the Sheikah Slate's Wi-Fi you can also SSH in:  ssh dnd@10.42.0.1
#
# Run on the Pi:  sudo bash /opt/mapbox/deploy/setup-hotspot.sh
# Safe to run again, for example to change the Wi-Fi name or password.
set -e
ADDR=10.42.0.1
HOSTAPD_CONF=/etc/hostapd/hostapd.conf

if [ "$(id -u)" -ne 0 ]; then
  echo "Run this with sudo."; exit 1
fi

# 1. Software (needs internet over Ethernet the first time).
if ! dpkg -s hostapd dnsmasq >/dev/null 2>&1; then
  echo "Installing hostapd and dnsmasq..."
  apt-get install -y hostapd dnsmasq
fi

# 2. Wi-Fi only works once a country is set (for the allowed channels).
if [ -z "$(raspi-config nonint get_wifi_country 2>/dev/null)" ]; then
  raspi-config nonint do_wifi_country NL
fi
rfkill unblock wifi || true

# 3. Name and password; Enter keeps the current ones.
OLD_SSID=$(sed -n 's/^ssid=//p' "$HOSTAPD_CONF" 2>/dev/null || true)
OLD_PSK=$(sed -n 's/^wpa_passphrase=//p' "$HOSTAPD_CONF" 2>/dev/null || true)
read -r -p "Wi-Fi name [${OLD_SSID:-D&D Sheikah Map Tool}]: " SSID
SSID=${SSID:-${OLD_SSID:-D&D Sheikah Map Tool}}
while true; do
  read -r -p "Wi-Fi password, 8-63 characters, shown${OLD_PSK:+ [Enter keeps the current one]}: " PSK
  PSK=${PSK:-$OLD_PSK}
  if [ ${#PSK} -ge 8 ] && [ ${#PSK} -le 63 ]; then break; fi
  echo "Must be 8 to 63 characters (you typed ${#PSK})."
done

# 4. NetworkManager lets go of the Wi-Fi chip (it keeps Ethernet).
mkdir -p /etc/NetworkManager/conf.d
cat > /etc/NetworkManager/conf.d/99-mapbox-wifi.conf <<'EOF'
# The Sheikah Slate's Wi-Fi is run by hostapd (deploy/setup-hotspot.sh), not NetworkManager.
[keyfile]
unmanaged-devices=interface-name:wlan0
EOF
nmcli connection delete mapbox-hotspot >/dev/null 2>&1 || true
rm -f /etc/NetworkManager/dnsmasq-shared.d/mapbox.conf
nmcli general reload conf || true
nmcli device set wlan0 managed no || true

# 5. The Pi's fixed address on its Wi-Fi, set at every boot before hostapd and dnsmasq start.
cat > /etc/systemd/system/mapbox-wifi-address.service <<EOF
[Unit]
Description=Sheikah Map Tool Wi-Fi address ($ADDR)
After=sys-subsystem-net-devices-wlan0.device
Wants=sys-subsystem-net-devices-wlan0.device
Before=hostapd.service dnsmasq.service

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStartPre=-/usr/sbin/rfkill unblock wifi
ExecStart=/usr/sbin/ip link set wlan0 up
ExecStart=/usr/sbin/ip addr replace $ADDR/24 dev wlan0
# Where phones' "is there internet?" checks are sent (see dnsmasq-mapbox.conf).
ExecStart=/usr/sbin/ip addr replace 192.0.2.1/32 dev wlan0

[Install]
WantedBy=multi-user.target
EOF

# 6. The Wi-Fi network: plain WPA2 with AES on 2.4 GHz, which every phone supports.
umask 077  # the password is in this file, so only root may read it
cat > "$HOSTAPD_CONF" <<EOF
interface=wlan0
driver=nl80211
ssid=$SSID
utf8_ssid=1
country_code=NL
hw_mode=g
channel=6
ieee80211n=1
wmm_enabled=1
auth_algs=1
wpa=2
wpa_key_mgmt=WPA-PSK
rsn_pairwise=CCMP
wpa_passphrase=$PSK
EOF
umask 022

# 7. Addresses for phones, and the "sign in to Wi-Fi" trick (see that file).
cp "$(dirname "$0")/dnsmasq-mapbox.conf" /etc/dnsmasq.d/mapbox.conf

# 8. Start everything now and at every boot.
systemctl daemon-reload
systemctl unmask hostapd >/dev/null 2>&1 || true
systemctl enable mapbox-wifi-address hostapd dnsmasq >/dev/null 2>&1
systemctl restart mapbox-wifi-address
systemctl restart hostapd
systemctl restart dnsmasq

echo
echo "Wi-Fi name : $SSID"
echo "Sheikah Map Tool    : http://$ADDR"
echo "hostapd    : $(systemctl is-active hostapd)"
echo "dnsmasq    : $(systemctl is-active dnsmasq)"
ip -brief addr show wlan0
echo
echo "To watch phones join:  sudo journalctl -u hostapd -u dnsmasq -f"
