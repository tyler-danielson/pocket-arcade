#!/usr/bin/env python3
"""
Batocera cabinet companion — control map resolution (U6).

Given (system, rom basename), return the button map the panel renders.
Lookup order:

    data/controls.json[rom stem, lowercased]
      → _defaults[<system family>]
        → hardcoded fallback

§4/U6's contract is the last line of that chain: "every rom either has a map
or renders a labeled generic layout — never a blank panel." There is no code
path that returns nothing, including a deleted or syntactically broken
controls.json.

The data file is mtime-cached like gamelists; edits show up without a daemon
restart, which is how the map set is meant to be grown over time.
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path

DEFAULT_PATH = Path(os.environ.get(
    "COMPANION_CONTROLS",
    str(Path(__file__).resolve().parent.parent / "data" / "controls.json"),
))

CAP_COLORS = {"red", "yel", "blu", "grn", "wht"}
VALID_WAYS = {2, 4, 8}

# System → family. Arcade systems get the arcade default; recognized console
# systems the console pad default; everything else is "ports" (PC-ish builds
# where controls genuinely vary per game).
ARCADE_SYSTEMS = frozenset({
    "mame", "fbneo", "neogeo", "naomi", "naomi2", "atomiswave", "cave",
    "cps1", "cps2", "cps3", "daphne", "dice", "model2", "model3",
    "hikaru", "triforce", "chihiro", "segastv",
})
CONSOLE_SYSTEMS = frozenset({
    "nes", "famicom", "snes", "sfc", "n64", "gamecube", "wii", "switch",
    "gb", "gbc", "gba", "nds", "3ds", "virtualboy",
    "megadrive", "genesis", "mastersystem", "gamegear", "sega32x", "segacd",
    "saturn", "dreamcast", "sg1000",
    "psx", "ps2", "ps3", "psp", "psvita",
    "pcengine", "pcenginecd", "supergrafx",
    "atari2600", "atari5200", "atari7800", "lynx", "jaguar",
    "ngp", "ngpc", "wonderswan", "wonderswancolor",
    "colecovision", "intellivision", "odyssey2", "vectrex", "c64", "amiga500",
})

# Absolute last resort: controls.json unreadable AND no _defaults. Six plain
# numbered caps — a labeled generic layout, never a blank panel.
FALLBACK = {
    "ways": 8,
    "use": "move",
    "buttons": [
        {"c": "wht", "k": str(n), "l": f"Button {n}"} for n in range(1, 7)
    ],
}


def family(system: str) -> str:
    system = (system or "").lower()
    if system in ARCADE_SYSTEMS:
        return "arcade"
    if system in CONSOLE_SYSTEMS:
        return "console"
    return "ports"


class Controls:
    """controls.json access with mtime caching. lookup() never raises and
    never returns an unrenderable map."""

    def __init__(self, path: Path | str = DEFAULT_PATH):
        self.path = Path(path)
        self._lock = threading.Lock()
        self._sig: tuple | None = None
        self._data: dict = {}

    # -- data loading ------------------------------------------------------

    def data(self) -> dict:
        """Parsed controls.json, keys lowercased. {} on any failure — the
        lookup chain degrades to FALLBACK, it does not break."""
        try:
            st = self.path.stat()
            sig = (st.st_mtime_ns, st.st_size)
        except OSError:
            return {}

        with self._lock:
            if self._sig == sig:
                return self._data

        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            loaded = {str(k).lower(): v for k, v in raw.items()} \
                if isinstance(raw, dict) else {}
        except (OSError, ValueError):
            loaded = {}

        with self._lock:
            self._sig = sig
            self._data = loaded
        return loaded

    # -- lookup ------------------------------------------------------------

    def lookup(self, system: str, rom: str) -> dict:
        """The map the panel renders. Always a dict with ways/use/buttons."""
        key = Path(rom or "").stem.lower()
        fam = family(system)
        table = self.data()

        entry = table.get(key)
        if isinstance(entry, dict) and isinstance(entry.get("buttons"), list):
            return {**entry, "rom": key, "family": fam, "generic": False}

        default = (table.get("_defaults") or {}).get(fam)
        if isinstance(default, dict) and isinstance(default.get("buttons"), list):
            return {**default, "rom": key, "family": fam, "generic": True}

        return {**FALLBACK, "rom": key, "family": fam, "generic": True}
