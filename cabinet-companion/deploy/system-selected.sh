#!/bin/bash
# companion: forward ES system selection to the daemon on :8099.
# Installs to /userdata/system/configs/emulationstation/scripts/system-selected/10-companion.sh
#
# Args (probed on this cabinet, Batocera 43.1): $1 = system id, nothing else.
curl -s -m 2 -G "http://127.0.0.1:8099/event/system" \
  --data-urlencode "system=$1" >/dev/null 2>&1 &
