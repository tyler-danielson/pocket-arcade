"""SQLite identities, allowlists and history. ROMs and saves are never stored here."""
import json
import re
import secrets
import sqlite3
import threading
import time
from pathlib import Path
from .common import check_secret, hash_secret


# The first choice in each set is the recommended value. The admin and both
# displays read the same defaults, including on an existing installation.
def pause_choices(default):
    durations = (2000, 3000, 4500, 6000, 8000, 10000, 12000, 15000, 20000, 30000, 45000, 60000)
    return (default, *(ms for ms in durations if ms != default))


SEASON_CHOICES = {
    'town_season': ('calendar', 'spring', 'summer', 'fall', 'winter'),
    'town_weather': ('auto', 'clear', 'breeze', 'rain', 'snow'),
}
DAY_CHOICES = {
    **SEASON_CHOICES,
    'town_light': ('clock', 'morning', 'day', 'sunset', 'night', 'original'),
    'sunrise': (7, 5, 6, 8, 9),
    'sunset': (18, 16, 17, 19, 20, 21, 22),
    'daily_game': ('rotate', 'off'),  # A pinned library ID is also accepted.
    'daily_every': (3, 2, 4, 5, 0),
    'daily_poster': (True, False),
}
# Route ratios are town destinations to cabinets. Zero skips that kind of stop.
TOUR_CHOICES = {
    'tour_route': ('3:1', '1:0', '8:1', '5:1', '2:1', '1:1', '1:2', '1:3', '1:5', '0:1'),
    'sight_ms': pause_choices(4500),
    'shop_ms': pause_choices(6000),
    'cabinet_ms': pause_choices(12000),
    'slide_seconds': (12, 6, 8, 10, 15, 20, 30, 45, 60),
    'attract_media': ('previews', 'artwork', 'marquee'),
    'match_cabinet': (True, False),
}
TOUCH_CHOICES = {
    'browse': ('floor', 'town'),
    'nearby': ('artwork', 'marquee', 'information', 'map'),
    'art_delay_ms': (500, 0, 250, 750, 1000, 1500, 2000),
    'bars_seconds': (5, 3, 8, 10, 15, 30, 0),
    'playing': ('information', 'controls', 'artwork', 'marquee'),
    'attract_seconds': (120, 30, 60, 180, 300, 600, 0),
    'brightness': (30, 15, 45, 60, 75, 100),
    'sounds': (True, False),
    'show_locked': (True, False),
    'confirm_exit': (True, False),
    **TOUR_CHOICES,
    **DAY_CHOICES,
}
TOUCH_DEFAULTS = {key: choices[0] for key, choices in TOUCH_CHOICES.items()}


def validate_touchpanel(values):
    if not isinstance(values, dict) or values.keys() != TOUCH_CHOICES.keys():
        raise ValueError('Check the touchpanel settings and try again.')
    for key, choices in TOUCH_CHOICES.items():
        if key == 'daily_game' and isinstance(values[key], str) and re.fullmatch('[a-f0-9]{32}', values[key]):
            continue
        if type(values[key]) is not type(choices[0]) or values[key] not in choices:
            raise ValueError('Choose a valid touchpanel option.')


def validate_login_destination(value):
    if not isinstance(value, str) or value not in ('all_games', 'systems'):
        raise ValueError('Choose All Games or Systems as the destination after login.')
    return value


