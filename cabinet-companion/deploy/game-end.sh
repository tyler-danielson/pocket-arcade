#!/bin/bash
# companion: notify the daemon the game ended.
# Installs to /userdata/system/configs/emulationstation/scripts/game-end/10-companion.sh
#
# Batocera 43.1 passes NO arguments to game-end scripts (probed, argc=0).
# The daemon falls back to the last browse selection, which is where ES
# itself lands after a quit.
curl -s -m 2 "http://127.0.0.1:8099/event/stop" >/dev/null 2>&1 &
