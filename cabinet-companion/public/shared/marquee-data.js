// Shared data for the Batocera marquee + admin.
//
// Ported from docs/handoff/marquee-admin/arcade-data.js. The design's tables
// (controller presets, glyphs, colours, view registry, hotkeys, style options,
// the merge chain) are kept verbatim. Two things the design could not have on
// this cabinet are replaced:
//
//   - GAMES/SYSTEMS were demo stand-ins  -> the daemon's /library is the truth
//   - localStorage was the store          -> the daemon's /overrides is the store
//
// Every request this module makes is same-origin and relative, so the pages
// just work wherever the daemon serves them. setBase() exists only so the node
// test can point the same code at a throwaway daemon on a random port.

let BASE = "";

/** Prefix every daemon request. Tests only — the pages never call this. */
export function setBase(url) {
  BASE = url ? String(url).replace(/\/+$/, "") : "";
}

export const BUTTON_ORDER = ["t1", "t2", "t3", "b1", "b2", "b3"];

export const VIEWS = [
  { id: "marquee", name: "Marquee", hint: "Full-bleed game art" },
  { id: "split", name: "Controls Split", hint: "Art left, P1 controls right" },
  { id: "triple", name: "Controls + Hotkeys", hint: "Art, game controls, system hotkeys" }
];

// Per-system fallbacks. A game with no label of its own inherits these.
// The design's seven entries, plus this cabinet's real system dirs.
export const SYSTEM_DEFAULTS = {
  arcade: { view: "split", controller: "arcade", stick: "8-Way", buttons: { t1: "1", t2: "2", t3: "3", b1: "4", b2: "5", b3: "6" } },
  neogeo: { view: "split", controller: "neogeo", stick: "8-Way", buttons: { t1: "A", t2: "B", t3: "", b1: "C", b2: "D", b3: "" } },
  snes: { view: "triple", controller: "snes", stick: "D-Pad", buttons: { t1: "Y", t2: "X", t3: "L", b1: "B", b2: "A", b3: "R" } },
  nes: { view: "marquee", controller: "nes", stick: "D-Pad", buttons: { t1: "", t2: "", t3: "", b1: "B", b2: "A", b3: "" } },
  megadrive: { view: "split", controller: "megadrive", stick: "D-Pad", buttons: { t1: "X", t2: "Y", t3: "Z", b1: "A", b2: "B", b3: "C" } },
  psx: { view: "triple", controller: "psx", stick: "D-Pad", buttons: { t1: "□", t2: "△", t3: "L1", b1: "✕", b2: "○", b3: "R1" } },
  n64: { view: "triple", controller: "n64", stick: "Stick", buttons: { t1: "C◀", t2: "C▲", t3: "Z", b1: "B", b2: "A", b3: "R" } },

  // Real arcade system dirs — all four inherit the design's `arcade` entry.
  mame: { view: "split", controller: "arcade", stick: "8-Way", buttons: { t1: "1", t2: "2", t3: "3", b1: "4", b2: "5", b3: "6" } },
  fbneo: { view: "split", controller: "arcade", stick: "8-Way", buttons: { t1: "1", t2: "2", t3: "3", b1: "4", b2: "5", b3: "6" } },
  naomi: { view: "split", controller: "arcade", stick: "8-Way", buttons: { t1: "1", t2: "2", t3: "3", b1: "4", b2: "5", b3: "6" } },
  dice: { view: "split", controller: "arcade", stick: "8-Way", buttons: { t1: "1", t2: "2", t3: "3", b1: "4", b2: "5", b3: "6" } },

  dreamcast: { view: "split", controller: "dreamcast", stick: "D-Pad", buttons: { t1: "X", t2: "Y", t3: "", b1: "A", b2: "B", b3: "" } },
  switch: { view: "triple", controller: "switchpro", stick: "D-Pad", buttons: { t1: "Y", t2: "X", t3: "L", b1: "B", b2: "A", b3: "R" } },
  gba: { view: "marquee", controller: "nes", stick: "D-Pad", buttons: { t1: "", t2: "", t3: "L", b1: "B", b2: "A", b3: "R" } },
  pcengine: { view: "marquee", controller: "nes", stick: "D-Pad", buttons: { t1: "", t2: "", t3: "", b1: "II", b2: "I", b3: "" } },
  c64: { view: "marquee", controller: "arcade", stick: "8-Way", buttons: { t1: "", t2: "", t3: "", b1: "Fire", b2: "", b3: "" } }
};

