#!/bin/bash
# companion uninstaller — full revert, run ON the cabinet.
#
# Acceptance #4: returns the cabinet to its pre-install state and it boots
# clean. Removes exactly what install.sh wrote — nothing else. Deliberately
# not `set -e`: a partially-broken install must still uninstall completely.

set -u

ROOT=/userdata/system/companion
SCRIPTS=/userdata/system/configs/emulationstation/scripts

batocera-services stop companion_kiosk 2>/dev/null
batocera-services disable companion_kiosk 2>/dev/null
flatpak kill org.chromium.Chromium 2>/dev/null
rm -f /userdata/system/services/companion_kiosk \
      /userdata/system/logs/companion-kiosk.log

batocera-services stop companion 2>/dev/null
batocera-services disable companion 2>/dev/null   # removes the conf token
pkill -f "python3.*companion/src/server\.py" 2>/dev/null

for ev in game-start game-end game-selected system-selected; do
  rm -f "$SCRIPTS/$ev/10-companion.sh"
done

rm -f /userdata/system/services/companion
rm -f /userdata/system/logs/companion.log \
      /userdata/system/logs/companion.log.1 \
      /userdata/system/logs/companion-service.log

# Art uploaded through the admin is the user's own work, not our artifact —
# it is kept, moved clear of the install dir we are about to remove.
KEEP=/userdata/system/companion-marquees.saved
if [ -d "$ROOT/marquees" ] && [ -n "$(ls -A "$ROOT/marquees" 2>/dev/null)" ]; then
  mkdir -p "$KEEP"
  cp -a "$ROOT/marquees/." "$KEEP/" 2>/dev/null
  SAVED_ART="$KEEP"
fi

# Our own install dir, by literal path — the one rm -rf this project performs.
rm -rf /userdata/system/companion

# The conf edit was reverted surgically by `disable` above; the backup has
# served its purpose. Removing it completes the pre-install state.
rm -f /userdata/system/batocera.conf.bak-companion

echo "companion removed — no services, no hooks, no files, conf reverted"
if [ -n "${SAVED_ART:-}" ]; then
  echo "kept your uploaded marquee art at: $SAVED_ART"
  echo "      (delete it yourself if you don't want it)"
fi
if flatpak info org.chromium.Chromium >/dev/null 2>&1; then
  echo "note: the Chromium flatpak stays (it is a system package, not ours);"
  echo "      remove it with: flatpak uninstall -y org.chromium.Chromium"
fi