class Store:
    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.catalog_revision = 0
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        PRAGMA journal_mode=WAL;
        PRAGMA foreign_keys=ON;
        CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS profiles (id TEXT PRIMARY KEY, name TEXT NOT NULL,
          all_games INTEGER NOT NULL DEFAULT 0, enabled INTEGER NOT NULL DEFAULT 1, pin TEXT NOT NULL DEFAULT '',
          login_destination TEXT NOT NULL DEFAULT 'all_games');
        CREATE TABLE IF NOT EXISTS permissions (profile TEXT REFERENCES profiles(id) ON DELETE CASCADE,
          game TEXT NOT NULL, PRIMARY KEY(profile,game));
        CREATE TABLE IF NOT EXISTS cards (id TEXT PRIMARY KEY, uid TEXT UNIQUE NOT NULL, label TEXT NOT NULL,
          kind TEXT NOT NULL, target TEXT NOT NULL, enabled INTEGER NOT NULL DEFAULT 1);
        CREATE TABLE IF NOT EXISTS games (id TEXT PRIMARY KEY, data TEXT NOT NULL, present INTEGER NOT NULL DEFAULT 1);
        CREATE TABLE IF NOT EXISTS history (id INTEGER PRIMARY KEY, time REAL NOT NULL, event TEXT NOT NULL, data TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS play_history ON history(event,id);
        CREATE TABLE IF NOT EXISTS panel_favorites (profile TEXT REFERENCES profiles(id) ON DELETE CASCADE,
          game TEXT NOT NULL, PRIMARY KEY(profile,game));
        """)
        with self.lock, self.db:
            # SQLite does not start a transaction for ALTER TABLE automatically.
            # Keep the column and legacy-value migration indivisible on failure.
            self.db.execute('BEGIN IMMEDIATE')
            if 'login_destination' not in {row['name'] for row in self.db.execute('PRAGMA table_info(profiles)')}:
                destination = validate_login_destination(self.get('login_destination', 'all_games'))
                self.db.execute("ALTER TABLE profiles ADD COLUMN login_destination TEXT NOT NULL DEFAULT 'all_games'")
                self.db.execute("UPDATE profiles SET login_destination=?", (destination,))
        for key, value in {"enforcement": False, "idle_seconds": 300, "recovery_verified": False}.items():
            if self.get(key) is None:
                self.set(key, value)
        with self.lock, self.db:
            if not self.db.execute("SELECT id FROM profiles LIMIT 1").fetchone():
                self.db.executemany("INSERT INTO profiles(id,name,all_games) VALUES (?,?,?)",
                                    [("admin", "Admin", 1), ("kid", "Kid", 0)])

    def get(self, key, default=None):
        with self.lock:
            row = self.db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
            return json.loads(row[0]) if row else default

    def set(self, key, value):
        with self.lock, self.db:
            self.db.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key, json.dumps(value)))

    def save_settings(self, data):
        if not isinstance(data, dict) or set(data) != {'idle_seconds'}:
            raise ValueError('Choose an idle timeout. Set the destination after login in each profile.')
        idle = data['idle_seconds']
        if type(idle) is not int or not 30 <= idle <= 7200:
            raise ValueError('Choose an idle timeout between 30 seconds and 2 hours.')
        self.set('idle_seconds', idle)
        self.audit('settings_changed')

    def touchpanel(self):
        return {**TOUCH_DEFAULTS, **self.get('touchpanel', {})}

    def save_touchpanel(self, data):
        if not isinstance(data, dict) or set(data) != {'touchpanel', 'idle_seconds'}:
            raise ValueError('Check your touchpanel settings.')
        validate_touchpanel(data['touchpanel'])
        if type(data['idle_seconds']) is not int or not 30 <= data['idle_seconds'] <= 7200:
            raise ValueError('Choose an idle timeout between 30 seconds and 2 hours.')
        with self.lock, self.db:
            self.db.executemany('INSERT OR REPLACE INTO settings VALUES (?,?)',
                                [(k, json.dumps(v)) for k, v in data.items()])
        self.audit('settings_changed', section='touchpanel')

    def set_favorite(self, profile, game, value):
        with self.lock, self.db:
            sql = ('INSERT OR IGNORE INTO panel_favorites VALUES (?,?)' if value else
                   'DELETE FROM panel_favorites WHERE profile=? AND game=?')
            self.db.execute(sql, (profile, game))

    def favorites(self, profile):
        with self.lock:
            return [r[0] for r in self.db.execute(
                'SELECT game FROM panel_favorites WHERE profile=? ORDER BY game', (profile,))]

    def recent(self, profile, allowed, limit=12):
        # Read real starts, including older sessions and PIN play-once launches.
        with self.lock:
            recent = []
            for row in self.db.execute("SELECT data FROM history WHERE event='game_started' ORDER BY id DESC"):
                item = json.loads(row[0])
                game = item.get('game')
                if item.get('profile') == profile and game in allowed and game not in recent:
                    recent.append(game)
                    if len(recent) == limit:
                        break
            return recent

    def audit(self, event, **data):
        with self.lock, self.db:
            self.db.execute("INSERT INTO history(time,event,data) VALUES (?,?,?)", (time.time(), event, json.dumps(data)))

    def profile(self, identity):
        with self.lock:
            row = self.db.execute("SELECT * FROM profiles WHERE id=?", (identity,)).fetchone()
            if not row:
                return None
            data = dict(row)
            data["games"] = [r[0] for r in self.db.execute("SELECT game FROM permissions WHERE profile=?", (identity,))]
            return data

    def profiles(self, private=False):
        with self.lock:
            result = [self.profile(r[0]) for r in self.db.execute("SELECT id FROM profiles ORDER BY all_games DESC,name")]
            for item in result:
                item["has_pin"] = bool(item["pin"])
                if private:
                    item['favorites'] = self.favorites(item['id'])
                else:
                    item.pop("pin")
            return result

    def save_profile(self, data):
        name = str(data.get("name", "")).strip()
        if not 1 <= len(name) <= 60:
            raise ValueError("Enter a profile name, up to 60 characters.")
        identity = data.get("id") or secrets.token_hex(12)
        old = self.profile(identity)
        if data.get("id") and not old:
            raise ValueError("Profile no longer exists.")
        destination = validate_login_destination(data.get('login_destination', old['login_destination'] if old else 'all_games'))
        all_games = bool(data.get("all_games"))
        enabled = bool(data.get("enabled", True))
        if identity == "admin" and (not enabled or not all_games):
            raise ValueError("The recovery Admin profile must stay enabled with all games.")
        pin = old["pin"] if old else ""
        if data.get("pin"):
            value = str(data["pin"])
            if not re.fullmatch(r"\d{6,12}", value, re.ASCII):
                raise ValueError("Use a PIN of 6–12 digits.")
            pin = hash_secret(value)
        games = data.get("games", [])
        if not isinstance(games, list) or len(games) > 30000 or any(not re.fullmatch(r"[a-f0-9]{32}", str(g)) for g in games):
            raise ValueError("Invalid game selection.")
        with self.lock, self.db:
            self.db.execute("INSERT INTO profiles(id,name,all_games,enabled,pin,login_destination) VALUES (?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name,all_games=excluded.all_games,enabled=excluded.enabled,pin=excluded.pin,login_destination=excluded.login_destination",
                            (identity, name, all_games, enabled, pin, destination))
            self.db.execute("DELETE FROM permissions WHERE profile=?", (identity,))
            self.db.executemany("INSERT INTO permissions VALUES (?,?)", [(identity,g) for g in set(games)])
            if identity == "admin" and data.get("pin"):
                self.set("recovery_verified", False)
        self.audit("profile_saved", profile=identity)
        return identity

    def card(self, uid):
        with self.lock:
            row = self.db.execute("SELECT * FROM cards WHERE uid=?", (uid,)).fetchone()
            return dict(row) if row else None

    def cards(self):
        with self.lock:
            return [dict(r) for r in self.db.execute("SELECT * FROM cards ORDER BY label")]

    def save_card(self, data, uid=None):
        with self.lock:
            old = self.db.execute("SELECT * FROM cards WHERE id=?", (data.get("id", ""),)).fetchone()
        if old:
            uid = old["uid"]
        if not uid or not re.fullmatch(r"[0-9A-F]{8,20}", uid):
            raise ValueError("Scan a card to enroll it.")
        label, kind, target = str(data.get("label", "")).strip(), data.get("kind"), data.get("target")
        if not 1 <= len(label) <= 80 or kind not in ("profile", "game"):
            raise ValueError("Give the card a name and choose its type.")
        if (kind == "profile" and not self.profile(target)) or (kind == "game" and target not in self.catalog()):
            raise ValueError("Choose an existing profile or installed game.")
        duplicate = self.card(uid)
        if duplicate and (not old or duplicate["id"] != old["id"]):
            raise ValueError("This card is already enrolled. Edit its existing entry to reassign it.")
        identity = old["id"] if old else secrets.token_hex(12)
        with self.lock, self.db:
            self.db.execute("INSERT INTO cards VALUES (?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET label=excluded.label,kind=excluded.kind,target=excluded.target,enabled=excluded.enabled",
                            (identity, uid, label, kind, target, bool(data.get("enabled", True))))
        self.audit("card_saved", card=identity)
        return identity

    def update_catalog(self, games):
        with self.lock, self.db:
            self.db.execute("UPDATE games SET present=0")
            self.db.executemany("INSERT INTO games VALUES (?,?,1) ON CONFLICT(id) DO UPDATE SET data=excluded.data,present=1",
                                [(g["id"], json.dumps(g)) for g in games])
            self.catalog_revision += 1

    def catalog(self, include_missing=False):
        with self.lock:
            query = "SELECT * FROM games" + ("" if include_missing else " WHERE present=1")
            return {r["id"]: {**json.loads(r["data"]), "present": bool(r["present"])} for r in self.db.execute(query)}

    def history(self, limit=200):
        with self.lock:
            return [{**dict(r), "data": json.loads(r["data"])} for r in self.db.execute(
                "SELECT * FROM history ORDER BY id DESC LIMIT ?", (limit,))]

    def backup(self):
        with self.lock:
            profiles = self.profiles(private=True)
            return {"schema": 1, "profiles": profiles, "cards": self.cards(),
                    "touchpanel": self.touchpanel(),
                    "idle_seconds": self.get("idle_seconds"), "created": time.time()}

    def restore(self, data):
        # Validate the entire document before touching the current database.
        if not isinstance(data, dict) or data.get("schema") != 1:
            raise ValueError("This is not an Arcade Access backup.")
        profiles, cards = data.get("profiles"), data.get("cards")
        if not isinstance(profiles, list) or not isinstance(cards, list) or not 1 <= len(profiles) <= 100 or len(cards) > 10000:
            raise ValueError("Invalid backup size.")
        legacy_destination = validate_login_destination(data.get('login_destination', 'all_games'))
        ids, uids, cardids, destinations = set(), set(), set(), {}
        for p in profiles:
            if not isinstance(p, dict) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,48}", str(p.get("id", ""))) or p["id"] in ids:
                raise ValueError("Invalid profile identity in backup.")
            ids.add(p["id"])
            if not isinstance(p.get("name"), str) or not 1 <= len(p["name"]) <= 60:
                raise ValueError("Invalid profile name in backup.")
            if any(type(p.get(k)) not in (bool,int) or p[k] not in (0,1) for k in ('enabled','all_games')):
                raise ValueError("Invalid profile flags in backup.")
            if not isinstance(p.get('pin'),str) or (p['pin'] and not re.fullmatch(r"scrypt\$[a-f0-9]{32}\$[a-f0-9]{128}", p["pin"])):
                raise ValueError("Invalid PIN hash in backup.")
            if not isinstance(p.get("games"), list) or len(p["games"]) > 30000 or any(not re.fullmatch(r"[a-f0-9]{32}", str(g)) for g in p["games"]):
                raise ValueError("Invalid allowlist in backup.")
            favorites = p.get('favorites', [])
            if (not isinstance(favorites, list) or len(favorites) > 30000 or
                    any(not isinstance(g, str) or not re.fullmatch('[a-f0-9]{32}', g) for g in favorites)):
                raise ValueError('Invalid favorites in backup.')
            destinations[p['id']] = validate_login_destination(p.get('login_destination', legacy_destination))
        admin = next((p for p in profiles if p["id"] == "admin"), {})
        if not admin.get("enabled") or not admin.get("all_games") or not admin.get("pin"):
            raise ValueError("Backup must contain an enabled Admin profile with a recovery PIN.")
        for c in cards:
            if not isinstance(c, dict) or not re.fullmatch(r"[a-f0-9]{24}", str(c.get("id", ""))) or c["id"] in cardids:
                raise ValueError("Invalid card identity in backup.")
            cardids.add(c["id"])
            if type(c.get('enabled')) not in (bool,int) or c['enabled'] not in (0,1):
                raise ValueError("Invalid card flag in backup.")
            if not re.fullmatch(r"[A-F0-9]{8,20}", str(c.get("uid", ""))) or c["uid"] in uids:
                raise ValueError("Invalid or duplicate card in backup.")
            uids.add(c["uid"])
            if not isinstance(c.get("label"), str) or not 1 <= len(c["label"]) <= 80:
                raise ValueError("Invalid card name in backup.")
            if c.get("kind") == "profile":
                if c.get("target") not in ids:
                    raise ValueError("Card references a missing profile.")
            elif c.get("kind") != "game" or not re.fullmatch(r"[a-f0-9]{32}", str(c.get("target", ""))):
                raise ValueError("Invalid game card in backup.")
        panel = data.get('touchpanel', self.touchpanel())
        # Only complete earlier schemas receive the new defaults.
        previous = TOUCH_CHOICES.keys() - DAY_CHOICES.keys()
        before_seasons = TOUCH_CHOICES.keys() - SEASON_CHOICES.keys()
        if isinstance(panel, dict) and panel.keys() in (before_seasons, previous, previous - TOUR_CHOICES.keys()):
            panel = {**TOUCH_DEFAULTS, **panel}
        validate_touchpanel(panel)
        idle = data.get("idle_seconds")
        if type(idle) is not int or not 30 <= idle <= 7200:
            raise ValueError("Invalid idle timeout in backup.")
        with self.lock, self.db:
            self.db.execute("DELETE FROM permissions")
            self.db.execute("DELETE FROM profiles")
            self.db.execute("DELETE FROM cards")
            for p in profiles:
                self.db.execute("INSERT INTO profiles(id,name,all_games,enabled,pin,login_destination) VALUES (?,?,?,?,?,?)",
                                (p["id"],p["name"],bool(p["all_games"]),bool(p["enabled"]),p.get("pin", ""),destinations[p['id']]))
                self.db.executemany("INSERT INTO permissions VALUES (?,?)", [(p["id"],g) for g in set(p["games"])])
                self.db.executemany("INSERT INTO panel_favorites VALUES (?,?)", [(p["id"], g) for g in set(p.get('favorites', []))])
            for c in cards:
                self.db.execute("INSERT INTO cards VALUES (?,?,?,?,?,?)", (c["id"],c["uid"],c["label"],c["kind"],c["target"],bool(c["enabled"])))
            self.db.execute("INSERT OR REPLACE INTO settings VALUES ('idle_seconds',?)", (json.dumps(idle),))
            self.db.execute("INSERT OR REPLACE INTO settings VALUES ('touchpanel',?)", (json.dumps(panel),))
            self.db.execute("INSERT OR REPLACE INTO settings VALUES ('recovery_verified','false')")
        self.audit("backup_restored")