// A system dir with no entry above still has to render something sane.
export const GENERIC_SYSTEM_DEFAULT = {
  view: "split", controller: "arcade", stick: "8-Way",
  buttons: { t1: "", t2: "", t3: "", b1: "", b2: "", b3: "" }
};

// Display names, keyed by the real system directory under /userdata/roms.
export const SYSTEM_META = {
  // ES virtual rows (auto-collections) — the carousel fires system-selected
  // for these exactly like real systems
  all: { name: "All Games", short: "ALL" },
  favorites: { name: "Favorites", short: "FAVS" },
  lastplayed: { name: "Last Played", short: "RECENT" },
  mame: { name: "Arcade", short: "MAME" },
  fbneo: { name: "Arcade", short: "FBNEO" },
  naomi: { name: "Sega Naomi", short: "NAOMI" },
  dice: { name: "Discrete Arcade", short: "DICE" },
  neogeo: { name: "Neo Geo", short: "NEOGEO" },
  snes: { name: "Super Nintendo", short: "SNES" },
  nes: { name: "Nintendo", short: "NES" },
  megadrive: { name: "Mega Drive", short: "GENESIS" },
  pcengine: { name: "PC Engine", short: "PCE" },
  gba: { name: "Game Boy Advance", short: "GBA" },
  c64: { name: "Commodore 64", short: "C64" },
  dreamcast: { name: "Dreamcast", short: "DC" },
  switch: { name: "Switch", short: "SWITCH" },
  steam: { name: "Steam", short: "STEAM" },
  ports: { name: "Ports", short: "PORTS" },
  prboom: { name: "Doom", short: "PRBOOM" },
  mrboom: { name: "Mr. Boom", short: "MRBOOM" },
  cannonball: { name: "OutRun", short: "CANNONBALL" },
  devilutionx: { name: "Diablo", short: "DEVILUTION" },
  sdlpop: { name: "Prince of Persia", short: "SDLPOP" },
  pygame: { name: "Pygame", short: "PYGAME" },
  odcommander: { name: "OD Commander", short: "ODC" }
};

function metaFor(dir) {
  const id = String(dir || "");
  return SYSTEM_META[id] || { name: id, short: id.toUpperCase() };
}

// ---- library client ----------------------------------------------------------
// Replaces the design's demo GAMES array. One /library call for the system
// list, then one per system for its roms. Everything is cached in memory: the
// gamelist only changes when someone scrapes, and a `config` SSE event is not
// a library change.

let _library = null;

/** rom basename, lowercased, final extension dropped. "SMW.ZIP" -> "smw" */
function stemOf(rom) {
  const name = String(rom || "").split(/[\\/]/).pop();
  const dot = name.lastIndexOf(".");
  return (dot > 0 ? name.slice(0, dot) : name).toLowerCase();
}

function artUrlFor(system, rom, kind) {
  if (kind !== "file") return "";
  return "/art/" + encodeURIComponent(system) + "/" + encodeURIComponent(rom);
}

function toGame(system, entry) {
  const rom = String(entry.rom || "");
  return {
    id: stemOf(rom),
    rom: rom,
    system: system,
    title: entry.name || stemOf(rom),
    subtitle: "",
    year: entry.year,
    publisher: entry.publisher,
    developer: entry.developer,
    players: entry.players,
    genre: entry.genre,
    rating: entry.rating,
    region: entry.region,
    lang: entry.lang,
    favorite: !!entry.favorite,   // EmulationStation's own flag, read-only
    artUrl: artUrlFor(system, rom, entry.kind),
    view: undefined
  };
}

/**
 * The full scraped record for one game, including the long description and
 * which media the gamelist actually points at on disk.
 *
 * /library carries the scalars; this carries what only one game at a time
 * needs. The admin's editor asks for it when a game is selected, to show the
 * scraped value underneath whatever the user has overridden.
 *
 * Never throws: a daemon that is down yields an empty record, which the
 * editor renders as "nothing scraped" rather than a broken panel.
 */
export async function loadMeta(system, rom) {
  try {
    return await getJSON("/meta/" + encodeURIComponent(system) +
                         "/" + encodeURIComponent(rom));
  } catch (e) {
    return { ok: false, system: system, rom: rom, scraped: false, media: {} };
  }
}

/** URL for one scraped media file — "" when the kind is not one we serve. */
export function mediaUrl(system, rom, kind) {
  if (!system || !rom || !MEDIA_KINDS.includes(kind)) return "";
  return BASE + "/media/" + encodeURIComponent(kind) + "/" +
         encodeURIComponent(system) + "/" + encodeURIComponent(rom);
}

export const MEDIA_KINDS = ["marquee", "image", "thumbnail", "video"];

