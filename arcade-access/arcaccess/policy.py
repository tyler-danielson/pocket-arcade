import hashlib
from datetime import datetime
import secrets
import threading
import time
from .common import RateLimit, check_secret
from .controller_status import public_status, unavailable
from .game_library import is_library_game


class Policy:
    """Ephemeral authorization. A restart always creates a new, locked epoch."""
    def __init__(self, store, clock=time.monotonic, local_time=datetime.now):
        self.store, self.clock = store, clock
        self.local_time = local_time
        self.daily_revision = None
        self.daily_ids = ()
        self.lock = threading.RLock()
        self.epoch = secrets.token_hex(16)
        self.revision = 0
        self.context = None
        self.pending = None
        self.selection = None
        self.enrollment = None
        self.reader = {"ready": False, "message": "Reader has not connected yet", "sample_verified": False}
        self.connected = False
        self.agent = {}
        self.agent_reported_at = None
        self.playing = None
        self.usage = None
        self.last_activity = clock()
        self.message = "Scan a card or enter your PIN."
        self.collection_revision = 0
        self.launch = None
        self.library_start_until = 0
        self.download_notice = None
        self.card_target = None
        self.closing = None
        self.grant = None
        self.login_destination = 'all_games'
        self.pin_limit = RateLimit(clock=clock)

    def enabled(self):
        return bool(self.store.get("enforcement"))

    def _change(self, context, message="Ready to play"):
        self.card_target = None
        self.download_notice = None
        self.library_start_until = 0
        self.context = context
        self.grant = secrets.token_hex(16) if context else None
        # Keep the active grant's destination stable until the next unlock.
        profile = self.store.profile(context['target']) if context and context['kind'] == 'profile' else None
        self.login_destination = profile['login_destination'] if profile else 'all_games'
        self.revision += 1
        self.last_activity = self.clock()
        self.message = message
        self.pending = None
        self.selection = None
        self.launch = None
        if context and context["kind"] == "game":
            self.launch = {"game": context["target"], "revision": self.revision, "sent": False, "time": self.clock()}
        self.store.audit("unlocked" if context else "locked", context=context, reason=message)

    def allowed(self):
        if not self.context:
            return []
        catalog = self.store.catalog()
        if self.context["kind"] == "game":
            target = self.context["target"]
            actor = self.context.get("profile")
            if actor and target not in self._profile_games(self.store.profile(actor), catalog):
                return []
            return [target] if target in catalog else []
        profile = self.store.profile(self.context["target"])
        if not profile or not profile["enabled"]:
            return []
        return sorted(catalog if profile["all_games"] else set(profile["games"]) & catalog.keys())

    def is_admin(self):
        p = self.store.profile(self.context["target"]) if self.context and self.context["kind"] == "profile" else None
        return bool(p and p["enabled"] and p["all_games"])

    def _queue_confirmation(self, context):
        game = self.playing or {}
        self.pending = {"token": secrets.token_hex(16), "expires": self.clock()+60,
                        "context": context, "revision": self.revision,
                        "game_session": game.get("session"),
                        "game_identity": game.get("identity", game.get("session")),
                        "playing": bool(self.playing), "game_name": game.get("name"),
                        "action": "switch" if context else "lock",
                        "name": context["name"] if context else "Lock arcade"}
        self.message = "Confirm on the touchscreen to close the game." if self.playing else "Confirm on the touchscreen to lock the arcade."

    def request_lock(self):
        with self.lock:
            if not self.enabled():
                raise ValueError("Locking is off. Enable access control in Arcade Companion settings first.")
            if not self.connected:
                raise ValueError("The arcade is offline. Reconnect before locking.")
            if self.closing:
                raise ValueError("Waiting for the current game to close.")
            if not self.context and not self.playing:
                raise ValueError("The arcade is already locked.")
            self._queue_confirmation(None)

    def request(self, context):
        with self.lock:
            if not self.enabled():
                self.message = "Setup mode: configure profiles and PINs in the admin panel."
                return
            if not self.connected:
                raise ValueError("The arcade is offline. Reconnect before unlocking.")
            if self.closing:
                raise ValueError("Waiting for the current game to close.")
            if context == self.context and context:
                self.last_activity = self.clock()
                self.message = "Already unlocked for " + context["name"]
                return
            if self.playing:
                self._queue_confirmation(context)
                return
            self._change(context, "Ready to play" if context else "Arcade locked")

    def unlock_pin(self, profile_id, pin):
        with self.lock:
            self.pin_limit.attempt("pin")
            profile = self.store.profile(profile_id)
            if not profile or not profile["enabled"] or not check_secret(pin, profile["pin"]):
                self.store.audit("pin_rejected")
                raise ValueError("That PIN did not match.")
            self.request({"kind": "profile", "target": profile_id, "name": profile["name"], "card": None})

    def _profile_games(self, profile, catalog=None):
        if not profile or not profile["enabled"]:
            return set()
        catalog = self.store.catalog() if catalog is None else catalog
        return set(catalog) if profile["all_games"] else set(profile["games"]) & catalog.keys()

    def _library_catalog(self):
        return {gid: game for gid, game in self.store.catalog().items() if is_library_game(game)}

    def library_access(self):
        """Describe the panel state without exposing card data or granting access."""
        with self.lock:
            now = self.clock()
            if not self.connected or self.agent_reported_at is None or now - self.agent_reported_at > 5:
                status = "offline"
            elif not self.enabled():
                status = "setup"
            elif self.playing or self.closing:
                status = "playing"
            elif self.pending or self.selection:
                status = "choosing"
            elif self.launch or now < self.library_start_until:
                status = "starting"
            elif not self.context:
                status = "locked"
            elif self.context["kind"] != "profile" or self.agent.get("applied") != [self.epoch, self.revision]:
                status = "updating"
            else:
                status = "ready"
            # A stale screen must not launch under a different player's grant.
            version = hashlib.sha256(f"{self.epoch}:{self.revision}".encode()).hexdigest()[:24]
            result = {"version": version, "status": status, "collection": self.collection_revision}
            target = self.card_target
            if target and now < min(target["expires"], target.get("denied_until", 0)):
                result["cardDeclined"] = target["game"]
            return result

    def set_card_target(self, session, action, key, game=None, version=None):
        """Keep only the most recently opened game on the shared reader, never a grant."""
        with self.lock:
            if not isinstance(key, str) or len(key) != 32 or any(c not in "0123456789abcdef" for c in key):
                raise ValueError("Invalid panel selection.")
            target = self.card_target
            owns = target and target["session"] == session and target["key"] == key
            if action == "clear":
                if owns:
                    self.card_target = None
                return False
            if action not in ("select", "renew"):
                raise ValueError("Invalid panel action.")
            access = self.library_access()
            if version != access["version"] or access["status"] not in ("locked", "ready"):
                return False
            if action == "select":
                if not isinstance(game, str) or game not in self._library_catalog():
                    raise ValueError("Choose an installed game.")
                self.card_target = {"session": session, "key": key, "game": game}
                self.activity()
            elif not owns or target["game"] != game:
                # A delayed heartbeat cannot bring back a dismissed or replaced game.
                return False
            self.card_target["expires"] = self.clock() + 6
            return True

    def set_favorite(self, game, version, value):
        with self.lock:
            access = self.library_access()
            if access['status'] != 'ready' or version != access['version']:
                raise ValueError('Sign in to your player profile and try again.')
            if (type(value) is not bool or not isinstance(game, str) or
                    game not in self._library_catalog() or game not in self.allowed()):
                raise ValueError('Choose an available game for this player.')
            self.store.set_favorite(self.context['target'], game, value)
            self.collection_revision += 1
            self.activity()
            return {'favorite': value, 'collection': self.collection_revision}

    def media_allowed(self, identity):
        """Recheck access as the Pi forwards each piece of an uploaded file."""
        with self.lock:
            access = self.library_access()
            if access['status'] == 'playing':
                if self.closing or self.pending or self.playing.get('game') != identity:
                    return False
            elif access['status'] != 'ready':
                return False
            return identity in self.allowed()

    def library(self):
        with self.lock:
            access = self.library_access()
            catalog = self._library_catalog()
            allowed = set(self.allowed()) & catalog.keys() if self.enabled() else set()
            # An individual game grant never reveals the owning profile's collections.
            personal = access['status'] == 'ready'
            favorites, recent = set(), []
            if personal:
                profile = self.context['target']
                favorites = set(self.store.favorites(profile)) & allowed
                recent = self.store.recent(profile, allowed)
            show_all = not personal or self.store.touchpanel()['show_locked']
            games = [{"id": gid, "name": game["name"], "system": game["system"],
                      "systemName": game.get("system_name") or game["system"],
                      "rom": game.get("relative", ""), "age": game.get("age_label"),
                      "cover": bool(game.get("cover_url")), "allowed": gid in allowed,
                      "previewVideo": bool(gid in allowed and access["status"] == "ready" and
                                           "video" in game.get("edited", []) and
                                           game.get("scraped", {}).get("media", {}).get("video")),
                      "favorite": gid in favorites}
                     for gid, game in catalog.items() if show_all or gid in allowed]
            return {"access": access, "games": games, "recent": recent}

    def panel_idle(self):
        # Repeated heartbeats, map redraws and the idle slideshow aren't user input.
        elapsed = self.clock() - self.last_activity
        return max(0, int(min(elapsed, self.agent.get('input_idle', elapsed))))

    def launch_from_library(self, game, version, launch):
        # Serialize with card and PIN changes through the agent's acknowledgement.
        with self.lock:
            access = self.library_access()
            if version != access["version"]:
                raise ValueError("Player or library changed. Check your selection and try again.")
            if access["status"] != "ready":
                raise ValueError("Wait for an active player and an idle arcade.")
            if not isinstance(game, str) or game not in self.allowed():
                raise ValueError("This game is unavailable for this player.")
            self.activity()
            launch(game)
            # A successful request precedes the first playing report from Batocera.
            self.library_start_until = self.clock() + 15

    def _pin_profile(self, pin):
        self.pin_limit.attempt("pin")
        matches = []
        if isinstance(pin, str) and 6 <= len(pin) <= 12 and pin.isascii() and pin.isdigit():
            matches = [p for p in self.store.profiles(private=True)
                       if p["enabled"] and p["pin"] and check_secret(pin, p["pin"])]
        if len(matches) != 1:
            self.store.audit("pin_rejected")
            if matches:
                raise ValueError("That PIN matches multiple profiles. Ask an admin to assign unique PINs.")
            raise ValueError("That PIN did not match.")
        return matches[0]

    def _game_context(self, profile, game, card=None):
        catalog = self.store.catalog()
        if not isinstance(game, str) or game not in self._profile_games(profile, catalog):
            raise ValueError("That game is not available for this card." if card else
                             "That game is not available for this PIN.")
        return {"kind": "game", "target": game, "name": catalog[game]["name"],
                "card": card, "profile": profile["id"]}

    def launch_with_pin(self, game, version, pin):
        """Authorize just the selected game, without opening a shared chooser."""
        with self.lock:
            access = self.library_access()
            if version != access["version"] or access["status"] != "locked":
                raise ValueError("Arcade access changed. Go back and check the game again.")
            profile = self._pin_profile(pin)
            # The single-game worker waits for the cabinet to acknowledge this grant.
            self._change(self._game_context(profile, game))

    def begin_pin_selection(self, pin):
        """Authenticate a chooser, without granting the arcade any games yet."""
        with self.lock:
            if not self.enabled():
                raise ValueError("Enable access control before using a PIN.")
            if not self.connected:
                raise ValueError("The arcade is offline. Reconnect before unlocking.")
            if self.context or self.playing or self.closing:
                raise ValueError("Lock the arcade before choosing a new player or game.")
            self.selection = None
            profile = self._pin_profile(pin)
            self.card_target = None
            self.selection = {"token": secrets.token_hex(24), "expires": self.clock()+120,
                              "revision": self.revision, "profile": profile["id"], "pin_hash": profile["pin"]}
            self.last_activity = self.clock()
            self.message = "Choose who is playing or choose a game."
            return self._selection_state()

    def _selection_profile(self):
        selection = self.selection
        if (not selection or selection["expires"] <= self.clock() or selection["revision"] != self.revision
                or not self.enabled() or not self.connected or self.context or self.playing or self.closing):
            self.selection = None
            return None
        profile = self.store.profile(selection["profile"])
        if not profile or not profile["enabled"] or profile["pin"] != selection["pin_hash"]:
            self.selection = None
            return None
        return profile

    def _selection_state(self):
        profile = self._selection_profile()
        if not profile:
            return None
        catalog = self._library_catalog()
        choices = self.store.profiles() if profile["id"] == "admin" else [profile]
        profiles = [{"id": p["id"], "name": p["name"], "game_count": len(self._profile_games(p, catalog))}
                    for p in choices if p["enabled"]]
        games = []
        for identity in self._profile_games(profile, catalog):
            game = catalog[identity]
            cover = game.get("cover_url", "")
            games.append({"id": identity, "name": game["name"], "system": game["system"],
                          "system_name": game.get("system_name", game["system"]),
                          "cover_url": cover.replace('/api/admin/cover/', '/api/panel/cover/', 1)
                          if cover.startswith('/api/admin/cover/') else ''})
        games.sort(key=lambda game: (game["name"].casefold(), game["system"], game["id"]))
        return {"token": self.selection["token"], "profile_name": profile["name"],
                "is_admin": profile["id"] == "admin", "profiles": profiles, "games": games}

    def _validate_selection(self, token):
        profile = self._selection_profile()
        if (not profile or not isinstance(token, str) or not token.isascii()
                or not secrets.compare_digest(token, self.selection["token"])):
            raise ValueError("That selection expired. Enter your PIN again.")
        return profile

    def select_choice(self, token, kind, target):
        with self.lock:
            profile = self._validate_selection(token)
            if not isinstance(target, str):
                raise ValueError("Choose an available profile or game.")
            if kind == "profile":
                selected = self.store.profile(target)
                if (not selected or not selected["enabled"]
                        or (profile["id"] != "admin" and target != profile["id"])):
                    raise ValueError("That profile is not available for this PIN.")
                context = {"kind": "profile", "target": target, "name": selected["name"], "card": None}
            elif kind == "game":
                context = self._game_context(profile, target)
            else:
                raise ValueError("Choose a profile or a game.")
            self._change(context)

    def cancel_selection(self, token):
        with self.lock:
            self._validate_selection(token)
            self.selection = None
            self.message = "Arcade locked. Scan a card or enter your PIN."

    def selection_game_allowed(self, identity):
        with self.lock:
            profile = self._selection_profile()
            return bool(profile and isinstance(identity, str) and identity in self._profile_games(profile))

    def _scan_target(self, physical, session):
        target = self.card_target
        # Even if the tablet's clear request is delayed, a previous detail
        # screen must not direct an NFC tap while idle artwork is being shown.
        if target:
            timeout = self.store.touchpanel()['attract_seconds']
            if timeout and self.panel_idle() >= timeout:
                self.card_target = None
                return None
        if target and self.clock() < target["expires"] and (physical or target["session"] == session):
            return target
        return None

    def _decline_target(self, target, message):
        target["denied_until"] = self.clock() + 5
        self.message = message
        self.store.audit("card_rejected", game=target["game"])
        return False

    def scan(self, uid, *, physical=True, session=None):
        with self.lock:
            if physical:
                self.reader["sample_verified"] = True
                self.reader["last_scan"] = time.time()
            if self.enrollment and self.enrollment["expires"] > self.clock():
                if not physical:
                    return False
                # A scan reserved for enrollment must never launch a game.
                self.enrollment["uid"] = uid
                self.message = "Card scanned. Finish enrollment in the admin panel."
                return
            card = self.store.card(uid)
            target = self._scan_target(physical, session)
            if not card or not card["enabled"]:
                self.message = "Card not recognized or disabled. Use your PIN or ask an admin."
                if target:
                    return self._decline_target(target, self.message)
                self.store.audit("card_rejected")
                return
            if target:
                if self.library_access()["status"] not in ("locked", "ready"):
                    return self._decline_target(target, "Wait for the arcade to be ready.")
                if card["kind"] == "profile":
                    try:
                        context = self._game_context(self.store.profile(card["target"]), target["game"], card["id"])
                    except ValueError as error:
                        return self._decline_target(target, str(error))
                    self._change(context)
                    return True
                if card["target"] != target["game"] or card["target"] not in self.store.catalog():
                    return self._decline_target(target, "That game is not available for this card.")
                # A matching dedicated game card already has the right one-game behavior.
            if self.launch and self.context.get("card") == card["id"]:
                return True  # A second tap cannot convert a one-game grant to a player session.
            if card["kind"] == "profile":
                p = self.store.profile(card["target"])
                if not p or not p["enabled"]:
                    self.message = "This profile is disabled."
                    return
                name = p["name"]
            else:
                game = self.store.catalog().get(card["target"])
                if not game:
                    self.message = "This game is missing. Ask an admin to reassign the card."
                    return
                name = game["name"]
            try:
                self.request({"kind": card["kind"], "target": card["target"], "name": name, "card": card["id"]})
                return True
            except ValueError as e:
                self.message = str(e)

    def begin_enrollment(self):
        with self.lock:
            self.enrollment = {"token": secrets.token_hex(16), "expires": self.clock()+60, "uid": None}
            return self.enrollment.copy()

    def enrolled_uid(self, token):
        with self.lock:
            e = self.enrollment
            if not e or e["expires"] < self.clock() or not secrets.compare_digest(str(token), e["token"]) or not e["uid"]:
                raise ValueError("Enrollment expired or no card was scanned. Start enrollment again.")
            return e["uid"]

    def confirmation(self, token, cancel=False):
        with self.lock:
            p = self.pending
            if not p or p["expires"] < self.clock() or p["revision"] != self.revision or not secrets.compare_digest(str(token),p["token"]):
                self.pending = None
                raise ValueError("That confirmation expired. Scan or tap again.")
            self.pending = None
            if cancel:
                self.message = "Continuing current game" if self.playing else "Lock canceled"
                return None
            game = self.playing or {}
            if (p["playing"] != bool(self.playing) or p["game_session"] != game.get("session")
                    or p["game_identity"] != game.get("identity", game.get("session"))):
                raise ValueError("The running game changed. Scan or tap again.")
            if not self.playing:
                self._change(None, "Arcade locked")
                return None
            self.closing = {**p, "time": self.clock()}
            return p["game_session"]

    def close_failed(self, message):
        with self.lock:
            self.closing = None
            self.revision += 1
            self.message = message

    def activity(self):
        with self.lock:
            self.last_activity = self.clock()

    def refresh_policy(self):
        with self.lock:
            # Any pending confirmation is invalidated by a permission/card edit.
            self.selection = None
            self.card_target = None
            if self.context:
                c = self.context
                card = next((x for x in self.store.cards() if x["id"] == c.get("card")), None)
                p = self.store.profile(c["target"]) if c["kind"] == "profile" else None
                # A profile card may have authorized only one game.
                binding = ("profile", c["profile"]) if c.get("profile") else (c["kind"], c["target"])
                valid = (not c.get("card") or (card and card["enabled"] and (card["kind"], card["target"]) == binding))
                valid = valid and ((p and p["enabled"]) if c["kind"] == "profile" else c["target"] in self.store.catalog())
                if valid and c["kind"] == "game" and c.get("profile"):
                    valid = c["target"] in self._profile_games(self.store.profile(c["profile"]))
                if not valid:
                    self._change(None, "Access changed by admin; current game may finish")
                    return
            self.revision += 1
            self.pending = None

    def report(self, agent=None):
        with self.lock:
            if agent is None:
                if self.connected:
                    self._change(None, "Connection lost. Current game may finish; unlock again after reconnecting.")
                self.connected = False
                return
            self.connected, self.agent = True, agent
            now = self.clock()
            self.agent_reported_at = now
            current = agent.get("playing")
            transfer = agent.get("download")
            self.download_notice = None
            if transfer and not current:
                if transfer["policy"] == [self.epoch, self.revision]:
                    if transfer.get("error"):
                        self.library_start_until = 0
                        if self.launch and self.launch["game"] == transfer["game"]:
                            self._change(None, transfer["error"])
                    else:
                        # A verified download can outlast both the usual launch
                        # timeout and a profile's idle timeout. Keep checking the
                        # same grant on every heartbeat without issuing a new one.
                        self.last_activity = now
                        self.library_start_until = now + 15
                        if self.launch and self.launch["game"] == transfer["game"]:
                            self.launch["time"] = now
                        self.download_notice = {"message":transfer["message"]}
                if transfer.get("error") and (not self.context or transfer["policy"] == [self.epoch, self.revision]):
                    self.download_notice = {"error":transfer["error"]}
            if current and (not self.playing or current.get("identity", current.get("session")) != self.playing.get("identity", self.playing.get("session"))):
                if self.usage:
                    self.store.audit("game_ended", **self.usage, seconds=round(now-self.usage["started_monotonic"]))
                self.usage = {"game": current.get("game"), "name": current.get("name"),
                              "profile": (self.context["target"] if self.context["kind"] == "profile"
                                          else self.context.get("profile")) if self.context else None,
                              "card": self.context.get("card") if self.context else None, "started_monotonic": now}
                self.store.audit("game_started", **self.usage)
                self.collection_revision += 1
            if self.playing and not current:
                if self.usage:
                    self.store.audit("game_ended", **self.usage, seconds=round(now-self.usage["started_monotonic"]))
                    self.usage = None
                if self.closing:
                    target = self.closing["context"]
                    self.closing = None
                    self._change(target, "Ready to play" if target else "Arcade locked")
                elif self.context and self.context["kind"] == "game":
                    self._change(None, "Game finished. Scan a card to play again.")
                self.last_activity = now
            self.playing = current
            if current:
                self.card_target = None
                self.library_start_until = 0
            if self.pending and self.pending["expires"] <= now:
                self.pending = None
            self._selection_profile()
            if self.closing and now-self.closing["time"] > 30:
                self.close_failed("The game is still running. Use Arcade Menu and try again.")
            if self.launch and self.launch["sent"] and not current and now-self.launch["time"] > 120:
                self._change(None, "The game did not start. Ask an admin to check it, then scan again.")
            idle_age = min(now-self.last_activity, float(agent.get("input_idle", 0)))
            if self.context and not current and not self.launch and idle_age >= self.store.get("idle_seconds"):
                self._change(None, "Arcade locked after inactivity")

    def day_plan(self, now=None):
        """Use one local calendar on the Pi. Stable game IDs already have a shuffled hash order."""
        with self.lock:
            now = now or self.local_time()
            if self.daily_revision != self.store.catalog_revision:
                self.daily_revision = self.store.catalog_revision
                self.daily_ids = tuple(sorted(self._library_catalog()))
            ids = self.daily_ids
            return {'ids': ids, 'minute': now.hour * 60 + now.minute,
                    'rotation': ids[now.toordinal() % len(ids)] if ids else None}

    def daily_pick(self, panel, allowed, now):
        choice = panel['daily_game']
        if choice == 'off':
            return None
        plan = self.day_plan(now)
        ids = plan['ids']
        winner = choice if choice in ids else plan['rotation']
        if not self.context or winner in allowed:
            return winner
        # A restricted player gets their own rotation, even for a pinned game.
        available = sorted(set(allowed).intersection(ids))
        return available[now.toordinal() % len(available)] if available else None

    def sync(self):
        with self.lock:
            # This is a short-lived presentation hint. It never changes a grant,
            # advances the revision or resets either inactivity clock.
            panel = self.store.touchpanel()
            seconds = panel['attract_seconds']
            if (not seconds or self.panel_idle() < seconds or not self.store.get('admin_password')
                    or self.library_access()['status'] not in ('locked', 'ready')
                    or (self.download_notice or {}).get('message')):
                seconds = 0
            now, allowed = self.local_time(), self.allowed()
            tour = {key: panel[key] for key in ('tour_route', 'sight_ms', 'shop_ms', 'cabinet_ms',
                    'town_light', 'sunrise', 'sunset', 'town_season', 'town_weather', 'daily_every', 'daily_poster')}
            tour.update(local_date=now.date().isoformat(), minute=now.hour * 60 + now.minute,
                        daily_game=self.daily_pick(panel, allowed, now))
            return {"epoch": self.epoch, "revision": self.revision, "enabled": self.enabled(),
                    "context": self.context, "allowed": allowed, "admin": self.is_admin(),
                    "login_destination": self.login_destination,
                    "attract_seconds": seconds,
                    "tour_settings": tour,
                    "grant": self.grant, "closing": bool(self.closing)}

    def next_launch(self):
        with self.lock:
            l = self.launch
            if (l and not l["sent"] and self.connected and not self.playing
                    and self.agent.get("applied") == [self.epoch, self.revision]):
                l["sent"] = True
                l["time"] = self.clock()
                return l["game"]

    def state(self, *, public=False):
        with self.lock:
            setup = not self.store.get("admin_password")
            controllers = public_status(self.agent.get('controllers'))
            fresh = (self.connected and self.agent_reported_at is not None
                     and self.clock() - self.agent_reported_at <= 5)
            if not fresh:
                controllers = unavailable(controllers['total'])
            updating = self.enabled() and self.agent.get("applied") != [self.epoch,self.revision]
            guard = self.agent.get('input_guard')
            input_message = ('Release the sticks and buttons to continue.'
                             if fresh and updating and isinstance(guard, dict)
                             and guard.get('state') == 'releasing' else '')
            panel = self.store.touchpanel()
            if public:
                # Only send the eligible feature, even when an admin pinned a different title.
                panel['daily_game'] = self.daily_pick(panel, self.allowed(), self.local_time()) if fresh else None
            return {"setup": setup, "enabled": self.enabled(), "connected": self.connected,
                    "controllers": controllers, "library": self.library_access(),
                    "touchpanel": panel, "idle": self.panel_idle(),
                    "input_message": input_message, "download": self.download_notice if fresh else None,
                    "context": self.context, "playing": self.playing, "message": self.message,
                    "updating": updating,
                    "pending": {key: self.pending[key] for key in ("token", "name", "action", "playing", "game_name")} if self.pending else None,
                    "selection": self._selection_state(),
                    "closing": bool(self.closing), "reader": self.reader,
                    "profiles": [{"id":p["id"],"name":p["name"]} for p in self.store.profiles() if p["enabled"] and p["has_pin"]]}
