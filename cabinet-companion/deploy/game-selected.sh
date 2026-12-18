#!/bin/bash
# companion: forward ES browse selection to the daemon on :8099.
# Installs to /userdata/system/configs/emulationstation/scripts/game-selected/10-companion.sh
#
# Args (probed empirically on this cabinet, Batocera 43.1 — see docs/audit.md):
#   $1 = system id (mame, nes, ...)
#   $2 = full rom path
#   $3 = ES display name
#   $4 = reason (input | randomvideo | requestedgame | slideshow), often absent
#
# Never blocks a UI interaction: 2 s timeout, backgrounded, silent. The
# screensaver reasons are filtered here so an all-night slideshow does not
# drive the marquee (the daemon filters them too, as defence in depth).
case "$4" in randomvideo|slideshow) exit 0 ;; esac
curl -s -m 2 -G "http://127.0.0.1:8099/event/select" \
  --data-urlencode "system=$1" \
  --data-urlencode "rom=$(basename "$2")" \
  --data-urlencode "name=$3" \
  --data-urlencode "reason=$4" >/dev/null 2>&1 &