async function getJSON(path) {
  const res = await fetch(BASE + path);
  if (!res.ok) throw new Error("HTTP " + res.status + " for " + path);
  return res.json();
}

/**
 * Fetch the whole library and cache it.
 * -> { systems: [{ id, name, short, games: [Game] }], games: [Game] }
 * Never throws: a daemon that is down yields an empty library, which the
 * pages render as "no games" rather than a blank screen.
 */
export async function loadLibrary() {
  let rows = [];
  try {
    const body = await getJSON("/library");
    rows = Array.isArray(body && body.systems) ? body.systems : [];
  } catch (e) {
    rows = [];
  }

  // Per-system fetches run concurrently (the browser pools them); doing the
  // twenty-odd systems serially made first paint pay every round trip in a
  // row, which was visibly slow over a tunnel and needless on the kiosk.
  const fetched = await Promise.all(rows.map(async row => {
    const dir = String((row && row.system) || "");
    if (!dir) return null;
    try {
      const body = await getJSON("/library?system=" + encodeURIComponent(dir));
      return { dir, roms: Array.isArray(body && body.roms) ? body.roms : [] };
    } catch (e) {
      return { dir, roms: [] };
    }
  }));

  const systems = [];
  const games = [];
  for (const item of fetched) {
    if (!item) continue;
    const meta = metaFor(item.dir);
    const list = item.roms.map(entry => toGame(item.dir, entry));
    systems.push({ id: item.dir, name: meta.name, short: meta.short, games: list });
    for (const game of list) games.push(game);
  }

  _library = { systems: systems, games: games };
  return _library;
}

/** The cached library. Throws if loadLibrary() has not resolved yet. */
export function getLibrary() {
  if (!_library) throw new Error("marquee-data: await loadLibrary() first");
  return _library;
}

export function gameById(id) {
  if (!_library || !id) return null;
  const want = String(id);
  return _library.games.find(g => g.id === want) || null;
}

/** Rom lookup for SSE targets: matched case-insensitively on the basename stem. */
export function gameByRom(system, rom) {
  if (!_library) return null;
  const want = stemOf(rom);
  if (!want) return null;
  const sys = String(system || "");
  return _library.games.find(g => g.system === sys && g.id === want) || null;
}

// ---- overrides client --------------------------------------------------------
// Replaces localStorage. The daemon is the store; the two pages run on
// different machines, so nothing browser-local would ever agree.

export async function fetchOverrides() {
  try {
    const res = await fetch(BASE + "/overrides");
    if (!res.ok) return {};
    const data = await res.json();
    return (data && typeof data === "object" && !Array.isArray(data)) ? data : {};
  } catch (e) {
    return {};
  }
}

/**
 * Toggle a game's favorite. The daemon relays it to EmulationStation's own
 * API — gamelist.xml is never written by us. Returns {ok, error?}; the
 * caller updates its cached Game only on success, because until ES flushes
 * on exit the file we read /library from still says the old thing.
 */
export async function setFavorite(game, favorite) {
  try {
    const res = await fetch(BASE + "/favorite", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ system: game.system, rom: game.rom, favorite: !!favorite })
    });
    const body = await res.json().catch(() => null);
    if (res.ok && body && body.ok) {
      game.favorite = !!favorite;      // the cached record ES just agreed to
      return { ok: true };
    }
    return { ok: false, error: (body && body.error) || ("HTTP " + res.status) };
  } catch (e) {
    return { ok: false, error: "Could not reach the companion daemon." };
  }
}

/**
 * Which of the admin's detail fields EmulationStation can actually hold, and
 * what it calls them. Probed field by field on the cabinet (2026-08-06):
 * everything here echoes back on the next read, while image/video/marquee/
 * thumbnail and any key ES does not know are refused.
 *
 * `subtitle` is absent on purpose — ES has no such tag, so it stays the
 * companion's own. `year` is ES's `releasedate`, which wants a full stamp.
 */
export const ES_FIELD_MAP = {
  title: "name",
  desc: "desc",
  developer: "developer",
  publisher: "publisher",
  genre: "genre",
  players: "players",
  rating: "rating",
  region: "region",
  lang: "lang",
  year: "releasedate"
};

/** "1985" -> "19850101T000000". Anything not a bare year passes through. */
export function toReleaseDate(year) {
  const y = String(year == null ? "" : year).trim();
  return /^\d{4}$/.test(y) ? y + "0101T000000" : y;
}

