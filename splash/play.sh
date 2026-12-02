#!/bin/bash
# Plays the Sheikah startup screen: copies the pictures from make_pictures.py to the
# screen, following the Pi's own startup. Started early in the boot by
# mapbox-splash.service; needs nothing but bash and coreutils.
#
# Sheikah Map Tool and this script meet through two files in /run (see finish_splash in screen.py):
#   mapbox-splash        there while this script plays
#   mapbox-splash-ready  made by Sheikah Map Tool when its welcome screen is ready
#
# To see it without restarting:  sudo bash /opt/mapbox/splash/play.sh demo
# (Afterwards, tap Welcome screen on the page to get the normal screen back.)
PICTURES="$(dirname "$0")/pictures"
PLAYING=/run/mapbox-splash
READY=/run/mapbox-splash-ready
FB=/dev/fb0
ROW_BYTES=3840
DEMO=$1

# What must have started before heading 0, 1 and 2 turn blue. Heading 3 waits for Sheikah Map Tool.
WAIT_FOR=(local-fs.target sysinit.target hostapd.service)
LONGEST_WAIT=20  # seconds; after that the heading stays orange and the next one starts

rm -f "$READY"
touch "$PLAYING"
trap 'rm -f "$PLAYING"' EXIT

# put <picture> <row>: the picture's rows start at <row> of the screen
put() {
  dd if="$PICTURES/$1.raw" of="$FB" bs=64K seek=$(($2 * ROW_BYTES)) oflag=seek_bytes conv=notrunc status=none
}

# nap <seconds>: waits without starting a program (the Pi is busy enough)
exec {NAP}<> <(:)
nap() {
  if [ -n "$NAP" ]; then
    read -rt "$1" -u "$NAP"
  else
    sleep "$1"
  fi
}

# type_out <picture> <row> <number> <ms>: shows the pictures, a new one every <ms>.
# If the Pi is too busy to keep up it skips some, so the pace stays the same.
type_out() {
  local start=${EPOCHREALTIME//[^0-9]/} shown=-1 i
  while [ $shown -lt $(($3 - 1)) ]; do
    i=$(((${EPOCHREALTIME//[^0-9]/} - start) / ($4 * 1000)))
    if [ $i -ge "$3" ]; then i=$(($3 - 1)); fi
    if [ $i -gt $shown ]; then
      put "$1-$i" "$2"
      shown=$i
    else
      nap 0.008
    fi
  done
}

# Waits, unless Sheikah Map Tool is already done: then everything is shown at once.
pause() {
  if [ ! -e "$READY" ]; then nap "$1"; fi
}

# started <heading>: has the thing this heading stands for started?
started() {
  if [ "$DEMO" = demo ]; then return 0; fi
  if [ "$1" -ge ${#WAIT_FOR[@]} ]; then [ -e "$READY" ]; return; fi
  systemctl is-active --quiet "${WAIT_FOR[$1]}"
}

# finish <heading> <row>: turns the heading blue once its part has started
finish() {
  if [ "$1" -lt 0 ]; then return; fi
  if [ "$DEMO" = demo ]; then sleep 1; fi
  local end=$((SECONDS + LONGEST_WAIT))
  # the last heading waits as long as Sheikah Map Tool needs (the service has its own time limit)
  while ! started "$1"; do
    if [ "$1" -lt ${#WAIT_FOR[@]} ] && { [ $SECONDS -ge $end ] || [ -e "$READY" ]; }; then return; fi
    sleep 0.2
  done
  put "step$1-done" "$2"
}

# The Pi loads its real screen driver (vc4) late, at about 21 seconds; until then there
# is a temporary one in another format. Loading it here, with the part it needs to talk
# to the monitor, brings it forward. If that fails, the Pi still loads it itself.
echo "started"
modprobe -a i2c_bcm2835 vc4
for _ in {1..300}; do
  if [ "$(cat /sys/class/graphics/fb0/name 2>/dev/null)" = vc4drmfb ]; then break; fi
  sleep 0.1
done
if [ "$(cat /sys/class/graphics/fb0/name 2>/dev/null)" != vc4drmfb ] ||
   [ "$(cat /sys/class/graphics/fb0/bits_per_pixel)" != 16 ] ||
   [ "$(cat /sys/class/graphics/fb0/stride)" != $ROW_BYTES ]; then
  echo "another screen than the pictures were made for: showing nothing"
  exit 0
fi
echo "screen ready"
if [ "$DEMO" = demo ]; then
  # fbi (which shows the maps) keeps its own picture on top of ours
  pkill -x fbi
  sleep 1
fi
put base 0

heading=-1
heading_row=0
while read -r kind name row count; do
  case $kind in
    step)
      finish $heading $heading_row
      heading=$((heading + 1))
      heading_row=$row
      if [ ! -e "$READY" ]; then type_out "$name" "$row" "$count" 40; fi
      put "$name-busy" "$row"
      pause 0.25
      ;;
    log)
      if [ ! -e "$READY" ]; then
        type_out "$name" "$row" "$count" 40
      else
        put "$name-$((count - 1))" "$row"
      fi
      pause 0.1
      ;;
    end)
      finish $heading $heading_row
      type_out "$name" "$row" "$count" 35
      sleep 0.6
      ;;
  esac
done < "$PICTURES/timeline.txt"
