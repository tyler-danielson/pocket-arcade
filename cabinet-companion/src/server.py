#!/usr/bin/env python3
"""
Batocera cabinet companion — daemon.

U1: the HTTP + SSE state machine. Art resolution (U2) and command dispatch (U4)
plug into the two seams marked SEAM below.

Stdlib only, per HANDOFF.md §1. No third-party imports may ever appear here.

The rule this file exists under is acceptance #5: *killing the daemon mid-game
must not affect gameplay in any way*. The inverse matters just as much — nothing
this process does may reach into the game. So:

  - every handler is exception-guarded; nothing propagates to the server loop
  - a failure to log is never a failure to serve
  - a failure to persist state is never a failure to serve
  - the socket binds to 127.0.0.1 and speaks to nothing outbound but RetroArch

Configuration is environment-driven so the state machine can be driven from a
dev box, which is what U1's "done when" requires. Defaults are the cabinet.
"""

import json
import os
import queue
import re
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs, unquote, quote

import controls as controls_mod
import gamelist

# --------------------------------------------------------------------------
# config
# --------------------------------------------------------------------------

HOST = os.environ.get("COMPANION_HOST", "127.0.0.1")
PORT = int(os.environ.get("COMPANION_PORT", "8099"))
ROOT = Path(os.environ.get("COMPANION_ROOT", "/userdata/system/companion"))
ROMS = Path(os.environ.get("COMPANION_ROMS", "/userdata/roms"))
LOG = Path(os.environ.get("COMPANION_LOG", "/userdata/system/logs/companion.log"))

STATE_FILE = ROOT / "state.json"
OVERRIDES_FILE = ROOT / "overrides.json"
PUBLIC_DIR = Path(__file__).resolve().parent.parent / "public"

# Marquee-admin config uploads. The schema is small (paths, labels, hotkey
# rows); anything near this cap is a bug or an attack, not a config.
OVERRIDES_MAX_BYTES = 512 * 1024

# Static page serving (M2): the marquee, the admin, and what they import.
# Prefix-mapped, containment-checked, extension-allowlisted — the daemon
# serves its own public/ tree and nothing else.
STATIC_PREFIXES = ("/marquee", "/admin", "/shared", "/fonts")
STATIC_MIME = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".woff2": "font/woff2",
    ".txt": "text/plain; charset=utf-8",
}

# Admin-managed override art lives here — uploaded from the admin's crop
# tool, or dropped in over the SMB share.
MARQUEE_ART_DIR_NAME = "marquees"

# Uploads are already cropped and re-encoded client-side (canvas), so a
# marquee-sized PNG lands well under this; anything larger is a mistake.
MARQUEE_ART_MAX_BYTES = 8 * 1024 * 1024

# Video snaps are not cropped or re-encoded — the browser has no way to do
# that without a codec library, so the file is stored as picked. A snap is a
# ten-second loop; this cap is generous for that and still refuses someone
# dragging a feature film onto the cabinet's flash.
MARQUEE_VIDEO_MAX_BYTES = 96 * 1024 * 1024

_ART_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")

# Magic numbers — a cheap check that an upload is the image its extension
# claims. We only ever serve these back with an image content type, but
# writing attacker-named bytes to a directory we later serve earns two lines.
_IMAGE_MAGIC = (
    (b"\x89PNG\r\n\x1a\n", ".png"),
    (b"\xff\xd8\xff", ".jpg"),
    (b"GIF87a", ".gif"),
    (b"GIF89a", ".gif"),
)


def companion_media_extensions() -> set:
    """Everything the companion's own media folder may hold."""
    return gamelist.ART_EXTENSIONS | gamelist.VIDEO_EXTENSIONS


def safe_art_name(name: str) -> str | None:
    """Upload filename: bare, no separators, allowlisted extension."""
    if not name or not _ART_NAME.match(name):
        return None
    if Path(name).suffix.lower() not in companion_media_extensions():
        return None
    return name


def sniff_image(data: bytes) -> str | None:
    """Detected image extension, or None if these bytes are not an image."""
    for magic, ext in _IMAGE_MAGIC:
        if data.startswith(magic):
            return ext
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return None


def sniff_video(data: bytes) -> str | None:
    """Detected video extension, or None. Deliberately shallow: this is a
    "are these plausibly the bytes you claimed" check before we write a file
    we will later serve, not a container parse."""
    # ISO base media (mp4/m4v/mov): a size-prefixed 'ftyp' box comes first.
    if data[4:8] == b"ftyp":
        return ".mp4"
    # EBML — Matroska and WebM share it; the DocType decides, and it sits in
    # the first few dozen bytes of the header either way.
    if data[:4] == b"\x1a\x45\xdf\xa3":
        return ".webm" if b"webm" in data[:64].lower() else ".mkv"
    if data[:4] == b"RIFF" and data[8:12] == b"AVI ":
        return ".avi"
    if data[:4] == b"OggS":
        return ".ogv"
    return None


def sniff_media(data: bytes) -> str | None:
    """Detected media extension for an upload, image or video."""
    return sniff_image(data) or sniff_video(data)

# System-row logos for the marquee (user request: scrolling the ES system
# carousel shows that system's identity). Sourced from the ES theme on the
# read-only rootfs — reading is fine, and the carbon theme ships an SVG per
# system. Override/extend via COMPANION_SYSLOGOS (os.pathsep-separated dirs,
# searched in order).
_CARBON_ART = "/usr/share/emulationstation/themes/es-theme-carbon/art"
SYSLOGO_DIRS = [Path(p) for p in os.environ.get(
    "COMPANION_SYSLOGOS",
    os.pathsep.join((_CARBON_ART + "/logos", _CARBON_ART + "/consoles")),
).split(os.pathsep) if p]

# ES's virtual rows (auto-collections) map to the theme's auto-* logo names.
VIRTUAL_SYSTEM_LOGOS = {
    "all": "auto-allgames",
    "favorites": "auto-favorites",
    "lastplayed": "auto-lastplayed",
}
SYSLOGO_EXTENSIONS = (".svg", ".png")

# --------------------------------------------------------------------------
# keystroke dispatch (K1)
# --------------------------------------------------------------------------
#
# The marquee's hotkey keypad POSTs {id, key, label, cmd?} here. Two
# transports: RetroArch's UDP command port when the row names a `cmd` (see
# "RetroArch network commands" below), an xdotool keystroke otherwise.
#
# CORRECTION (2026-08-07, proved live). This block used to say the xdotool
# path SUPERSEDED the original handoff's RetroArch-UDP plan, on the grounds
# that the design's hotkeys are real keyboard keys and xdotool ships with
# Batocera. That reasoning was wrong, and the conclusion with it:
#
#     input_driver        = udev
#     input_joypad_driver = udev
#
# Batocera's RetroArch reads /dev/input/event* through udev and does not take
# input from the X server at all. `xdotool key` is an XTEST injection into X,
# so it can NEVER reach the emulator, however well aimed. Proved on the
# cabinet with a game running and the daemon correctly aiming
# (aim=aimed target=emulator window=31457282): Escape and shift+Escape were
# both delivered to the window and both ignored. The keyboard-key premise was
# never the issue — the transport was.
#
# The xdotool path stays for everything that is not a running RetroArch (ES in
# browse/attract, rows with no `cmd`), where it is still the only thing we
# have. It is a fallback now, not the plan.
#
# K3 — AIM BEFORE YOU FIRE. `xdotool key` is an XTEST injection: it lands in
# whatever window holds X input focus. The marquee is a TOUCHSCREEN and openbox
# runs stock click-to-focus (/etc/openbox/rc.xml sets no focus policy), so the
# very tap that asks for a hotkey moves focus to the kiosk browser first.
# Proved live on the cabinet with a game running:
#
#     before:               RetroArch Genesis Plus GX v1.7.4-7c5819b
#     after touching kiosk: marquee - Chromium
#
# The key then went to Chromium and the game never saw it. So: resolve the
# window that *should* receive the key for the current mode, activate it, then
# inject. `windowactivate --sync` blocks until the WM confirms, which is what
# makes the following `key` land in the right place.
#
# Every step is best effort. No window found, or the WM refuses or wedges, and
# the key still goes out blind — which is exactly the pre-K3 behaviour. A
# hotkey that sometimes misses is the status quo; a hotkey that raises or
# blocks would violate acceptance #5.

XDOTOOL = os.environ.get("COMPANION_XDOTOOL", "xdotool")

# Per-call ceiling (unchanged from K1) and the total wall clock the aiming
# phase may spend before we give up and fire blind. The budget is what keeps a
# long candidate list — or a wedged WM answering slowly rather than not at all
# — from turning one hotkey tap into a multi-second request.
XDOTOOL_TIMEOUT = 3
KEY_AIM_BUDGET = 2.0


def _class_list(env_var: str, default: tuple[str, ...]) -> tuple[str, ...]:
    """Comma-separated override for a candidate window-class list."""
    raw = os.environ.get(env_var, "")
    parts = tuple(p.strip() for p in raw.split(",") if p.strip())
    return parts or default