/**
 * Push metadata into EmulationStation's own database, through the daemon.
 *
 * `fields` is keyed by the admin's names; the mapping to ES's names happens
 * here so callers never have to know that Year is really releasedate.
 *
 * ES owns persistence from there: the value lives in its memory and reaches
 * gamelist.xml when ES exits, exactly as an edit made in ES's own metadata
 * screen would. We still never write that file ourselves.
 *
 * -> {ok, written:[admin names], refused:[admin names], error}
 */
export async function pushToES(game, fields) {
  const body = {};
  const backToOurs = {};
  Object.keys(fields || {}).forEach(key => {
    const esKey = ES_FIELD_MAP[key];
    if (!esKey) return;                       // companion-only, e.g. subtitle
    backToOurs[esKey] = key;
    body[esKey] = key === "year" ? toReleaseDate(fields[key]) : String(fields[key] == null ? "" : fields[key]);
  });
  if (!Object.keys(body).length) {
    return { ok: false, written: [], refused: [], error: "nothing to send" };
  }
  const ours = list => (list || []).map(k => backToOurs[k] || k);
  try {
    const res = await fetch(BASE + "/es-meta", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ system: game.system, rom: game.rom, fields: body })
    });
    const out = await res.json().catch(() => null);
    if (!out) return { ok: false, written: [], refused: [], error: "HTTP " + res.status };
    return {
      ok: !!out.ok,
      written: ours(out.written),
      refused: ours(out.refused),
      error: out.error || (res.ok ? null : "HTTP " + res.status)
    };
  } catch (e) {
    return { ok: false, written: [], refused: [], error: "Could not reach the companion daemon." };
  }
}

export async function putOverrides(data) {
  try {
    const res = await fetch(BASE + "/overrides", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data || {})
    });
    return !!(res && res.ok);
  } catch (e) {
    return false;
  }
}

// Batocera / RetroArch keyboard shortcuts. Tapping a key on the marquee sends
// the keystroke to the machine, so these are real keys, not pad combinations —
// the ★+button combos in Batocera's own cheat sheet are the GAMEPAD spelling
// of these same actions, and reach RetroArch through evdev, not through X.
//
// Read off the cabinet's own retroarchcustom.cfg (2026-08-07), not from the
// wiki. That distinction cost three broken tiles: this list previously carried
// RetroArch's generic defaults, but Batocera overrides most of them. Save was
// F2 where the cabinet binds F3, the slot keys were one off in both
// directions, Rewind and Fast forward named keys nothing was listening on, and
// "Eject disc" sent F11 — which on this machine is REWIND. Screenshot and
// frame advance are gone entirely because Batocera leaves them unbound
// (`input_screenshot = "nul"`), and a tile that cannot work is worse than no
// tile: on a marquee it reads as a promise.
//
// Rewind and Fast forward are RetroArch HOLD binds. An injected keystroke is a
// press and release, so a tap nudges rather than sustains — said plainly in
// the desc, because the alternative is a control that looks broken.
//
// If a tap does nothing at all, the next thing to suspect is
// `input_enable_hotkey = "shift"`, also set on this cabinet: RetroArch may
// require shift held for these to fire, making the real binding shift+Escape
// and so on. Unverified — it needs one live test with a game running.
export const HOTKEYS = [
  { id: "exit", key: "Esc", label: "Exit game", desc: "Back to EmulationStation" },
  { id: "menu", key: "F1", label: "Emulator menu", desc: "RetroArch quick menu" },
  { id: "save", key: "F3", label: "Save state", desc: "Writes to the current slot" },
  { id: "load", key: "F4", label: "Load state", desc: "Reads the current slot" },
  { id: "slotdown", key: "F5", label: "Slot −", desc: "Previous save slot" },
  { id: "slotup", key: "F6", label: "Slot +", desc: "Next save slot" },
  { id: "rewind", key: "F11", label: "Rewind", desc: "Hold bind — a tap nudges" },
  { id: "ff", key: "F12", label: "Fast forward", desc: "Hold bind — a tap nudges" },
  { id: "pause", key: "p", label: "Pause", desc: "Freeze the emulated system" },
  { id: "reset", key: "F10", label: "Reset", desc: "Restart the running game" },
  { id: "fps", key: "F2", label: "FPS counter", desc: "Toggle the overlay" },
  { id: "translate", key: "F9", label: "Translate", desc: "AI service — text on screen" }
];

// ---- Key capture -------------------------------------------------------------
// The daemon is the authority on what can be sent: src/server.py's keysym_for()
// splits on '+', allows at most 4 parts, and refuses (400, nothing sent) any
// part that is not /^[A-Za-z0-9_]{1,16}$/. Everything below exists to make sure
// a key the admin captured is a key the cabinet will actually accept.

