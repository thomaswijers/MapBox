#!/bin/bash
# Logs for one minute what phones do when they join the Sheikah Slate's Wi-Fi: every name
# they look up and every request that reaches Sheikah Map Tool. Logging is off again after.
# Run on the Pi:  sudo bash /opt/mapbox/deploy/hotspot-watch.sh
DEBUG_CONF=/etc/dnsmasq.d/mapbox-debug.conf

echo "log-queries" > "$DEBUG_CONF"
systemctl restart dnsmasq
trap 'rm -f "$DEBUG_CONF"; systemctl restart dnsmasq' EXIT

echo "=================================================================="
echo "  On the phone: turn Wi-Fi off and on again (mobile data stays ON)"
echo "  so it rejoins the Sheikah slate Wi-Fi. Watching for 60 seconds..."
echo "=================================================================="
timeout 60 journalctl -f -n 0 --no-pager -u dnsmasq -u mapbox -u hostapd \
  | grep --line-buffered -E 'query\[A\] (connectivity|www\.google|clients|captive)|DHCPACK|AP-STA|10\.42\.0\.[0-9]+ - -' \
  | grep --line-buffered -v 'from 127.0.0.1' \
  | cut -c 17-190
echo "== Done watching"