# Ordered candidates, first match wins. Batocera runs plenty besides RetroArch
# (standalone cores, flatpaks), so this is a list rather than a hardcoded
# `retroarch` — and it is an env override, like COMPANION_XDOTOOL, because the
# next emulator this cabinet gains should not need a code change.
# `xdotool search --class` takes a regex and matches case-insensitively (that
# is why the kiosk raise finds "Chromium" by searching "chromium").
EMULATOR_CLASSES = _class_list("COMPANION_EMULATOR_CLASSES", (
    "retroarch", "ppsspp", "dolphin", "duckstation", "pcsx2",
    "flycast", "mupen64plus", "mame", "scummvm",
))
ES_CLASSES = _class_list("COMPANION_ES_CLASSES", ("emulationstation",))

# --------------------------------------------------------------------------
# EmulationStation's own API (favorites)
# --------------------------------------------------------------------------
#
# ES runs a web API on :1234. Favorites are set through it — never by editing
# gamelist.xml, which §1 forbids and which ES would clobber anyway when it
# rewrites the file from memory on exit. Verified empirically on the cabinet:
#   GET  /systems/<sys>/games            → records with a stable "id"
#   POST /systems/<sys>/games/<id>       → {"favorite":"true"}, JSON body
# (PUT and form-encoded POST both 404; the JSON POST is the one that works.)
#
# ES owns persistence from there: the change lives in its memory and lands in
# gamelist.xml when ES exits — the same lifecycle as starring a game in the
# ES UI, so this inherits exactly ES's own durability, no better and no worse.

ES_API = os.environ.get("COMPANION_ES_API", "http://127.0.0.1:1234")
ES_TIMEOUT = 4

# Fields ES will accept on POST /systems/<sys>/games/<id>, probed one at a
# time on the cabinet (2026-08-06). Each of these echoes back on the next GET;
# image/video/marquee/thumbnail and any key ES does not know 404 the *whole*
# request, so this is an allowlist rather than a passthrough — a single unknown
# key would otherwise silently drop every field sent with it.
#
# Correcting an earlier claim in this file's history: ES does NOT expose a
# fixed fourteen-field schema. It omits fields that are empty, so a bare game
# looks minimal and a fully scraped one carries desc/genre/developer/publisher/
# players and the media URLs too.
ES_WRITABLE = frozenset({
    "name", "desc", "genre", "developer", "publisher", "players",
    "rating", "region", "lang", "releasedate", "hidden", "kidgame", "favorite",
})

# ES's per-system game list is one request that answers both "what is this
# rom's id" and "what does ES currently hold for it". Cached briefly: the
# admin's editor asks on every selection, and at scroll rate that is otherwise
# a full system dump per keypress.
ES_LIST_TTL = 2.0
_es_list_cache: dict[str, tuple[float, list]] = {}
_es_list_lock = threading.Lock()


def es_games(system: str) -> list:
    """ES's live records for one system. [] if ES is down. Never raises."""
    now = time.time()
    with _es_list_lock:
        hit = _es_list_cache.get(system)
        if hit and now - hit[0] < ES_LIST_TTL:
            return hit[1]

    url = f"{ES_API}/systems/{quote(system)}/games"
    try:
        with urllib.request.urlopen(url, timeout=ES_TIMEOUT) as resp:
            games = json.loads(resp.read().decode("utf-8", "replace"))
    except (OSError, ValueError, urllib.error.URLError):
        return []
    if not isinstance(games, list):
        return []
    with _es_list_lock:
        _es_list_cache[system] = (now, games)
    return games


def es_forget(system: str) -> None:
    """Drop the cached list after a write, so the next read sees the change."""
    with _es_list_lock:
        _es_list_cache.pop(system, None)


def es_game(system: str, rom: str) -> dict | None:
    """ES's live record for one rom basename, or None. Never raises."""
    want = (rom or "").lower()
    for game in es_games(system):
        if not isinstance(game, dict):
            continue
        if Path(str(game.get("path") or "")).name.lower() == want:
            return game
    return None


def es_game_id(system: str, rom: str) -> str | None:
    """ES's stable id for a rom basename, or None. Never raises."""
    game = es_game(system, rom)
    if not game:
        return None
    gid = game.get("id")
    return str(gid) if gid else None


def es_post(system: str, gid: str, body: dict) -> bool:
    """One POST to ES's game route. False if ES refuses or is down."""
    request = urllib.request.Request(
        f"{ES_API}/systems/{quote(system)}/games/{quote(gid)}",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=ES_TIMEOUT) as resp:
            return 200 <= resp.status < 300
    except (OSError, ValueError, urllib.error.URLError):
        return False


def es_set_fields(system: str, rom: str, fields: dict) -> dict:
    """
    Write metadata into EmulationStation's own database.

        → {"ok": bool, "written": [...], "refused": [...], "error": str|None}

    One POST per field, deliberately: ES 404s the whole request on a single key
    it does not know, so batching would let one bad field discard the rest with
    no way to tell which. A dozen localhost round trips is a cheap price for
    knowing exactly what landed.

    ES owns persistence from here. The value lives in its memory and reaches
    gamelist.xml when ES exits — the same lifecycle as an edit made in ES's own
    metadata screen, so this inherits ES's durability exactly, no better and no
    worse. §1 holds: we still never write that file ourselves.
    """
    gid = es_game_id(system, rom)
    if not gid:
        return {"ok": False, "written": [], "refused": [],
                "error": "EmulationStation does not know this game"}

    written, refused = [], []
    for key, value in fields.items():
        if key not in ES_WRITABLE:
            refused.append(key)
            continue
        if es_post(system, gid, {key: "" if value is None else str(value)}):
            written.append(key)
        else:
            refused.append(key)
    es_forget(system)
    log("es.meta", system=system, rom=rom,
        written=",".join(sorted(written)) or None,
        refused=",".join(sorted(refused)) or None)
    return {"ok": bool(written) and not refused, "written": written,
            "refused": refused,
            "error": ("EmulationStation refused: " + ", ".join(sorted(refused)))
                     if refused else None}


def es_set_favorite(system: str, rom: str, favorite: bool) -> bool:
    """Toggle a favorite through ES. False if ES is down or unknown to it."""
    gid = es_game_id(system, rom)
    if not gid:
        return False
    ok = es_post(system, gid, {"favorite": "true" if favorite else "false"})
    if ok:
        es_forget(system)
    return ok

# Friendly admin-table names → X keysyms. Anything not aliased passes through
# verbatim (F1..F24, letters, digits), so the admin can use raw keysyms too.
KEY_ALIASES = {
    "esc": "Escape", "escape": "Escape",
    "space": "space", "spacebar": "space",
    "backspace": "BackSpace", "enter": "Return", "return": "Return",
    "tab": "Tab", "del": "Delete", "delete": "Delete", "ins": "Insert",
    "up": "Up", "down": "Down", "left": "Left", "right": "Right",
    "pgup": "Prior", "pgdn": "Next", "home": "Home", "end": "End",
    "ctrl": "ctrl", "alt": "alt", "shift": "shift", "super": "super",
}
_KEY_TOKEN = re.compile(r"^[A-Za-z0-9_]{1,16}$")


def keysym_for(name: str) -> str | None:
    """'shift+F1' → 'shift+F1', 'Esc' → 'Escape'. None = refused."""
    parts = [p.strip() for p in (name or "").split("+")]
    if not parts or len(parts) > 4 or any(not p for p in parts):
        return None
    out = []
    for part in parts:
        if not _KEY_TOKEN.match(part):
            return None
        out.append(KEY_ALIASES.get(part.lower(), part))
    return "+".join(out)


# Whenever ES re-creates its window (game quit, display hotplug) it lands on
# top of the kiosk. The kiosk survives underneath and only needs raising — the
# daemon does it a moment after game-end, the common redraw. Disable with
# COMPANION_KIOSK_RAISE=0.
#
# Why it happens is unproven: openbox IS running (an earlier comment here said
# there was no window manager, which was wrong), it just does not advertise the
# usual EWMH root properties. The remedy is verified live; the cause is not.
KIOSK_RAISE_DELAY = 1.5
KIOSK_RAISE_ENABLED = os.environ.get("COMPANION_KIOSK_RAISE", "1") != "0"

# ES activity also triggers a resurface, throttled: the boot race (ES maps
# after the kiosk and buries it — found on a real reboot: process healthy,
# SSE connected, pixels hidden), ES restarts, and hotplugs all end with the
# user scrolling, and ES fires events the moment it is alive. The throttle
# only advances when a raise actually finds a window, so an early no-op
# (kiosk not up yet) does not eat the next chance.
KIOSK_RAISE_MIN_INTERVAL = 60.0
_last_kiosk_raise = 0.0