// Modifiers always come out in this order, so one physical combination has
// exactly one spelling. Left-to-right, the way the daemon reads them.
const HOTKEY_MODS = ["ctrl", "alt", "shift", "super"];

// KeyboardEvent.key values that need renaming. The target spelling is the one
// KEY_ALIASES understands AND the one the marquee tile can show unchanged
// (hotkeyTile prints hk.key verbatim) — 'Esc', never 'Escape' or 'KeyEscape'.
const HOTKEY_KEY_NAMES = {
  "Escape": "Esc", "Esc": "Esc",
  " ": "Space", "Spacebar": "Space", "Space": "Space",
  "ArrowUp": "Up", "ArrowDown": "Down",
  "ArrowLeft": "Left", "ArrowRight": "Right",
  "PageUp": "PgUp", "PageDown": "PgDn",
  "Delete": "Del", "Insert": "Ins",
  "Enter": "Enter", "Return": "Enter",
  "Backspace": "Backspace", "Tab": "Tab",
  "Home": "Home", "End": "End"
};

// A modifier pressed on its own is not a binding — capture keeps waiting.
const HOTKEY_MOD_KEYS = {
  Shift: 1, Control: 1, Alt: 1, Meta: 1, OS: 1, AltGraph: 1,
  CapsLock: 1, NumLock: 1, ScrollLock: 1, Fn: 1, FnLock: 1, Hyper: 1, Super: 1
};

export function isModifierKeyEvent(ev) {
  return !!(ev && HOTKEY_MOD_KEYS[ev.key]);
}

/** The modifiers held for this event, in the canonical order, as an array. */
export function hotkeyModifiers(ev) {
  if (!ev) return [];
  const held = { ctrl: ev.ctrlKey, alt: ev.altKey, shift: ev.shiftKey, super: ev.metaKey };
  return HOTKEY_MODS.filter(m => held[m]);
}

/**
 * KeyboardEvent -> the string stored in a hotkey row's `key`, or null when the
 * press cannot be expressed in the daemon's vocabulary (a bare modifier, dead
 * keys, punctuation with no keysym we can name).
 *
 * Letters and digits are stored LOWERCASE. `xdotool key P` presses shift+p, so
 * an uppercase letter silently means "with shift" — which is not what a user
 * pressing plain P asked for. Shift, when it is genuinely held, is carried in
 * the prefix instead ('shift+p'), so the modifier is stated once and only once.
 */
export function keyEventToHotkey(ev) {
  if (!ev || typeof ev.key !== "string" || !ev.key) return null;
  if (HOTKEY_MOD_KEYS[ev.key]) return null;

  const raw = ev.key;
  let name = null;
  if (Object.prototype.hasOwnProperty.call(HOTKEY_KEY_NAMES, raw)) {
    name = HOTKEY_KEY_NAMES[raw];
  } else if (/^F([1-9]|1[0-9]|2[0-4])$/.test(raw)) {
    name = raw;
  } else if (/^[A-Za-z0-9]$/.test(raw)) {
    name = raw.toLowerCase();
  } else if (raw.length === 1 && typeof ev.code === "string") {
    // Shifted printables ('!' from shift+1) carry no usable keysym in .key, but
    // the physical key does: shift+1 is what xdotool wants anyway.
    const m = /^Key([A-Z])$/.exec(ev.code) || /^Digit([0-9])$/.exec(ev.code);
    if (m) name = m[1].toLowerCase();
  }
  if (!name) return null;

  const mods = hotkeyModifiers(ev);
  if (mods.length + 1 > 4) return null;      // the daemon's hard part limit
  return mods.concat([name]).join("+");
}

/**
 * Would src/server.py's keysym_for() accept this string? Mirrors its rules
 * exactly (split on '+', 1..4 non-empty parts, each /^[A-Za-z0-9_]{1,16}$/)
 * so the editor can flag a doomed value without a round trip.
 */
export function hotkeyIsSendable(name) {
  const parts = String(name == null ? "" : name).split("+").map(p => p.trim());
  if (!parts.length || parts.length > 4) return false;
  return parts.every(p => /^[A-Za-z0-9_]{1,16}$/.test(p));
}

// The design's default pointed at a hypothetical ES endpoint; the daemon
// grew a real one (POST /key → xdotool injection). Relative, so it works
// from the kiosk and from a tunnelled desktop browser alike. The admin's
// endpoint field still overrides it freely.
export const DEFAULT_ENDPOINT = "/key";

