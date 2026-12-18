#!/bin/bash
# companion installer — idempotent, run ON the cabinet.
#
# Prereq: the payload is already at /userdata/system/companion (src/, public/,
# data/, deploy/). From the dev box:
#
#   scp -r src public data deploy root@batocera.local:/userdata/system/companion/
#   ssh root@batocera.local bash /userdata/system/companion/deploy/install.sh
#
# Everything this script writes, and how to revert it (uninstall.sh does all):
#   /userdata/system/services/companion            — delete file
#   ES scripts/<event>/10-companion.sh  (4 files)  — delete files
#   batocera.conf: "companion" token in system.services (batocera-services
#     enable) — batocera-services disable; the pre-edit conf is backed up ONCE
#     to batocera.conf.bak-companion, per HANDOFF §1
#
# It never touches other services, other ES scripts, roms, or gamelists.

set -euo pipefail

ROOT=/userdata/system/companion
SCRIPTS=/userdata/system/configs/emulationstation/scripts
CONF=/userdata/system/batocera.conf

[ -f "$ROOT/src/server.py" ] || {
  echo "install: payload missing — push src/ public/ data/ deploy/ to $ROOT first" >&2
  exit 1
}

# §1: back up any pre-existing file before first edit. batocera.conf is the
# only one we cause an edit to (via batocera-services enable).
[ -f "$CONF.bak-companion" ] || cp "$CONF" "$CONF.bak-companion"

# ES hooks — ours only, namespaced 10-companion.sh, never another script.
for ev in game-start game-end game-selected system-selected; do
  mkdir -p "$SCRIPTS/$ev"
  cp "$ROOT/deploy/$ev.sh" "$SCRIPTS/$ev/10-companion.sh"
  chmod +x "$SCRIPTS/$ev/10-companion.sh"
done

# Service definitions + enable (adds tokens to system.services).
mkdir -p /userdata/system/services /userdata/system/logs "$ROOT/marquees"
cp "$ROOT/deploy/companion" /userdata/system/services/companion
chmod +x /userdata/system/services/companion
batocera-services enable companion >/dev/null

# Kiosk service: only when the Chromium flatpak is present (it is opt-in —
# ~300 MB — and the daemon is fully useful without a kiosk).
if flatpak info org.chromium.Chromium >/dev/null 2>&1; then
  cp "$ROOT/deploy/companion_kiosk" /userdata/system/services/companion_kiosk
  chmod +x /userdata/system/services/companion_kiosk
  chmod +x "$ROOT/deploy/kiosk-start.sh"
  batocera-services enable companion_kiosk >/dev/null
  KIOSK=yes
else
  KIOSK="no (org.chromium.Chromium not installed)"
fi

# Replace any running daemon — including a /tmp dev instance — then start.
pkill -f "python3.*src/server\.py" 2>/dev/null || true
sleep 1
batocera-services start companion
sleep 1

curl -s -m 3 http://127.0.0.1:8099/health >/dev/null || {
  echo "install: daemon did not come up — see /userdata/system/logs/companion-service.log" >&2
  exit 1
}

echo "companion installed: service enabled, hooks in place, daemon healthy, kiosk: $KIOSK"
