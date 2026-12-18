#!/bin/bash
# companion: notify the daemon a game is starting.
# Installs to /userdata/system/configs/emulationstation/scripts/game-start/10-companion.sh
#
# Args probed empirically on this cabinet, Batocera 43.1 (see docs/audit.md —
# they do NOT match HANDOFF.md §6, which assumed $1=system):
#   $1 = full rom path, SHELL-ESCAPED: literal backslashes before spaces and
#        parens ("/userdata/roms/snes/Super\ Mario\ World\ \(USA\).zip").
#        Note game-selected passes the same path UNescaped — per-event quirk.
#   $2 = rom filename without extension (unescaped)
#   $3 = ES display name
#
# There is no system argument; it is derived from the path. The backslash
# strip below would corrupt a filename containing a genuine backslash — such
# a rom would be unlaunchable through ES's own escaping anyway.
#
# Never blocks or delays a launch: 2 s timeout, backgrounded, silent, and a
# dead daemon costs nothing (verified: curl exits fast on connection refused).
path="${1//\\/}"
system="$(basename "$(dirname "$path")")"
rom="$(basename "$path")"
curl -s -m 2 -G "http://127.0.0.1:8099/event/start" \
  --data-urlencode "system=$system" \
  --data-urlencode "rom=$rom" \
  --data-urlencode "name=$3" >/dev/null 2>&1 &