// ---- Controller icon presets -------------------------------------------------
// Each preset carries that console's own button glyphs and colours, plus the
// default placement onto this cabinet's 3x2 arcade cluster.
const K = (glyph, fill, fg, scale) => ({ glyph, fill, fg: fg || "#ffffff", scale: scale || 0 });
const GREY = "#4a4a52";
const LIGHT = "#d7d7dc";

export const CONTROLLERS = {
  arcade: { name: "Arcade", keys: {}, face: [], map: {} },
  nes: {
    name: "NES",
    face: [["B", 30, 50], ["A", 70, 50]],
    keys: { A: K("A", "#d02b2b"), B: K("B", "#d02b2b"), SEL: K("SEL", GREY), ST: K("ST", GREY) },
    map: { t1: "", t2: "", t3: "", b1: "B", b2: "A", b3: "" }
  },
  snes: {
    name: "SNES",
    face: [["Y", 16, 50], ["X", 50, 16], ["B", 50, 84], ["A", 84, 50]],
    keys: {
      A: K("A", "#e0353a"), B: K("B", "#f0c020", "#2a2208"),
      X: K("X", "#3b6fd4"), Y: K("Y", "#3faa5c"),
      L: K("L", LIGHT, "#17171a"), R: K("R", LIGHT, "#17171a")
    },
    map: { t1: "Y", t2: "X", t3: "L", b1: "B", b2: "A", b3: "R" }
  },
  megadrive: {
    name: "Mega Drive",
    face: [["X", 12, 26], ["Y", 45, 18], ["Z", 78, 24], ["A", 12, 70], ["B", 45, 62], ["C", 78, 68]],
    keys: {
      A: K("A", "#2b2b30"), B: K("B", "#2b2b30"), C: K("C", "#2b2b30"),
      X: K("X", "#2b2b30"), Y: K("Y", "#2b2b30"), Z: K("Z", "#2b2b30")
    },
    map: { t1: "X", t2: "Y", t3: "Z", b1: "A", b2: "B", b3: "C" }
  },
  neogeo: {
    name: "Neo Geo",
    face: [["A", 10, 68], ["B", 37, 44], ["C", 65, 36], ["D", 92, 44]],
    keys: {
      A: K("A", "#d0342c"), B: K("B", "#e8b923", "#2a2208"),
      C: K("C", "#3f9e4d"), D: K("D", "#2f6fd0")
    },
    map: { t1: "A", t2: "B", t3: "", b1: "C", b2: "D", b3: "" }
  },
  psx: {
    name: "PlayStation",
    face: [["SQ", 16, 50], ["TR", 50, 16], ["X", 50, 84], ["CI", 84, 50]],
    keys: {
      TR: K("▲", GREY, "#4fbf8b", 1.75), CI: K("●", GREY, "#e0555f", 2),
      X: K("✕", GREY, "#7f9fe8", 1.35), SQ: K("■", GREY, "#dd8cc4", 1.65),
      L1: K("L1", GREY), R1: K("R1", GREY), L2: K("L2", GREY), R2: K("R2", GREY)
    },
    map: { t1: "SQ", t2: "TR", t3: "R1", b1: "X", b2: "CI", b3: "R2" }
  },
  n64: {
    name: "Nintendo 64",
    face: [["B", 10, 46, 30], ["A", 34, 70, 34], ["CU", 74, 22, 24], ["CL", 56, 48, 24], ["CR", 92, 48, 24], ["CD", 74, 74, 24]],
    keys: {
      A: K("A", "#2f6fd0"), B: K("B", "#3f9e4d"),
      CU: K("C▲", "#e8c33a", "#2a2208"), CD: K("C▼", "#e8c33a", "#2a2208"),
      CL: K("C◀", "#e8c33a", "#2a2208"), CR: K("C▶", "#e8c33a", "#2a2208"),
      Z: K("Z", GREY), L: K("L", GREY), R: K("R", GREY)
    },
    map: { t1: "CL", t2: "CU", t3: "Z", b1: "B", b2: "A", b3: "R" }
  },
  gamecube: {
    name: "GameCube",
    face: [["A", 48, 52, 42], ["B", 12, 74, 26], ["X", 86, 40, 28], ["Y", 48, 10, 28]],
    keys: {
      A: K("A", "#3aab8c"), B: K("B", "#d0342c"),
      X: K("X", LIGHT, "#17171a"), Y: K("Y", LIGHT, "#17171a"),
      Z: K("Z", "#8a63c9"), L: K("L", LIGHT, "#17171a"), R: K("R", LIGHT, "#17171a")
    },
    map: { t1: "Y", t2: "X", t3: "Z", b1: "B", b2: "A", b3: "R" }
  },
  dreamcast: {
    name: "Dreamcast",
    face: [["X", 16, 50], ["Y", 50, 16], ["B", 84, 50], ["A", 50, 84]],
    keys: {
      A: K("A", LIGHT, "#17171a"), B: K("B", LIGHT, "#17171a"),
      X: K("X", LIGHT, "#17171a"), Y: K("Y", LIGHT, "#17171a"),
      L: K("L", LIGHT, "#17171a"), R: K("R", LIGHT, "#17171a")
    },
    map: { t1: "X", t2: "Y", t3: "", b1: "A", b2: "B", b3: "" }
  },
  switchpro: {
    name: "Switch Pro",
    face: [["Y", 16, 50], ["X", 50, 16], ["B", 50, 84], ["A", 84, 50]],
    keys: {
      A: K("A", "#2b2b30"), B: K("B", "#2b2b30"), X: K("X", "#2b2b30"), Y: K("Y", "#2b2b30"),
      L: K("L", "#2b2b30"), R: K("R", "#2b2b30"), ZL: K("ZL", "#2b2b30"), ZR: K("ZR", "#2b2b30")
    },
    map: { t1: "Y", t2: "X", t3: "L", b1: "B", b2: "A", b3: "R" }
  },
  xbox: {
    name: "Xbox",
    face: [["X", 16, 50], ["Y", 50, 16], ["B", 84, 50], ["A", 50, 84]],
    keys: {
      A: K("A", "#3fa34d"), B: K("B", "#d0342c"), X: K("X", "#2f6fd0"), Y: K("Y", "#e8c33a", "#2a2208"),
      LB: K("LB", GREY), RB: K("RB", GREY)
    },
    map: { t1: "X", t2: "Y", t3: "LB", b1: "A", b2: "B", b3: "RB" }
  }
};