def _xdotool(args: list[str], timeout: float = XDOTOOL_TIMEOUT):
    """One xdotool call. CompletedProcess, or None if it failed/timed out.

    The single place a subprocess is spawned for X, so the timeout and the
    never-raises contract are stated once. A non-positive timeout means the
    caller's budget is already spent — don't even spawn."""
    if timeout <= 0:
        return None
    try:
        return subprocess.run(
            [XDOTOOL, *args],
            env={**os.environ, "DISPLAY": os.environ.get("DISPLAY", ":0")},
            capture_output=True, timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError):
        return None


def _windows_of_class(klass: str, timeout: float = XDOTOOL_TIMEOUT) -> list[str]:
    """Window ids whose class matches. [] on any failure. Never raises."""
    done = _xdotool(["search", "--class", klass], timeout)
    if done is None or done.returncode != 0:
        return []
    return done.stdout.decode("ascii", "ignore").split()


def raise_kiosk_now() -> None:
    """Move the kiosk window back over the marquee display. Never raises."""
    global _last_kiosk_raise
    wids = _windows_of_class("chromium")
    if not wids:
        return
    if _xdotool(["windowraise", wids[-1]]) is None:
        return
    _last_kiosk_raise = time.time()
    log("kiosk.raised", window=wids[-1])


def schedule_kiosk_raise() -> None:
    if not KIOSK_RAISE_ENABLED or shutil.which(XDOTOOL) is None:
        return
    timer = threading.Timer(KIOSK_RAISE_DELAY, raise_kiosk_now)
    timer.daemon = True
    timer.start()


def maybe_raise_kiosk() -> None:
    """Throttled resurface on ES activity."""
    if time.time() - _last_kiosk_raise < KIOSK_RAISE_MIN_INTERVAL:
        return
    schedule_kiosk_raise()


# --------------------------------------------------------------------------
# display watcher — a hotplug is three losses, and one script fixes all three
# --------------------------------------------------------------------------
#
# The marquee panel is a thing the user physically unplugs. Observed live:
# replugging it brought DP-2 back at 1920x1080 instead of its preferred
# 2560x720, left the kiosk window sized to the wrong mode, and reset the
# touchscreen's Coordinate Transformation Matrix to identity. All three
# already have a verified remedy — deploy/kiosk-start.sh, which derives the
# geometry, sets the preferred mode, resizes/raises the kiosk and re-maps
# every touch device. Nothing re-ran it on a hotplug; that is the whole gap.
#
# So this watcher does not re-implement any of that. It watches
# `xrandr --listmonitors` (one line per output: name, resolution, offset —
# the cheapest complete signal) and, when the marquee's line actually
# changes, re-invokes the launcher.
#
# Acceptance #5 governs: the thread swallows everything, xrandr and the
# launcher both run under timeouts, and a box with no xrandr, no script or a
# wedged X simply keeps the behaviour it has today. Disable entirely with
# COMPANION_DISPLAY_WATCH=0.

XRANDR = os.environ.get("COMPANION_XRANDR", "xrandr")
XRANDR_TIMEOUT = 5

DISPLAY_WATCH_ENABLED = os.environ.get("COMPANION_DISPLAY_WATCH", "1") != "0"

# 10s: a hotplug is a human-timescale event, and the user is walking back to
# the cabinet. Two `xrandr --listmonitors` per 20s is noise next to what ES
# does; polling faster would only buy seconds off an already-manual action.
DISPLAY_POLL_SECONDS = 10.0

# Debounce. X reports an output the instant it is connected, before its mode
# list has settled, so the first frame of a hotplug is a lie worth ignoring.
# A change must still be there on a later tick — one full poll apart — before
# it is acted on. Cheap insurance against modesetting on a bounce.
DISPLAY_SETTLE_SECONDS = 5.0

# Floor between recoveries. The launcher's own comment says it best: an
# unnecessary modeset makes every window on the machine redraw, ES included,
# and ES redrawing is what buries the kiosk. A flapping cable must therefore
# cost at most one recovery every two minutes, not one per flap.
DISPLAY_RECOVER_MIN_INTERVAL = 120.0

# The launcher can legitimately take a while: it waits on X, waits on the
# daemon's /health, sleeps 2s after a modeset and 8s after a cold start.
KIOSK_START = ROOT / "deploy" / "kiosk-start.sh"
KIOSK_START_TIMEOUT = 240
# bash, not sh: the launcher uses here-strings and `local`, and Batocera's
# /bin/sh is busybox ash. Named by env so a dev box can substitute anything.
KIOSK_START_SHELL = os.environ.get("COMPANION_KIOSK_SHELL", "bash")

# The marquee output is normally "the connected one that is not primary" —
# the same rule kiosk-start.sh uses, since ES owns primary. Pinnable by env
# for a cabinet where that is not true.
MARQUEE_OUTPUT = os.environ.get("COMPANION_MARQUEE_OUTPUT", "").strip()

_MONITOR_LINE = re.compile(r"^\s*\d+:\s+(\S+)\s+(\S+)")
_MONITOR_GEOM = re.compile(r"^(\d+)x(\d+)\+(-?\d+)\+(-?\d+)$")


def _xrandr(args: list[str], timeout: float = XRANDR_TIMEOUT):
    """One xrandr call. CompletedProcess, or None if it failed/timed out."""
    if timeout <= 0:
        return None
    try:
        return subprocess.run(
            [XRANDR, *args],
            env={**os.environ, "DISPLAY": os.environ.get("DISPLAY", ":0")},
            capture_output=True, timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError):
        return None


def parse_listmonitors(text: str) -> list[dict]:
    """`xrandr --listmonitors` → [{name, w, h, x, y, primary}].

        Monitors: 2
         0: +*HDMI-1 1920/598x1080/336+0+0  HDMI-1
         1: +DP-2 2560/345x720/195+1920+0  DP-2

    The name is the last field (the output), the `*` in the second field is
    the primary marker, and the physical millimetres in the geometry are
    dropped. Any line that does not parse is skipped, never fatal."""
    out = []
    for line in text.splitlines():
        match = _MONITOR_LINE.match(line)
        if not match:
            continue
        fields = line.split()
        name = fields[-1]
        primary = "*" in match.group(1)
        geom = _MONITOR_GEOM.match(re.sub(r"/\d+", "", match.group(2)))
        if not geom or not name:
            continue
        w, h, x, y = (int(g) for g in geom.groups())
        if w <= 0 or h <= 0:
            continue
        out.append({"name": name, "w": w, "h": h, "x": x, "y": y,
                    "primary": primary})
    return out


def read_marquee_layout() -> str | None | bool:
    """The marquee output's line, as a comparable signature.

        "DP-2 2560x720+1920+0"   the marquee, as it is right now
        None                     no marquee output present
        False                    could not ask (no xrandr, timeout, garbage)

    False is deliberately not None: "the panel is gone" and "I have no idea"
    must not be confused, or a wedged xrandr would look like an unplug and a
    recovered xrandr like a replug."""
    done = _xrandr(["--listmonitors"])
    if done is None or done.returncode != 0:
        return False
    monitors = parse_listmonitors(done.stdout.decode("utf-8", "ignore"))
    if not monitors:
        return False
    chosen = None
    if MARQUEE_OUTPUT:
        chosen = next((m for m in monitors if m["name"] == MARQUEE_OUTPUT), None)
    else:
        chosen = next((m for m in monitors if not m["primary"]), None)
    if chosen is None:
        return None
    return (f'{chosen["name"]} {chosen["w"]}x{chosen["h"]}'
            f'+{chosen["x"]}+{chosen["y"]}')


def _classify_transition(old: str | None, new: str | None) -> str | None:
    """Why (if at all) this change is worth re-running the launcher for.

    A DISAPPEARING output was originally treated as "remember, do nothing" —
    there is no mode to set and no output to map touch to, so there seemed to
    be nothing to recover. That was wrong, and a reboot with the panel
    unplugged proved it: the launcher's job when there is no marquee is to
    STOP the kiosk, because a kiosk with nowhere to live strands its window on
    the arcade's own display, on top of EmulationStation. Unplugging the panel
    mid-session leaves exactly that. So it is a trigger like any other, and
    the launcher decides what "recovery" means for it."""
    if new is None:
        return "disappeared" if old is not None else None
    if old is None:
        return "appeared"
    old_name, _, old_geom = old.partition(" ")
    new_name, _, new_geom = new.partition(" ")
    if old_name != new_name:
        return "output-changed"
    old_res = old_geom.split("+")[0]
    new_res = new_geom.split("+")[0]
    if old_res != new_res:
        return "resolution-changed"
    return "moved"          # same panel, new offset: window + touch matrix stale


