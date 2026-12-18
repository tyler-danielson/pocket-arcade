#!/usr/bin/env python3
"""
Batocera cabinet companion — gamelist reader and art resolution (U2).

Given (system, rom basename), read /userdata/roms/<system>/gamelist.xml and
resolve art in HANDOFF §4/U2 order:

    <marquee> → <wheel> → <image> → <thumbnail> → {kind:'text'}

Design constraints, all from the spec or from U0 findings:

  - stdlib only; xml.etree is stdlib, so §1's "no XML dependency" holds
  - NEVER raises on a missing or malformed gamelist — every failure path
    falls through to the text banner, which U0 showed is the primary render
    path on this cabinet anyway (9 <marquee> entries library-wide, 0 for mame)
  - cache parsed gamelists in memory, invalidated on file (mtime, size) change
  - rom matching is case-insensitive: the real mame gamelist has PACMAN.ZIP
  - real gamelists here carry a UTF-8 BOM and HTML entities; expat handles both
  - a truncated/malformed gamelist keeps every entry parsed before the damage

Containment: art paths come out of gamelist.xml, which is scraper-written and
only semi-trusted. A resolved path must realpath-land inside the roms root or
it is treated as missing. Extension allowlist applies before disk is touched.
"""

from __future__ import annotations

import threading
import xml.etree.ElementTree as ET
from pathlib import Path

# §4/U2 resolution order. <wheel> is not written by Batocera's scraper but
# other frontends emit it; checking it is free and the spec names it.
ART_ORDER = ("marquee", "wheel", "image", "thumbnail")

ART_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp"}

# Scraped video snaps. Batocera's scrapers write .mp4 almost exclusively;
# the others cost nothing to allow and someone's older library will have them.
VIDEO_EXTENSIONS = {".mp4", ".webm", ".mkv", ".avi", ".ogv"}

MIME = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".mkv": "video/x-matroska",
    ".avi": "video/x-msvideo",
    ".ogv": "video/ogg",
}

# Scalar metadata carried on every /library row. Short, bounded, and useful
# in a list. `desc` is deliberately absent — see DETAIL_TAGS.
META_TAGS = ("developer", "publisher", "genre", "players", "rating",
             "region", "lang")

# The full per-game record, served one game at a time by /meta. Descriptions
# run to a few hundred bytes each; on a real library they would dominate a
# /library payload for a field only the selected game ever needs.
DETAIL_TAGS = META_TAGS + ("desc",)

# Media the gamelist can point at, beyond the art-resolution chain. Each maps
# to the tags to try in order and the extensions that tag may legally name.
MEDIA_KINDS = {
    "marquee": (("marquee", "wheel"), ART_EXTENSIONS),
    "image": (("image",), ART_EXTENSIONS),
    "thumbnail": (("thumbnail",), ART_EXTENSIONS),
    "video": (("video",), VIDEO_EXTENSIONS),
}

# Every tag worth pulling out of a <game> element and keeping in the cache.
_PARSED_TAGS = ART_ORDER + DETAIL_TAGS + ("video",)


def _display_name(rom: str) -> str:
    """Best-effort human name for a rom with no gamelist entry."""
    stem = Path(rom).stem
    return stem if stem else rom