export const ARCADE_RED = "#d8221c";

// A physical button's finish: bevelled gradient built from the preset colour.
export function buttonSkin(hex) {
  return "radial-gradient(circle at 36% 26%, color-mix(in oklab, " + hex + ", white 36%), " +
    hex + " 55%, color-mix(in oklab, " + hex + ", black 44%))";
}

// Resolve the six physical buttons into glyph + colour + action label.
export function resolveButtons(game) {
  const ctl = CONTROLLERS[game.controller] || CONTROLLERS.arcade;
  // If the game names any actions at all, an unnamed button is one this game
  // does not use - it dims, whether or not a preset key sits on it.
  const anyLabel = BUTTON_ORDER.some(k => game.buttons[k]);
  return BUTTON_ORDER.map(k => {
    const keyId = (game.map || {})[k];
    const key = keyId ? ctl.keys[keyId] : null;
    const used = !!game.buttons[k] || (!anyLabel && !!key);
    const hex = used ? (key ? key.fill : ARCADE_RED) : "#4a1a18";
    return {
      key: k,
      keyId: keyId || "",
      glyph: key ? key.glyph : "",
      scale: key ? (key.scale || (key.glyph.length > 1 ? 0.68 : 1)) : 1,
      label: String(game.buttons[k] || "").replace(/\\n/g, "\n"),
      fill: buttonSkin(hex),
      fg: used ? (key ? key.fg : "#ffffff") : "rgba(255,255,255,.26)",
      blank: !used
    };
  });
}

// ---- Look & motion -----------------------------------------------------------
export const BACKDROPS = {
  weave: { name: "Weave", css: "repeating-linear-gradient(135deg, #15151a 0 18px, #101014 18px 36px)" },
  flat: { name: "Flat", css: "#111116" },
  grid: { name: "Grid", css: "repeating-linear-gradient(0deg, rgba(255,255,255,.05) 0 1px, transparent 1px 34px), repeating-linear-gradient(90deg, rgba(255,255,255,.05) 0 1px, transparent 1px 34px), #0f0f13" },
  dots: { name: "Dots", css: "radial-gradient(rgba(255,255,255,.08) 1.5px, transparent 1.6px) 0 0 / 26px 26px, #0f0f13" },
  bars: { name: "Bars", css: "repeating-linear-gradient(90deg, #16161b 0 44px, #101014 44px 88px)" },
  glow: { name: "Glow", css: "radial-gradient(120% 140% at 50% 120%, #1c1c24 0%, #0e0e12 60%)" }
};

export const SCANLINES = { off: { name: "Off", op: "0" }, subtle: { name: "Subtle", op: ".5" }, strong: { name: "Strong", op: "1" } };