class DisplayWatcher:
    """Polls the marquee's layout; re-runs the kiosk launcher on a change.

    Driven by `tick()` so the policy is testable without a clock: the thread
    in `start()` does nothing but call it on an interval and swallow whatever
    comes out."""

    def __init__(self, poll: float = DISPLAY_POLL_SECONDS,
                 settle: float = DISPLAY_SETTLE_SECONDS,
                 min_interval: float = DISPLAY_RECOVER_MIN_INTERVAL):
        self.poll = poll
        self.settle = settle
        self.min_interval = min_interval
        self.last: str | None | bool = False   # False = nothing observed yet
        self.pending: str | None = None
        self.pending_since = 0.0
        self.pending_seen = False
        # -inf, not 0: the floor is a gap between recoveries, and the first
        # one must not be swallowed just because the daemon started recently.
        self.last_recovery = float("-inf")
        self.recoveries = 0
        self._busy = False
        self._busy_lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    # -- policy ------------------------------------------------------------

    def tick(self, now: float | None = None) -> str | None:
        """One poll. Returns the reason a recovery ran, else None."""
        now = time.monotonic() if now is None else now
        seen = read_marquee_layout()
        if seen is False:
            return None                       # cannot see: change nothing
        if self.last is False:
            self.last = seen                  # baseline; never a trigger
            log("display.baseline", marquee=seen or "none")
            return None
        if seen == self.last:
            self.pending = None               # a bounce that came back
            self.pending_seen = False
            return None

        # Debounce: a change must survive one settle window before it counts.
        if seen != self.pending or not self.pending_seen:
            self.pending = seen
            self.pending_since = now
            self.pending_seen = True
            log("display.change", was=self.last or "none", now=seen or "none")
            return None
        if now - self.pending_since < self.settle:
            return None

        reason = _classify_transition(self.last, seen)
        if reason is None:                    # never had one, still have none
            self.last = seen
            self.pending = None
            self.pending_seen = False
            return None
        if reason == "disappeared":
            log("display.gone", was=self.last or "none")
        if now - self.last_recovery < self.min_interval:
            # Keep it pending: deferred, not dropped. A flapping cable is
            # answered at most once per min_interval.
            return None

        self.last = seen
        self.pending = None
        self.pending_seen = False
        self.last_recovery = now
        if self.recover(reason, marquee=seen):
            self.recoveries += 1
        return reason

    # -- action ------------------------------------------------------------

    def recover(self, reason: str, marquee: str = "") -> bool:
        """Re-run deploy/kiosk-start.sh. Never raises, never re-enters."""
        with self._busy_lock:
            if self._busy:
                log("display.recover.busy", reason=reason)
                return False
            self._busy = True
        try:
            script = KIOSK_START
            if not script.is_file():
                log("display.recover.skip", reason=reason,
                    missing=str(script))
                return False
            log("display.recover", reason=reason, marquee=marquee or "none")
            done = subprocess.run(
                [KIOSK_START_SHELL, str(script)],
                env={**os.environ, "DISPLAY": os.environ.get("DISPLAY", ":0")},
                capture_output=True, timeout=KIOSK_START_TIMEOUT,
            )
            tail = done.stdout.decode("utf-8", "ignore").strip().splitlines()
            log("display.recovered", reason=reason, rc=done.returncode,
                out=(tail[-1] if tail else None))
            return True
        except Exception as exc:               # noqa: BLE001 - acceptance #5
            log("display.recover.fail", reason=reason, error=str(exc))
            return False
        finally:
            with self._busy_lock:
                self._busy = False

    # -- thread ------------------------------------------------------------

    def _run(self) -> None:
        while not self._stop.wait(self.poll):
            try:
                self.tick()
            except Exception as exc:           # noqa: BLE001 - acceptance #5
                try:
                    log("display.watch.error", error=str(exc))
                except Exception:
                    pass

    def start(self) -> "DisplayWatcher":
        self._thread = threading.Thread(target=self._run, name="display-watch",
                                        daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()


_display_watcher: DisplayWatcher | None = None


def start_display_watcher() -> DisplayWatcher | None:
    """Start the watcher if this box can support one. Never raises."""
    global _display_watcher
    try:
        if not DISPLAY_WATCH_ENABLED:
            log("display.watch.off", reason="COMPANION_DISPLAY_WATCH=0")
            return None
        if shutil.which(XRANDR) is None:
            log("display.watch.off", reason="no-xrandr")
            return None
        _display_watcher = DisplayWatcher().start()
        log("display.watch.on", poll=DISPLAY_POLL_SECONDS,
            settle=DISPLAY_SETTLE_SECONDS,
            floor=DISPLAY_RECOVER_MIN_INTERVAL)
        return _display_watcher
    except Exception as exc:                   # noqa: BLE001 - acceptance #5
        try:
            log("display.watch.off", reason=str(exc))
        except Exception:
            pass
        return None


def target_classes(mode: str) -> tuple[str, ...]:
    """Which window should a hotkey reach in this mode?

    game    → the emulator that is running
    browse  → EmulationStation, the thing the user is looking at
    attract → EmulationStation too; nothing else is up to receive it."""
    return EMULATOR_CLASSES if mode == "game" else ES_CLASSES


def target_name(mode: str) -> str:
    return "emulator" if mode == "game" else "emulationstation"


def find_target_window(mode: str, deadline: float | None = None) -> str | None:
    """First window id matching this mode's candidate classes, newest first.

    Ordered: the earlier a class sits in the list the more we trust it. `None`
    means we could not identify a target — the caller fires blind."""
    for klass in target_classes(mode):
        budget = XDOTOOL_TIMEOUT if deadline is None else deadline - time.monotonic()
        wids = _windows_of_class(klass, min(XDOTOOL_TIMEOUT, budget))
        if wids:
            return wids[-1]
        if deadline is not None and time.monotonic() >= deadline:
            return None
    return None


def activate_window(wid: str, deadline: float | None = None) -> bool:
    """Give a window X input focus. False if the WM does not confirm.

    `--sync` waits for that confirmation, which is the whole point — without it
    the keystroke can race ahead of the focus change. It is also the call that
    could hang if the WM is wedged, hence the timeout it inherits from
    _xdotool and the caller's deadline."""
    budget = XDOTOOL_TIMEOUT if deadline is None else deadline - time.monotonic()
    done = _xdotool(["windowactivate", "--sync", wid], min(XDOTOOL_TIMEOUT, budget))
    return done is not None and done.returncode == 0


def send_keystroke(keysym: str, mode: str = "") -> dict:
    """Aim, then inject one keystroke into the cabinet's X session.

        → {"ok": bool, "aimed": bool, "window": str|None, "target": str}

    `aimed` is the honest bit: True means we found the mode's window and the WM
    confirmed focus before the key went out; False means the key was fired
    blind at whatever holds focus, which is the pre-K3 behaviour and is still
    better than not sending it. Both are logged distinguishably.

    Aiming unconditionally on every injection is deliberate — see the K3 note
    above. Each tap re-steals focus to the kiosk, so each tap must re-aim; that
    also makes the fix self-correcting no matter what else moved focus.

    Never raises."""
    deadline = time.monotonic() + KEY_AIM_BUDGET
    window = find_target_window(mode, deadline)
    aimed = bool(window) and activate_window(window, deadline)
    done = _xdotool(["key", "--clearmodifiers", keysym])
    return {
        "ok": done is not None and done.returncode == 0,
        "aimed": aimed,
        "window": window,
        "target": target_name(mode),
    }


def find_system_logo(system: str) -> Path | None:
    """First existing theme logo for a system id. None means text banner."""
    if (not system or "/" in system or "\\" in system or ".." in system
            or system.startswith(".")):
        return None
    names = [system]
    if system in VIRTUAL_SYSTEM_LOGOS:
        names.append(VIRTUAL_SYSTEM_LOGOS[system])
    for base in SYSLOGO_DIRS:
        for name in names:
            for ext in SYSLOGO_EXTENSIONS:
                candidate = base / (name + ext)
                try:
                    if candidate.is_file():
                        return candidate
                except OSError:
                    continue
    return None

LOG_MAX_BYTES = 1024 * 1024          # §4/U1: rotate at 1 MB
LOG_KEEP = 1                          # plus the live file — 2 MB ceiling total
SSE_HEARTBEAT_SECONDS = 15


# --------------------------------------------------------------------------
# logging — one line per event, rotated, never fatal
# --------------------------------------------------------------------------

_log_lock = threading.Lock()


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _boot_time() -> float | None:
    """Unix timestamp of the last system boot, or None off-Linux."""
    try:
        with open("/proc/uptime", encoding="ascii") as fh:
            return time.time() - float(fh.read().split()[0])
    except (OSError, ValueError, IndexError):
        return None


def log(event: str, **fields) -> None:
    """One line per event. Falls back to stderr; never raises."""
    parts = " ".join(
        f'{k}="{v}"' if isinstance(v, str) and " " in v else f"{k}={v}"
        for k, v in fields.items()
        if v is not None
    )
    line = f"{_now()}  {event:<14} {parts}".rstrip()
    try:
        with _log_lock:
            _rotate_if_needed()
            LOG.parent.mkdir(parents=True, exist_ok=True)
            with LOG.open("a", encoding="utf-8") as fh:
                fh.write(line + "\n")
    except OSError:
        print(line, file=sys.stderr, flush=True)


def _rotate_if_needed() -> None:
    try:
        if LOG.exists() and LOG.stat().st_size >= LOG_MAX_BYTES:
            LOG.replace(LOG.parent / f"{LOG.name}.{LOG_KEEP}")
    except OSError:
        pass


# --------------------------------------------------------------------------
# state — one in-memory object, mirrored to disk
# --------------------------------------------------------------------------


class State:
    """
    One in-memory object (§2), now with three modes:

        game    — a game is running (ES game-start .. game-end)
        browse  — the user is scrolling ES; `selected` is what's highlighted
        attract — nothing running, nothing selected

    Browse-along is a user-requested scope addition (DECISIONS.md): the panel
    follows the ES selection like the marquee on a real cabinet row. A running
    game always outranks the selection; selection updates arriving mid-game
    are recorded but do not change what the panel shows. On game-end the panel
    falls back to the last selection, which is exactly where ES itself lands.

    The disk mirror (DECISIONS.md §2d) exists only so a daemon restart does
    not strand the panel. Disk is a cache, memory is the truth.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._game: dict | None = None
        self._selected: dict | None = None

    def start(self, system: str, rom: str, name: str) -> dict:
        with self._lock:
            self._game = {
                "system": system,
                "rom": rom,
                "name": name or rom,
                "since": _now(),
            }
            self._persist()
            return dict(self._game)

    def stop(self) -> None:
        with self._lock:
            self._game = None
            self._persist()

    def select(self, system: str, rom: str, name: str) -> None:
        with self._lock:
            self._selected = {"system": system, "rom": rom, "name": name or rom}
            self._persist()

    def select_system(self, system: str) -> None:
        with self._lock:
            self._selected = {"system": system, "rom": None, "name": system}
            self._persist()

    def reset(self) -> None:
        """Test hook: back to cold-boot attract."""
        with self._lock:
            self._game = None
            self._selected = None

    def snapshot(self) -> dict:
        with self._lock:
            if self._game:
                mode = "game"
            elif self._selected:
                mode = "browse"
            else:
                mode = "attract"
            return {
                "mode": mode,
                "game": dict(self._game) if self._game else None,
                "selected": dict(self._selected) if self._selected else None,
            }

    # -- disk mirror: best-effort in both directions ------------------------

    def _persist(self) -> None:
        """Atomic write. A failure here must never fail a request."""
        try:
            ROOT.mkdir(parents=True, exist_ok=True)
            tmp = STATE_FILE.with_name(STATE_FILE.name + ".tmp")
            tmp.write_text(json.dumps({"game": self._game,
                                       "selected": self._selected}),
                           encoding="utf-8")
            tmp.replace(STATE_FILE)
        except OSError as exc:
            log("state.persist.fail", error=type(exc).__name__)

    def restore(self) -> None:
        try:
            data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        game = data.get("game")
        if isinstance(game, dict) and game.get("rom"):
            if self._predates_boot(game.get("since")):
                # Machine rebooted since this game started (power cut, hard
                # reset): nothing is actually running. Keep it as a selection
                # so the marquee still shows something sensible, not a
                # phantom in-game state.
                data.setdefault("selected", None)
                data["selected"] = data["selected"] or {
                    "system": game["system"], "rom": game["rom"],
                    "name": game.get("name") or game["rom"],
                }
                log("state.stale_game_demoted", rom=game.get("rom"))
            else:
                self._game = game
                log("state.restored", rom=game.get("rom"))
        selected = data.get("selected")
        if isinstance(selected, dict) and selected.get("system"):
            self._selected = selected

    @staticmethod
    def _predates_boot(since: str | None) -> bool:
        """True when `since` is clearly from before the current boot. On any
        doubt (no /proc/uptime, unparseable stamp) err toward stale — a wrong
        'browse' beats a phantom 'game'."""
        boot = _boot_time()
        if boot is None:
            return False  # non-Linux dev box: restarts happen, reboots don't
        try:
            started = datetime.strptime(since or "", "%Y-%m-%dT%H:%M:%SZ") \
                .replace(tzinfo=timezone.utc).timestamp()
        except ValueError:
            return True
        return started < boot


# --------------------------------------------------------------------------
# SSE hub — fan-out to every connected panel
# --------------------------------------------------------------------------


class Hub:
    """One unbounded queue per subscriber. Slow readers cannot block writers.

    Queued items are (event, blob) pairs; the SSE writer frames them. Two
    event types exist: "state" (game/selection changes, U1) and "config"
    (overrides changed in the admin, M1) — panels re-render on either."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._subscribers: set[queue.Queue] = set()

    def subscribe(self) -> queue.Queue:
        q: queue.Queue = queue.Queue()
        with self._lock:
            self._subscribers.add(q)
        return q

    def unsubscribe(self, q: queue.Queue) -> None:
        with self._lock:
            self._subscribers.discard(q)

    def count(self) -> int:
        with self._lock:
            return len(self._subscribers)

    def publish(self, payload: dict, event: str = "state") -> None:
        blob = json.dumps(payload, separators=(",", ":"))
        with self._lock:
            targets = list(self._subscribers)
        for q in targets:
            q.put((event, blob))


STATE = State()
HUB = Hub()
GAMELISTS = gamelist.Gamelists(ROMS)
CONTROLS = controls_mod.Controls()


# --------------------------------------------------------------------------
# enriched state — what panels actually consume
# --------------------------------------------------------------------------


def enriched_state() -> dict:
    """
    The SSE payload: raw state plus resolved art (U2) and the control map
    (U6) for the *active target* — the running game in game mode, the ES
    selection in browse mode. Both resolutions are cached, so this is cheap
    enough to compute on every publish (including at scroll rate).

    Additive over U1's {"game": …} shape: existing consumers keep working.
    The panel decides between <img src=art.url> and the text banner from
    art.kind; art.path never crosses the wire here (it is server-local detail,
    visible via /resolve for debugging).
    """
    snap = STATE.snapshot()
    target = snap["game"] if snap["mode"] == "game" else snap["selected"]

    if not target:                                  # attract
        snap["art"] = None
        snap["controls"] = None
        return snap

    if not target.get("rom"):                       # system-level selection
        if find_system_logo(target["system"]) is not None:
            snap["art"] = {"kind": "file", "scope": "system",
                           "url": "/syslogo/" + quote(target["system"]),
                           "name": target.get("name") or target["system"]}
        else:
            snap["art"] = {"kind": "text", "name": target["system"],
                           "scope": "system"}
        snap["controls"] = None
        return snap

    resolution = GAMELISTS.resolve(target["system"], target["rom"],
                                   target.get("name"))
    art = {"kind": resolution["kind"], "name": resolution["name"]}
    if resolution["kind"] == "file":
        art["source"] = resolution["source"]
        art["url"] = f"/art/{quote(target['system'])}/{quote(target['rom'])}"
    else:
        art["reason"] = resolution["reason"]
    snap["art"] = art
    snap["controls"] = CONTROLS.lookup(target["system"], target["rom"])
    # The scraped description, for the one game that is on screen. /library
    # deliberately omits it (a few hundred bytes times the whole library for a
    # field only the active game can show); here it is exactly one game, and
    # it saves the marquee a round trip at scroll rate.
    detail = GAMELISTS.detail(target["system"], target["rom"])
    if detail.get("desc"):
        snap["desc"] = detail["desc"]
    return snap


# --------------------------------------------------------------------------
# overrides — the marquee-admin store (M1)
# --------------------------------------------------------------------------
#
# One JSON object, schema owned by the admin/marquee pages (see
# docs/handoff/marquee-admin/PLAN.md). The daemon treats it as opaque: it
# validates shape and size, persists atomically, and broadcasts a "config"
# SSE event so every open page re-renders. It never interprets the contents.

_overrides_lock = threading.Lock()


def load_overrides() -> dict:
    try:
        data = json.loads(OVERRIDES_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_overrides(data: dict) -> bool:
    try:
        ROOT.mkdir(parents=True, exist_ok=True)
        tmp = OVERRIDES_FILE.with_name(OVERRIDES_FILE.name + ".tmp")
        tmp.write_text(json.dumps(data), encoding="utf-8")
        tmp.replace(OVERRIDES_FILE)
        return True
    except OSError as exc:
        log("overrides.persist.fail", error=type(exc).__name__)
        return False


# Scrolling refires game-selected for reasons that do not change the target
# (ES quirks, hook retries). Publishing an identical target again would only
# make the panel flicker — skip it. State on SSE connect is never deduped.
_publish_lock = threading.Lock()
_last_published_key: tuple | None = None


def publish_state(force: bool = False) -> None:
    global _last_published_key
    payload = enriched_state()
    target = payload["game"] if payload["mode"] == "game" else payload["selected"]
    key = (payload["mode"], (target or {}).get("system"), (target or {}).get("rom"))
    with _publish_lock:
        if not force and key == _last_published_key:
            return
        _last_published_key = key
    HUB.publish(payload)


# --------------------------------------------------------------------------
# request handling
# --------------------------------------------------------------------------


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "companion/1.0"

    # BaseHTTPRequestHandler logs every request to stderr. We have our own log.
    def log_message(self, fmt, *args):  # noqa: A003 - stdlib signature
        pass

    # -- plumbing ----------------------------------------------------------

    def _send(self, status: HTTPStatus, body: bytes, ctype: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        # A handler that gave up mid-body (a drained, refused upload) hangs up
        # after this response. Saying so lets the client retire the connection
        # deliberately instead of discovering it as an error on the next
        # request it sends down the same socket.
        if self.close_connection:
            self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: HTTPStatus, payload: dict) -> None:
        self._send(status, json.dumps(payload).encode("utf-8"), "application/json")

    # -- dispatch ----------------------------------------------------------

    def do_GET(self) -> None:  # noqa: N802 - stdlib signature
        self._guarded(self._route_get)

    def do_POST(self) -> None:  # noqa: N802 - stdlib signature
        self._guarded(self._route_post)

    def do_PUT(self) -> None:  # noqa: N802 - stdlib signature
        self._guarded(self._route_put)

    def _guarded(self, fn) -> None:
        """
        Nothing escapes to the server loop. A handler that dies takes its own
        request with it and nothing else.
        """
        try:
            fn()
        except (BrokenPipeError, ConnectionResetError):
            pass  # panel went away mid-response; normal, not worth a line
        except Exception as exc:  # noqa: BLE001 - deliberate catch-all
            log("request.error", path=self.path, error=f"{type(exc).__name__}: {exc}")
            try:
                self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False})
            except OSError:
                pass

    def _route_get(self) -> None:
        url = urlparse(self.path)
        path, query = url.path.rstrip("/") or "/", parse_qs(url.query)

        if path == "/health":
            return self._json(HTTPStatus.OK, {"ok": True, **STATE.snapshot(),
                                              "subscribers": HUB.count()})
        if path == "/event/start":
            return self._event_start(query)
        if path == "/event/stop":
            return self._event_stop()
        if path == "/event/select":
            return self._event_select(query)
        if path == "/event/system":
            return self._event_system(query)
        if path == "/events":
            return self._events()
        if path == "/library":
            return self._library(query)
        if path == "/overrides":
            return self._json(HTTPStatus.OK, load_overrides())
        if path == "/dev":
            return self._dev()
        if path.startswith("/art/"):
            return self._art(path)
        if path.startswith("/meta/"):
            return self._meta(path)
        if path.startswith("/media/"):
            return self._media(path)
        if path.startswith("/resolve/"):
            return self._resolve(path)
        if path.startswith("/controls/"):
            return self._controls(path)
        if path.startswith("/marquee-art/"):
            return self._marquee_art(path)
        if path.startswith("/syslogo/"):
            return self._syslogo(path)
        if any(path == p or path.startswith(p + "/") for p in STATIC_PREFIXES):
            return self._static(path)
        return self._json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "no such route"})

    def _drain(self, length: int) -> None:
        """Read and discard a body we are about to refuse, so the client sees
        the response instead of a connection reset."""
        remaining = min(length, 32 * 1024 * 1024)
        while remaining > 0:
            chunk = self.rfile.read(min(remaining, 65536))
            if not chunk:
                break
            remaining -= len(chunk)
        self.close_connection = True

    def _route_put(self) -> None:
        path = urlparse(self.path).path
        if path.startswith("/marquee-art/"):
            return self._art_upload(path)
        if path.rstrip("/") != "/overrides":
            return self._json(HTTPStatus.NOT_FOUND, {"ok": False})

        length = int(self.headers.get("Content-Length") or 0)
        if length > OVERRIDES_MAX_BYTES:
            # Drain (bounded) before answering, or the client may see a
            # connection reset instead of the 413 and the unread body bytes
            # would corrupt the next request on this connection.
            remaining = min(length, 8 * 1024 * 1024)
            while remaining > 0:
                chunk = self.rfile.read(min(remaining, 65536))
                if not chunk:
                    break
                remaining -= len(chunk)
            self.close_connection = True
            return self._json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                              {"ok": False, "error": "overrides too large"})
        raw = self.rfile.read(length) if length else b""
        try:
            data = json.loads(raw or b"null")
        except ValueError:
            return self._json(HTTPStatus.BAD_REQUEST,
                              {"ok": False, "error": "bad json"})
        if not isinstance(data, dict):
            return self._json(HTTPStatus.BAD_REQUEST,
                              {"ok": False, "error": "overrides must be a JSON object"})

        with _overrides_lock:
            if not save_overrides(data):
                return self._json(HTTPStatus.INTERNAL_SERVER_ERROR,
                                  {"ok": False, "error": "persist failed"})
        log("overrides.saved", bytes=len(raw), keys=",".join(sorted(data)) or None)
        HUB.publish(data, event="config")
        return self._json(HTTPStatus.OK, {"ok": True})

    def _route_post(self) -> None:
        path = urlparse(self.path).path.rstrip("/")
        if path == "/key":
            return self._key()
        if path == "/favorite":
            return self._favorite()
        if path == "/es-meta":
            return self._es_meta()
        if path != "/cmd":
            return self._json(HTTPStatus.NOT_FOUND, {"ok": False})

        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            action = (json.loads(raw or b"{}") or {}).get("action")
        except ValueError:
            return self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "bad json"})
        if not action:
            return self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "no action"})

        # SEAM (U4): src/commands.py dispatches to UDP :55355 / batocera CLI /
        # the ES web server. Until then this is honest about doing nothing —
        # §4/U4: "untested commands ship disabled, not hopeful".
        log("cmd.unimplemented", action=action)
        return self._json(HTTPStatus.NOT_IMPLEMENTED,
                          {"ok": False, "action": action, "error": "dispatch lands in U4"})

    def _favorite(self) -> None:
        """Toggle a game's favorite through ES. {system, rom, favorite}."""
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            body = json.loads(raw or b"{}") or {}
        except ValueError:
            return self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "bad json"})

        system = str(body.get("system") or "").strip()
        rom = str(body.get("rom") or "").strip()
        favorite = bool(body.get("favorite"))
        if not system or not rom:
            return self._json(HTTPStatus.BAD_REQUEST,
                              {"ok": False, "error": "system and rom are required"})

        ok = es_set_favorite(system, rom, favorite)
        log("favorite" if ok else "favorite.fail",
            system=system, rom=rom, value=str(favorite).lower())
        if not ok:
            return self._json(HTTPStatus.BAD_GATEWAY, {
                "ok": False,
                "error": "EmulationStation did not accept it — is ES running?",
            })
        return self._json(HTTPStatus.OK, {"ok": True, "favorite": favorite})

    def _key(self) -> None:
        """Marquee hotkey tap → one keystroke into X. {id, key, label}."""
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            body = json.loads(raw or b"{}") or {}
        except ValueError:
            return self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "bad json"})

        keysym = keysym_for(str(body.get("key") or ""))
        if keysym is None:
            return self._json(HTTPStatus.BAD_REQUEST,
                              {"ok": False, "error": "unmappable key"})
        if shutil.which(XDOTOOL) is None:
            log("key.unavailable", key=keysym)
            return self._json(HTTPStatus.NOT_IMPLEMENTED,
                              {"ok": False, "error": "xdotool not available"})

        # The state machine already knows who should get this: the running
        # emulator in game mode, EmulationStation otherwise.
        mode = STATE.snapshot()["mode"]
        sent = send_keystroke(keysym, mode)
        ok = sent["ok"]
        log("key.sent" if ok else "key.fail", key=keysym, id=body.get("id"),
            mode=mode, aim="aimed" if sent["aimed"] else "blind",
            target=sent["target"], window=sent["window"])
        status = HTTPStatus.OK if ok else HTTPStatus.INTERNAL_SERVER_ERROR
        return self._json(status, {"ok": ok, "key": keysym, "mode": mode,
                                   "aimed": sent["aimed"],
                                   "target": sent["target"],
                                   "window": sent["window"]})

    # -- routes ------------------------------------------------------------

    def _event_start(self, query: dict) -> None:
        def one(key: str) -> str:
            return (query.get(key) or [""])[0].strip()

        system, rom, name = one("system"), one("rom"), one("name")
        if not system or not rom:
            return self._json(HTTPStatus.BAD_REQUEST,
                              {"ok": False, "error": "system and rom are required"})

        game = STATE.start(system, rom, name)
        log("event.start", system=system, rom=rom, name=name or None)
        publish_state()
        return self._json(HTTPStatus.OK, {"ok": True, "game": game})

    def _event_stop(self) -> None:
        STATE.stop()
        log("event.stop")
        publish_state()
        schedule_kiosk_raise()   # ES redraws after a quit; resurface the kiosk
        return self._json(HTTPStatus.OK, {"ok": True, "game": None})

    def _event_select(self, query: dict) -> None:
        """ES game-selected — the user highlighted a game while browsing."""
        def one(key: str) -> str:
            return (query.get(key) or [""])[0].strip()

        # Screensaver churn must not drive the marquee all night. The hook
        # filters these too; this is defence for hooks we did not write.
        reason = one("reason")
        if reason in ("randomvideo", "slideshow"):
            return self._json(HTTPStatus.OK, {"ok": True, "ignored": reason})

        system, rom, name = one("system"), one("rom"), one("name")
        if not system or not rom:
            return self._json(HTTPStatus.BAD_REQUEST,
                              {"ok": False, "error": "system and rom are required"})
        STATE.select(system, rom, name)
        log("event.select", system=system, rom=rom)
        publish_state()
        maybe_raise_kiosk()
        return self._json(HTTPStatus.OK, {"ok": True})

    def _event_system(self, query: dict) -> None:
        """ES system-selected — the user is on a system row, no game yet."""
        system = (query.get("system") or [""])[0].strip()
        if not system:
            return self._json(HTTPStatus.BAD_REQUEST,
                              {"ok": False, "error": "system is required"})
        STATE.select_system(system)
        log("event.system", system=system)
        publish_state()
        maybe_raise_kiosk()
        return self._json(HTTPStatus.OK, {"ok": True})

    @staticmethod
    def _split_system_rom(path: str) -> tuple[str, str] | None:
        parts = [unquote(p) for p in path.split("/") if p]
        return (parts[1], parts[2]) if len(parts) == 3 else None

    def _art(self, path: str) -> None:
        """Serve the resolved art bytes, or an honest 404 {kind:'text'}."""
        pair = self._split_system_rom(path)
        if pair is None:
            return self._json(HTTPStatus.BAD_REQUEST, {"ok": False})
        system, rom = pair

        resolution = GAMELISTS.resolve(system, rom)
        if resolution["kind"] != "file":
            log("art.text", system=system, rom=rom, reason=resolution["reason"])
            return self._json(HTTPStatus.NOT_FOUND,
                              {"ok": False, "kind": "text",
                               "name": resolution["name"],
                               "reason": resolution["reason"]})

        target = Path(resolution["path"])
        try:
            body = target.read_bytes()
        except OSError:
            # Deleted between resolve and read; behave as if never there.
            log("art.race", system=system, rom=rom)
            return self._json(HTTPStatus.NOT_FOUND,
                              {"ok": False, "kind": "text",
                               "name": resolution["name"],
                               "reason": "art-files-missing"})
        ctype = gamelist.MIME.get(target.suffix.lower(), "application/octet-stream")
        log("art.file", system=system, rom=rom, source=resolution["source"],
            bytes=len(body))
        return self._send(HTTPStatus.OK, body, ctype)

    def _meta(self, path: str) -> None:
        """GET /meta/<system>/<rom> — the whole record for one game.

        What the admin's metadata editor reads to show the value underneath
        whatever the user has overridden.

        Sourced from gamelist.xml and then overlaid with whatever ES holds
        live, because those two disagree by design: ES keeps edits in memory
        and rewrites the file only when it exits. Reading the file alone means
        an edit pushed a minute ago appears not to have happened. ES down just
        means the overlay is skipped — the file is still a true answer, only an
        older one."""
        pair = self._split_system_rom(path)
        if pair is None:
            return self._json(HTTPStatus.BAD_REQUEST, {"ok": False})
        system, rom = pair
        record = GAMELISTS.detail(system, rom)

        live = es_game(system, rom)
        if live:
            # ES is authoritative while it is up: it loaded this gamelist at
            # startup, so its memory is the file plus every edit since. A field
            # ES does not mention is a field ES does not have — it omits empty
            # values rather than sending blanks — which means the user cleared
            # it and the file simply has not caught up yet.
            record["live"] = True
            for key in gamelist.DETAIL_TAGS + ("name",):
                value = live.get(key)
                if isinstance(value, str) and value.strip():
                    record[key] = value.strip()
                elif key != "name":
                    record.pop(key, None)
            released = str(live.get("releasedate") or "")
            record.pop("year", None)
            if len(released) >= 4 and released[:4].isdigit():
                record["year"] = released[:4]
            record["favorite"] = str(live.get("favorite", "")).lower() == "true"
            record["scraped"] = True
        else:
            record["live"] = False
        return self._json(HTTPStatus.OK, {"ok": True, **record})

    def _es_meta(self) -> None:
        """POST /es-meta — push metadata into EmulationStation's own database.

        {system, rom, fields:{name, desc, genre, ...}}. The companion's own
        override store is unaffected; the admin clears the overrides it just
        pushed once ES confirms, so the value stops being an override and
        becomes the baseline."""
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            body = json.loads(raw or b"{}") or {}
        except ValueError:
            return self._json(HTTPStatus.BAD_REQUEST,
                              {"ok": False, "error": "bad json"})

        system = str(body.get("system") or "").strip()
        rom = str(body.get("rom") or "").strip()
        fields = body.get("fields")
        if not system or not rom or not isinstance(fields, dict) or not fields:
            return self._json(HTTPStatus.BAD_REQUEST,
                              {"ok": False,
                               "error": "system, rom and fields are required"})
        if len(fields) > len(ES_WRITABLE):
            return self._json(HTTPStatus.BAD_REQUEST,
                              {"ok": False, "error": "too many fields"})

        result = es_set_fields(system, rom, fields)
        status = HTTPStatus.OK if result["ok"] else HTTPStatus.BAD_GATEWAY
        return self._json(status, result)

    def _media(self, path: str) -> None:
        """GET /media/<kind>/<system>/<rom> — scraped image/video/thumbnail
        bytes, so the admin can show the user what is already there.

        Video gets Range support: Chromium will play a progressive mp4 without
        it, but seeking in the admin's preview needs it and it is fifteen
        lines."""
        parts = [unquote(p) for p in path.split("/") if p]
        if len(parts) != 4:
            return self._json(HTTPStatus.BAD_REQUEST, {"ok": False})
        _, kind, system, rom = parts

        found = GAMELISTS.media(system, rom, kind)
        if found is None:
            return self._json(HTTPStatus.NOT_FOUND,
                              {"ok": False, "kind": kind, "reason": "no-media"})
        if not self._send_ranged(Path(found["path"])):
            return self._json(HTTPStatus.NOT_FOUND,
                              {"ok": False, "kind": kind, "reason": "no-media"})

    def _send_ranged(self, target: Path) -> bool:
        """Serve a file, honouring a Range request. False (nothing sent) if it
        vanished between resolution and read — the caller decides what that
        means, since /media and /marquee-art word it differently."""
        try:
            size = target.stat().st_size
            start, end = self._range(size)
            with target.open("rb") as fh:
                fh.seek(start)
                body = fh.read(end - start + 1)
        except OSError:
            return False

        partial = (start, end) != (0, size - 1)
        self.send_response(HTTPStatus.PARTIAL_CONTENT if partial else HTTPStatus.OK)
        self.send_header("Content-Type", gamelist.MIME.get(
            target.suffix.lower(), "application/octet-stream"))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(len(body)))
        if partial:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)
        return True

    def _range(self, size: int) -> tuple[int, int]:
        """Parse a single-range request header against a known size. Anything
        malformed, multi-range, or unsatisfiable degrades to the whole file —
        a player that asked for a range copes fine with getting all of it."""
        header = (self.headers.get("Range") or "").strip()
        whole = (0, max(size - 1, 0))
        if not header.startswith("bytes=") or "," in header:
            return whole
        spec = header[len("bytes="):].strip()
        first, _, last = spec.partition("-")
        try:
            if not first:                       # bytes=-N — the final N bytes
                length = int(last)
                return (max(size - length, 0), size - 1) if length > 0 else whole
            start = int(first)
            end = int(last) if last else size - 1
        except ValueError:
            return whole
        if start > end or start >= size:
            return whole
        return start, min(end, size - 1)

    def _resolve(self, path: str) -> None:
        """Resolution metadata as JSON — the debugging view of /art."""
        pair = self._split_system_rom(path)
        if pair is None:
            return self._json(HTTPStatus.BAD_REQUEST, {"ok": False})
        system, rom = pair
        resolution = GAMELISTS.resolve(system, rom)
        return self._json(HTTPStatus.OK, {"ok": True, "system": system,
                                          "rom": rom, **resolution})

    def _controls(self, path: str) -> None:
        """Control map for one rom — same lookup the SSE payload embeds."""
        pair = self._split_system_rom(path)
        if pair is None:
            return self._json(HTTPStatus.BAD_REQUEST, {"ok": False})
        system, rom = pair
        return self._json(HTTPStatus.OK,
                          {"ok": True, "system": system, "rom": rom,
                           "controls": CONTROLS.lookup(system, rom)})

    def _static(self, path: str) -> None:
        """Serve public/ files for the marquee and admin pages. Page roots
        (/marquee, /admin) resolve to their index.html; everything must
        realpath-land inside public/ and pass the extension allowlist."""
        clean = unquote(path).rstrip("/")
        if clean in ("/marquee", "/admin"):
            clean += "/index.html"

        candidate = Path(clean.lstrip("/"))
        if candidate.is_absolute() or ".." in candidate.parts:
            return self._json(HTTPStatus.NOT_FOUND, {"ok": False})
        mime = STATIC_MIME.get(candidate.suffix.lower())
        if mime is None:
            return self._json(HTTPStatus.NOT_FOUND, {"ok": False})

        try:
            base = PUBLIC_DIR.resolve(strict=True)
            target = (base / candidate).resolve(strict=True)
        except (OSError, RuntimeError):
            return self._json(HTTPStatus.NOT_FOUND, {"ok": False})
        if not target.is_file() or (base != target and base not in target.parents):
            return self._json(HTTPStatus.NOT_FOUND, {"ok": False})

        try:
            body = target.read_bytes()
        except OSError:
            return self._json(HTTPStatus.NOT_FOUND, {"ok": False})

        # Pages re-read on every load (edits land live, like /dev); fonts are
        # immutable-in-practice and worth a day of cache on the kiosk.
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control",
                         "max-age=86400" if target.suffix == ".woff2" else "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _art_upload(self, path: str) -> None:
        """PUT /marquee-art/<name> — store media from the admin.

        Images arrive already cropped and re-encoded by the admin's canvas, so
        the daemon needs no image library and §1's zero-dependency rule holds.
        Video arrives as picked: a browser cannot transcode without a codec
        library either, so the file is stored verbatim and only ever served
        back to a <video> element that can decode it or cannot.

        Validates the name, the size, and that the body really is what its
        extension claims, then writes atomically."""
        length = int(self.headers.get("Content-Length") or 0)

        name = safe_art_name(unquote(path[len("/marquee-art/"):]).strip("/"))
        if name is None:
            # Drain first. This branch refuses the name before looking at the
            # body, so without it a rejected 96 MB video stays in the socket
            # and the next request on that keep-alive connection parses video
            # bytes as its request line. Same failure the oversize branch was
            # already fixed for; this one was simply missed.
            self._drain(length)
            return self._json(HTTPStatus.BAD_REQUEST,
                              {"ok": False, "error": "bad filename"})

        suffix = Path(name).suffix.lower()
        is_video = suffix in gamelist.VIDEO_EXTENSIONS
        cap = MARQUEE_VIDEO_MAX_BYTES if is_video else MARQUEE_ART_MAX_BYTES

        if length > cap:
            self._drain(length)
            return self._json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                              {"ok": False,
                               "error": ("video too large" if is_video
                                         else "image too large")})
        raw = self.rfile.read(length) if length else b""
        if not raw:
            return self._json(HTTPStatus.BAD_REQUEST,
                              {"ok": False, "error": "empty body"})
        # The extension decides which family we demand, so a .png full of mp4
        # cannot slip in by being a valid something-else.
        sniffed = sniff_video(raw) if is_video else sniff_image(raw)
        if sniffed is None:
            return self._json(HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
                              {"ok": False,
                               "error": ("not a video" if is_video
                                         else "not an image")})

        try:
            base = ROOT / MARQUEE_ART_DIR_NAME
            base.mkdir(parents=True, exist_ok=True)
            target = base / name
            tmp = target.with_name(target.name + ".tmp")
            tmp.write_bytes(raw)
            tmp.replace(target)
        except OSError as exc:
            log("art.upload.fail", name=name, error=type(exc).__name__)
            return self._json(HTTPStatus.INTERNAL_SERVER_ERROR,
                              {"ok": False, "error": "write failed"})

        log("art.upload", name=name, bytes=len(raw))
        return self._json(HTTPStatus.OK, {
            "ok": True,
            "art": MARQUEE_ART_DIR_NAME + "/" + name,   # what the admin stores
            "url": "/marquee-art/" + quote(name),
        })

    def _marquee_art(self, path: str) -> None:
        """Admin override media: files under COMPANION_ROOT/marquees/, put
        there by the crop tool or over the SMB share. Same containment
        discipline as /art, and video gets the same Range support as /media."""
        rel = unquote(path[len("/marquee-art/"):])
        # Stored art paths follow the design's convention ("marquees/x.png",
        # relative to the share); this route already serves that folder, so a
        # leading "marquees/" would double it. Accept both spellings.
        if rel.lower().startswith(MARQUEE_ART_DIR_NAME + "/"):
            rel = rel[len(MARQUEE_ART_DIR_NAME) + 1:]
        candidate = Path(rel)
        if (not rel or candidate.is_absolute() or ".." in candidate.parts
                or candidate.suffix.lower() not in companion_media_extensions()):
            return self._json(HTTPStatus.NOT_FOUND, {"ok": False})
        try:
            base = (ROOT / MARQUEE_ART_DIR_NAME).resolve(strict=True)
            target = (base / candidate).resolve(strict=True)
        except (OSError, RuntimeError):
            return self._json(HTTPStatus.NOT_FOUND, {"ok": False})
        if not target.is_file() or (base != target and base not in target.parents):
            return self._json(HTTPStatus.NOT_FOUND, {"ok": False})
        return self._send_ranged(target)

    def _syslogo(self, path: str) -> None:
        """Theme logo for a system row. find_system_logo owns sanitising."""
        system = unquote(path[len("/syslogo/"):]).strip("/")
        target = find_system_logo(system)
        if target is None:
            return self._json(HTTPStatus.NOT_FOUND,
                              {"ok": False, "kind": "text", "name": system})
        try:
            body = target.read_bytes()
        except OSError:
            return self._json(HTTPStatus.NOT_FOUND, {"ok": False})
        ctype = ("image/svg+xml" if target.suffix.lower() == ".svg"
                 else gamelist.MIME.get(target.suffix.lower(),
                                        "application/octet-stream"))
        log("syslogo", system=system, file=target.name)
        return self._send(HTTPStatus.OK, body, ctype)

    def _dev(self) -> None:
        """The browser test rig. Read per request so edits show up live; a
        missing file is a 404, never a crash."""
        try:
            body = (PUBLIC_DIR / "dev.html").read_bytes()
        except OSError:
            return self._json(HTTPStatus.NOT_FOUND,
                              {"ok": False, "error": "public/dev.html missing"})
        return self._send(HTTPStatus.OK, body, "text/html; charset=utf-8")

    def _library(self, query: dict) -> None:
        """Bare: systems with counts. ?system=<name>: that system's roms,
        each with its resolution result. Read-only; nothing touches state."""
        system = (query.get("system") or [""])[0].strip()
        if system:
            return self._json(HTTPStatus.OK, {
                "ok": True, "system": system,
                "roms": GAMELISTS.roms_for(system),
            })
        return self._json(HTTPStatus.OK, {"ok": True,
                                          "systems": GAMELISTS.systems()})

    def _events(self) -> None:
        """
        SSE stream. Emits current state on connect, then every change.

        Framed as read-until-close (Connection: close, no Content-Length),
        which is the legal HTTP/1.1 framing for an open-ended body and what
        EventSource expects.
        """
        q = HUB.subscribe()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True

        log("sse.connect", subscribers=HUB.count())
        try:
            self._sse_send("state",
                           json.dumps(enriched_state(), separators=(",", ":")))
            while True:
                try:
                    self._sse_send(*q.get(timeout=SSE_HEARTBEAT_SECONDS))
                except queue.Empty:
                    # Comment frame. Keeps the socket warm and lets the panel
                    # notice a dead daemon instead of believing a silent one.
                    self.wfile.write(b": heartbeat\n\n")
                    self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            HUB.unsubscribe(q)
            log("sse.disconnect", subscribers=HUB.count())

    def _sse_send(self, event: str, blob: str) -> None:
        self.wfile.write(b"event: " + event.encode("ascii")
                         + b"\ndata: " + blob.encode("utf-8") + b"\n\n")
        self.wfile.flush()


# --------------------------------------------------------------------------
# entrypoint
# --------------------------------------------------------------------------


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def serve() -> int:
    STATE.restore()
    try:
        httpd = Server((HOST, PORT), Handler)
    except OSError as exc:
        # Port taken or address unavailable. Say so and exit non-zero rather
        # than dying silently inside a service wrapper.
        log("bind.fail", host=HOST, port=PORT, error=str(exc))
        print(f"companion: cannot bind {HOST}:{PORT}: {exc}", file=sys.stderr)
        return 1

    def shutdown(signum, _frame):
        log("daemon.stop", signal=signum)
        threading.Thread(target=httpd.shutdown, daemon=True).start()

    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            signal.signal(sig, shutdown)
        except (ValueError, OSError):
            pass  # not on the main thread, or unsupported on this platform

    log("daemon.start", host=HOST, port=PORT, roms=str(ROMS), pid=os.getpid())
    watcher = start_display_watcher()
    try:
        httpd.serve_forever()
    finally:
        if watcher is not None:
            watcher.stop()
        httpd.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(serve())