class Gamelists:
    """Parsed-gamelist cache for one roms root. All public methods are safe to
    call from any handler thread and never raise."""

    def __init__(self, roms_root: Path | str):
        self.roms = Path(roms_root)
        self._lock = threading.Lock()
        # system → ((mtime_ns, size), {rom_basename_lower: entry})
        self._cache: dict[str, tuple[tuple, dict]] = {}

    # -- parsing -----------------------------------------------------------

    def entries(self, system: str) -> dict[str, dict]:
        """{rom basename, lowercased → entry} for one system. {} on any failure."""
        if not system or "/" in system or "\\" in system or system.startswith("."):
            return {}
        gamelist = self.roms / system / "gamelist.xml"
        try:
            st = gamelist.stat()
            sig = (st.st_mtime_ns, st.st_size)
        except OSError:
            return {}

        with self._lock:
            cached = self._cache.get(system)
            if cached and cached[0] == sig:
                return cached[1]

        parsed = self._parse(gamelist)
        with self._lock:
            self._cache[system] = (sig, parsed)
        return parsed

    @staticmethod
    def _parse(gamelist: Path) -> dict[str, dict]:
        """One pass with iterparse; a ParseError keeps everything parsed so far."""
        entries: dict[str, dict] = {}
        try:
            for _event, element in ET.iterparse(str(gamelist)):
                if element.tag != "game":
                    continue
                rom_path = (element.findtext("path") or "").strip()
                if not rom_path:
                    element.clear()
                    continue
                basename = Path(rom_path).name
                entry: dict = {
                    "name": (element.findtext("name") or "").strip() or basename,
                }
                # Art tags, display metadata (year · publisher · players ·
                # genre), the long description, and the video snap. Optional
                # per entry; absent tags stay absent rather than going empty,
                # so a caller can tell "unscraped" from "scraped as blank".
                for tag in _PARSED_TAGS:
                    value = (element.findtext(tag) or "").strip()
                    if value:
                        entry[tag] = value
                # ES's own favourite flag. Read-only here, per §1 — the
                # gamelist is EmulationStation's database, not ours.
                if (element.findtext("favorite") or "").strip().lower() == "true":
                    entry["favorite"] = True
                released = (element.findtext("releasedate") or "").strip()
                if len(released) >= 4 and released[:4].isdigit():
                    entry["year"] = released[:4]
                entries[basename.lower()] = entry
                element.clear()
        except ET.ParseError:
            pass  # truncated or malformed: keep what we have
        except OSError:
            pass
        return entries

    # -- resolution --------------------------------------------------------

    def resolve(self, system: str, rom: str, name_hint: str | None = None) -> dict:
        """
        → {"kind":"file", "source":<tag>, "path":<abs>, "name":<str>}
        or {"kind":"text", "name":<str>, "reason":<str>}
        """
        if not system or not rom:
            return {"kind": "text", "name": name_hint or _display_name(rom or ""),
                    "reason": "bad-request"}

        table = self.entries(system)
        if not table:
            return {"kind": "text", "name": name_hint or _display_name(rom),
                    "reason": "no-gamelist"}

        entry = table.get(rom.lower())
        if entry is None:
            return {"kind": "text", "name": name_hint or _display_name(rom),
                    "reason": "rom-not-in-gamelist"}

        name = entry["name"]
        tried = False
        for tag in ART_ORDER:
            raw = entry.get(tag)
            if not raw:
                continue
            tried = True
            target = self._locate(system, raw)
            if target is not None:
                return {"kind": "file", "source": tag, "path": str(target),
                        "name": name}

        return {"kind": "text", "name": name,
                "reason": "art-files-missing" if tried else "no-art-tags"}

    def media(self, system: str, rom: str, kind: str) -> dict | None:
        """
        Locate one scraped media file for a game.

            → {"source": <tag>, "path": <abs>} or None

        Separate from resolve(): resolve() answers "what does the marquee
        show", which is one chain ending in a text banner. This answers "does
        this game have an <image>/<video>/<thumbnail>", which the admin needs
        per kind, with no fallback between kinds and no text substitute.
        """
        spec = MEDIA_KINDS.get(kind)
        if spec is None or not system or not rom:
            return None
        tags, extensions = spec
        entry = self.entries(system).get(rom.lower())
        if not entry:
            return None
        for tag in tags:
            raw = entry.get(tag)
            if not raw:
                continue
            target = self._locate(system, raw, extensions)
            if target is not None:
                return {"source": tag, "path": str(target)}
        return None

    def detail(self, system: str, rom: str) -> dict:
        """
        The whole scraped record for one game, for the admin's editor.

        Always a dict, even for a rom with no gamelist entry — the editor
        needs somewhere to start from, and "nothing scraped" is a legitimate
        answer rather than an error.
        """
        entry = self.entries(system).get((rom or "").lower()) or {}
        out: dict = {
            "system": system,
            "rom": rom,
            "name": entry.get("name") or _display_name(rom or ""),
            "scraped": bool(entry),
        }
        for tag in DETAIL_TAGS:
            if tag in entry:
                out[tag] = entry[tag]
        if "year" in entry:
            out["year"] = entry["year"]
        if entry.get("favorite"):
            out["favorite"] = True
        # Which media actually exist on disk, not merely which tags are
        # written — a gamelist routinely points at art a rescrape removed.
        media = {}
        for kind in MEDIA_KINDS:
            found = self.media(system, rom, kind)
            if found is not None:
                media[kind] = {"source": found["source"],
                               "file": Path(found["path"]).name}
        out["media"] = media
        return out

    def _locate(self, system: str, raw: str,
                extensions: set | None = None) -> Path | None:
        """Turn a gamelist media value into a real, contained, allowlisted file."""
        raw = raw.strip()
        if not raw:
            return None
        if extensions is None:
            extensions = ART_EXTENSIONS

        candidate = Path(raw)
        if candidate.suffix.lower() not in extensions:
            return None

        base = self.roms / system
        try:
            roms_root = self.roms.resolve(strict=True)
            if candidate.is_absolute():
                target = candidate.resolve(strict=True)
            else:
                # Scrapers write "./images/x.png"; Path handles the "./".
                target = (base / raw).resolve(strict=True)
        except (OSError, RuntimeError):
            return None

        if not target.is_file():
            return None
        # Containment: inside the roms root, symlinks already resolved.
        # Root-wide rather than per-system: absolute paths written by scrapers
        # may legitimately point at a sibling system's shared art directory.
        if roms_root != target and roms_root not in target.parents:
            return None
        return target

    # -- library enumeration (for /library and the walker) -----------------

    def systems(self) -> list[dict]:
        """Every system directory that has a gamelist, with entry counts."""
        found = []
        try:
            gamelists = sorted(self.roms.glob("*/gamelist.xml"))
        except OSError:
            return []
        for gl in gamelists:
            system = gl.parent.name
            found.append({"system": system, "games": len(self.entries(system))})
        return found

    def roms_for(self, system: str) -> list[dict]:
        """Every entry in one system's gamelist, with its resolution result
        and whatever display metadata the gamelist carries."""
        out = []
        for key, entry in sorted(self.entries(system).items()):
            resolution = self.resolve(system, key)
            item = {"rom": key, "name": entry["name"], "kind": resolution["kind"]}
            if resolution["kind"] == "file":
                item["source"] = resolution["source"]
            else:
                item["reason"] = resolution["reason"]
            # Scalars only. Media presence and `desc` cost a stat chain and a
            # few hundred bytes per row respectively, and the editor asks
            # /meta for one game at a time anyway.
            for tag in ("year",) + META_TAGS:
                if tag in entry:
                    item[tag] = entry[tag]
            if entry.get("favorite"):
                item["favorite"] = True
            out.append(item)
        return out