export const SWEEPS = {
  off: { name: "Off", dur: "9s", op: "0" },
  slow: { name: "Slow", dur: "14s", op: "1" },
  medium: { name: "Medium", dur: "9s", op: "1" },
  fast: { name: "Fast", dur: "5s", op: "1" }
};

export const DRIFTS = {
  off: { name: "Still", css: "none" },
  slow: { name: "Slow drift", css: "om-drift 34s ease-in-out infinite" },
  fast: { name: "Quick drift", css: "om-drift 16s ease-in-out infinite" }
};

export const ACCENTS = ["#e5312b", "#ff8a1f", "#f0c020", "#3faa5c", "#31c8e5", "#a066e8"];

export const DEFAULT_STYLE = { accent: "#e5312b", backdrop: "weave", scanlines: "subtle", sweep: "slow", drift: "slow" };

export function resolveStyle(overrides) {
  const st = (overrides && overrides.style) || {};
  const out = { ...DEFAULT_STYLE, ...st };
  return {
    accent: out.accent,
    artBg: (BACKDROPS[out.backdrop] || BACKDROPS.weave).css,
    scanOp: (SCANLINES[out.scanlines] || SCANLINES.subtle).op,
    sweepDur: (SWEEPS[out.sweep] || SWEEPS.slow).dur,
    sweepOp: (SWEEPS[out.sweep] || SWEEPS.slow).op,
    drift: (DRIFTS[out.drift] || DRIFTS.slow).css,
    raw: out
  };
}

// Shown when the library is empty (daemon down, or no gamelists at all). The
// pages get a normally-shaped resolved game instead of an exception.
const EMPTY_BASE = { id: "", rom: "", system: "", title: "No games", subtitle: "", artUrl: "" };

// Merge order: system defaults -> game record -> admin overrides.
//
// Real Game records carry no buttons/map/stick/view/note/art of their own —
// the daemon's gamelist has no such fields — so every `base.<x>` term below
// simply falls through to the system default or the override. That is the
// design's chain unchanged, not a special case.
export function resolveGame(gameId, overrides) {
  const base = gameById(gameId)
    || (_library && _library.games[0])
    || EMPTY_BASE;
  const sys = SYSTEM_DEFAULTS[base.system] || GENERIC_SYSTEM_DEFAULT;
  const ov = (overrides && overrides.games && overrides.games[base.id]) || {};
  const sysOv = (overrides && overrides.systems && overrides.systems[base.system]) || {};
  const buttons = {};
  BUTTON_ORDER.forEach(k => {
    buttons[k] = (ov.buttons && ov.buttons[k] !== undefined ? ov.buttons[k]
      : base.buttons && base.buttons[k] !== undefined ? base.buttons[k]
      : sysOv.buttons && sysOv.buttons[k] !== undefined ? sysOv.buttons[k]
      : (sys.buttons || {})[k]) || "";
  });
  const controller = ov.controller || base.controller || sysOv.controller || sys.controller || "arcade";
  const ctlDef = (CONTROLLERS[controller] || CONTROLLERS.arcade).map || {};
  const map = {};
  BUTTON_ORDER.forEach(k => {
    map[k] = (ov.map && ov.map[k] !== undefined) ? ov.map[k]
      : (base.map && base.map[k] !== undefined) ? base.map[k]
      : (sysOv.map && sysOv.map[k] !== undefined) ? sysOv.map[k]
      : (ctlDef[k] || "");
  });
  const meta = metaFor(base.system);
  return {
    ...base, ...ov, buttons, controller, map,
    // Design defect, fixed in the port: the reference chain skipped
    // sysOv.stick, so the stick label the admin's System-defaults editor
    // writes was never read. It slots in exactly where sysOv sits for every
    // other field (docs/handoff/marquee-admin/DECISIONS.md).
    stick: ov.stick || base.stick || sysOv.stick || sys.stick || "8-Way",
    view: ov.view || base.view || sysOv.view || sys.view || "marquee",
    // The design's games carried their own art path; real ones carry a daemon
    // URL instead. Both travel: `art` is the admin's override (a path under
    // the marquees share), `artUrl` is what the gamelist scraper already found.
    art: ov.art !== undefined ? ov.art : "",
    // The half-width companion to `art`, for the views whose art box is a
    // column rather than the full 2560x720. Same semantics as `art` on
    // purpose: a stored "" is a value the resolver acts on, not a fallback
    // trigger, so emptying it in the admin still resolves here.
    artSplit: ov.artSplit !== undefined ? ov.artSplit : "",
    artUrl: base.artUrl || "",
    systemName: meta.name || base.system,
    systemShort: meta.short || base.system
  };
}
