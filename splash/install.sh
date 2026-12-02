#!/bin/bash
# Installs the Sheikah startup screen on the Pi. Takes effect at the next restart.
#
#   sudo bash /opt/mapbox/splash/install.sh         the startup screen itself
#   sudo bash /opt/mapbox/splash/install.sh hide    also hide the Pi's own startup text
#   sudo bash /opt/mapbox/splash/install.sh show    show that text again
#   sudo bash /opt/mapbox/splash/install.sh undo    remove everything
#
# "hide" changes cmdline.txt and config.txt. Their originals are kept next to them as
# *.before-splash. That part of the SD card can be read in Windows: if the Pi ever
# doesn't start, put the card in a PC and rename the originals back.
set -e
UNIT=/etc/systemd/system/mapbox-splash.service
SYSCTL=/etc/sysctl.d/99-mapbox-splash.conf
BOOT=/boot/firmware
HERE="$(dirname "$0")"

if [ "$(id -u)" -ne 0 ]; then
  echo "Run this with sudo."; exit 1
fi

show_text() {
  rm -f "$SYSCTL"
  for file in cmdline.txt config.txt; do
    if [ -f "$BOOT/$file.before-splash" ]; then
      cp "$BOOT/$file.before-splash" "$BOOT/$file.new"
      mv "$BOOT/$file.new" "$BOOT/$file"
      sync
      rm "$BOOT/$file.before-splash"
    fi
  done
  sync
}

hide_text() {
  # The Pi's own 98-rpi.conf lets the kernel show its serious messages, such as the
  # low-power warning, on the screen. This is read after it; they stay in the log (dmesg).
  printf '# Sheikah Map Tool startup screen: no kernel messages on the screen\nkernel.printk = 1 4 1 3\n' > "$SYSCTL"
  if [ -f "$BOOT/cmdline.txt.before-splash" ]; then
    echo "The startup text is already hidden."; return
  fi
  line="$(tr -d '\r\n' < "$BOOT/cmdline.txt")"
  case "$line" in
    *root=PARTUUID=*) ;;
    *) echo "cmdline.txt looks different than expected; nothing changed."; exit 1 ;;
  esac
  new="${line/console=tty1/console=tty3} quiet loglevel=1 logo.nologo vt.global_cursor_default=0 systemd.show_status=false"
  cp "$BOOT/config.txt" "$BOOT/config.txt.before-splash"
  cp "$BOOT/cmdline.txt" "$BOOT/cmdline.txt.before-splash"
  printf '%s\n' "$new" > "$BOOT/cmdline.txt.new"
  { cat "$BOOT/config.txt"; printf '\n[all]\n# no coloured square at power-on (Sheikah Map Tool startup screen)\ndisable_splash=1\n'; } > "$BOOT/config.txt.new"
  sync
  mv "$BOOT/config.txt.new" "$BOOT/config.txt"
  mv "$BOOT/cmdline.txt.new" "$BOOT/cmdline.txt"
  sync
  echo "cmdline.txt is now:"
  cat "$BOOT/cmdline.txt"
}

case "$1" in
  "")
    if [ ! -f "$HERE/pictures/timeline.txt" ]; then
      echo "The pictures are missing; nothing changed."; exit 1
    fi
    if [ ! -s "$HERE/mapbox-splash.service" ] || [ ! -s "$HERE/play.sh" ]; then
      echo "Some files are empty; copy the folder again. Nothing changed."; exit 1
    fi
    cp "$HERE/mapbox-splash.service" "$UNIT"
    systemctl daemon-reload
    systemctl enable mapbox-splash.service
    ;;
  hide) hide_text ;;
  show) show_text ;;
  undo)
    show_text
    systemctl disable mapbox-splash.service || true
    rm -f "$UNIT"
    systemctl daemon-reload
    ;;
  *) echo "Unknown option: $1"; exit 1 ;;
esac
sync  # really on the SD card, in case the power goes off
echo "Done. Restart the Pi to use it."
