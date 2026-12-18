"""Presentation rules shared by Pocket Arcade and the touchscreen."""

# Batocera also indexes desktop shortcuts, maintenance scripts and setup tools.
# Match within each system by filename, so custom titles and real ports survive.
_UTILITIES = {
    "flatpak": {
        "the chromium authors.flatpak", "org.chromium.chromium.flatpak",
        "valve corporation.flatpak", "com.valvesoftware.steam.flatpak",
        "hmlendea.flatpak", "io.github.hmlendea.geforcenow-electron.flatpak",
    },
    "ports": {
        "geforcenow.sh", "sudachi qlauncher.sh", "switch appimages updater.sh",
        "switch emulator updater.sh", "switch updater.sh",
    },
    "pygame": {"pygun.pygame"},
    "steam": {"steam.steam"},
}


def is_library_game(game):
    system = game.get("system", "").casefold()
    filename = (game.get("relative") or game.get("path") or "").rsplit("/", 1)[-1].casefold()
    if system == "odcommander":
        return False
    if system == "switch" and filename.endswith((".xci_config", ".nsp_config")):
        return False
    return filename not in _UTILITIES.get(system, ())
