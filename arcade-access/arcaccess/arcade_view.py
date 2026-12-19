"""Loopback-only visual test frontend and signed Pi companion data.

No emulator launches or changes to access policy. Game visibility follows the
agent's current lease; stale browser telemetry expires after three seconds.
"""
import json
import math
import mimetypes
from pathlib import Path
import secrets
import threading
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from .common import atomic_json
from .game_library import is_library_game
from . import home_pads
from .game_metadata import display_image
from .town import FLOORS, LOCATIONS, travel_order, valid_room


CHOICES = {
    'marqueeSize': ('maximum', 'larger', 'large'),
    'marqueeScroll': (True, False),
    'marqueeSpeed': ('normal', 'slow', 'fast'),
    'screenArtwork': (True, False),
    'floorNames': (False, True),
    'floorOpacity': (.6, .3, .45, .75, 1),
    'defaultZoom': (1.65, .75, 1, 1.25, 1.5),
}


def clean_settings(data):
    if not isinstance(data, dict) or set(data) - CHOICES.keys():
        raise ValueError('Unknown display setting')
    for key, value in data.items():
        if not any(value == option and isinstance(value, bool) == isinstance(option, bool)
                   for option in CHOICES[key]):
            raise ValueError('Invalid display setting: ' + key)
    return data


def number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or abs(value) > 100000:
        raise ValueError('Invalid map coordinate')
    return round(value, 3)


def route_preview(raw, *, wander=False):
    """Limit optional drawing data independently of the travel command."""
    def point(pair):
        if not isinstance(pair, list) or len(pair) != 2:
            raise ValueError('Invalid route point')
        return [number(n) for n in pair]

    def line(items):
        if not isinstance(items, list) or not 1 <= len(items) <= 384:
            raise ValueError('Invalid route length')
        return [point(p) for p in items]

    if not isinstance(raw, dict) or raw.get('phase') not in ('walk', 'signal', 'wait', 'ride', 'arrive', 'pause'):
        return None
    try:
        route = {'phase': raw['phase'], 'path': line(raw['path'])}
        if wander:
            if 'origin' in raw:
                route['origin'] = point(raw['origin'])
            if isinstance(raw.get('site'), str) and raw['site'] in LOCATIONS:
                route['site'] = raw['site']
            if isinstance(raw.get('via'), str):
                route['via'] = raw['via'][:48]
        if 'after' in raw:
            route['after'] = line(raw['after'])
        if 'bus' in raw:
            bus = raw['bus']
            progress = number(bus['progress'])
            if not 0 <= progress <= 1:
                return None
            route['bus'] = {'from': point(bus['from']), 'to': point(bus['to']), 'progress': progress}
            if 'roads' in bus:
                route['bus']['roads'] = line(bus['roads'])
            if wander:
                for key in ('fromName', 'toName'):
                    if isinstance(bus.get(key), str):
                        route['bus'][key] = bus[key][:48]
        return route
    except (KeyError, ValueError, TypeError, OverflowError):
        return None


def dimensions(item):
    result = {key: number(item[key]) for key in ('x', 'y', 'w', 'h')}
    if result['w'] <= 0 or result['h'] <= 0:
        raise ValueError('Invalid map dimensions')
    return result


def rectangle(item):
    result = dimensions(item)
    color = str(item.get('color', '#44546c'))
    if len(color) != 7 or color[0] != '#' or any(c not in '0123456789abcdefABCDEF' for c in color[1:]):
        color = '#44546c'
    return {**result, 'color': color, 'name': str(item.get('name', ''))[:70], 'id': str(item.get('id', ''))[:80]}


def town_plan(plan):
    if (not isinstance(plan, dict) or len(plan.get('blocks', [])) > 48
            or len(plan.get('locations', [])) > len(LOCATIONS)):
        raise ValueError('Invalid town plan')
    locations = []
    seen = set()
    for obj in plan['locations']:
        item = rectangle(obj)
        if item['id'] not in LOCATIONS or item['id'] in seen:
            raise ValueError('Invalid location')
        seen.add(item['id'])
        locations.append({**item, 'entry': {k: number(obj['entry'][k]) for k in ('x', 'y')},
                          'description': str(obj['description'])[:160], 'district': str(obj['district'])[:48]})
    return {'blocks': [rectangle(b) for b in plan['blocks']], 'locations': locations}


STAIR_LINKS = {('1F', True): '2F', ('1F', False): 'B1', ('2F', False): '1F', ('B1', True): '1F'}


def floor_plans(plans):
    if not isinstance(plans, list) or len(plans) > len(FLOORS):
        raise ValueError('Invalid floor plans')
    result, seen, keys = [], set(), set()
    for plan in plans:
        area = plan['area']
        if (area not in FLOORS or area in seen or not 1 <= len(plan['rooms']) <= 257
                or len(plan['fixtures']) > 12000 or len(plan['stairs']) > 2):
            raise ValueError('Invalid floor')
        seen.add(area)
        building, code = FLOORS[area]
        rooms, fixtures, stairs = [], [], []
        for obj in plan['rooms']:
            key, count = obj['id'], obj.get('count')
            if (not valid_room(key) or not key.startswith(area + ':') or key in keys
                    or (count is not None and (type(count) is not int or not 0 <= count <= 10000))):
                raise ValueError('Invalid room')
            keys.add(key)
            rooms.append({**rectangle(obj), 'count': count, 'detail': str(obj.get('detail', ''))[:200]})
        for obj in plan['fixtures']:
            if obj['kind'] not in ('door', 'exit', 'corridor', 'cabinet', 'tv', 'furniture'):
                raise ValueError('Invalid fixture')
            fixtures.append({**dimensions(obj), 'kind': obj['kind']})
        for obj in plan['stairs']:
            if (type(obj['up']) is not bool or type(obj['steps']) is not int or not 1 <= obj['steps'] <= 32
                    or (code, obj['up']) not in STAIR_LINKS or obj['code'] != STAIR_LINKS[code, obj['up']]):
                raise ValueError('Invalid staircase')
            stairs.append({**dimensions(obj), 'up': obj['up'], 'steps': obj['steps'], 'code': obj['code']})
        result.append(dict(area=area, building=building, code=code, name=str(plan['name'])[:70],
                           rooms=rooms, fixtures=fixtures, stairs=stairs))
    return result


def has_room(layout, key):
    return any(room['id'] == key for floor in (layout or {}).get('plans', []) for room in floor['rooms'])


def at_destination(order, state):
    if 'roomId' in order:
        return state.get('roomId') == order['roomId']
    if 'location' in order:
        return state.get('location') == order['location']
    return state['nearby'] == order['game']


class ArcadeView:
    def __init__(self, agent, directory='/userdata/system/pocket-arcade', clock=time.monotonic):
        self.agent, self.directory, self.clock = agent, Path(directory), clock
        self.lock = threading.RLock()
        self.settings = {key: options[0] for key, options in CHOICES.items()}
        try:
            self.settings.update(clean_settings(json.loads((self.directory/'display.json').read_text())))
        except (OSError, ValueError, TypeError):
            pass
        self.state, self.updated, self.version = {}, -100, 0
        self.walk = None
        self.catalog_key, self.catalog_data = None, None
        self.inventory_source, self.inventory_version = None, 0

    def session(self):
        with self.agent.lock:
            a = self.agent
            desired = a.desired or {}
            consumed = ((desired.get('context') or {}).get('kind') == 'game'
                        and desired.get('grant') == getattr(a, 'consumed_grant', None))
            active = bool(desired and a.clock() < a.lease and not desired.get('closing')
                          and not consumed and a.applied == [desired['epoch'], desired['revision']]
                          and getattr(a, 'exit_barrier', None) != [desired['epoch'], desired['revision']])
            locked = bool(a.config.get('enabled')) and not (active and desired.get('allowed'))
            profile = (desired.get('context') or {}).get('name', '') if active else ''
            if self.inventory_source is not a.views.games:
                self.inventory_source = a.views.games
                self.inventory_version += 1
            signature = [desired.get('epoch'), desired.get('revision'), locked, bool(a.config.get('enabled')),
                         profile, self.inventory_version]
            transfer = a.download_status() if hasattr(a, 'download_status') else None
            seconds = desired.get('attract_seconds', 0)
            if (not active or type(seconds) is not int or seconds <= 0 or not a.config.get('enabled')
                    or a.playing or a.registered or a.transitioning or (transfer and not transfer.get('error'))
                    or a.clock() - getattr(a, 'last_input', 0) < seconds
                    or (desired.get('context') and (locked or desired['context'].get('kind') != 'profile'))):
                seconds = 0
            return {'locked': locked, 'signature': json.dumps(signature, separators=(',', ':')),
                    'tourSeconds': seconds,
                    'tourSettings': desired.get('tour_settings', {}) if active else {},
                    'download': (transfer.get('error') or transfer['message']) if transfer else None,
                    'playing': bool(a.playing or a.registered), 'profile': profile}

    def allowed(self, identity):
        with self.agent.lock:
            return (identity in self.agent.views.games and (not self.agent.config.get('enabled') or self.agent.permission(identity)))

    def catalog(self):
        with self.agent.lock:
            session = self.session()
            if session['signature'] != self.catalog_key:
                games, systems = [], {}
                if True:  # The public arcade floor can be browsed before signing in.
                    for identity, game in self.agent.views.games.items():
                        if not is_library_game(game):
                            continue
                        try:
                            entry = ET.fromstring(game.get('metadata') or '<game/>')
                        except ET.ParseError:
                            entry = ET.Element('game')
                        genre = entry.findtext('genre', '')
                        text = genre.lower()
                        group = ('platformers' if 'platform' in text else 'adventure' if any(s in text for s in ('adventure', 'role playing', 'rpg'))
                                 else 'simulation' if any(s in text for s in ('simulation', 'strategy', 'puzzle'))
                                 else 'action' if any(s in text for s in ('action', 'shoot', 'fight', 'sport', 'racing')) else 'classics')
                        games.append({'id': identity, 'name': game['name'], 'shortName': game['name'], 'systemId': game['system'],
                                      'genreId': group, 'genre': genre, 'year': entry.findtext('releasedate', '')[:4],
                                      'players': entry.findtext('players', ''), 'description': entry.findtext('desc', '')[:8000],
                                      'art': '/api/art/' + identity + art_version(game), 'unlocked': not session['locked'] and
                                      (not self.agent.config.get('enabled') or identity in self.agent.desired['allowed'])})
                        systems[game['system']] = {'id': game['system'], 'name': game['system_name'],
                                                  'color': '#75e9e0', 'cabinetStyle': ['arcade', 'snes', 'steam'][len(systems) % 3]}
                self.catalog_key = session['signature']
                self.catalog_data = {'games': games, 'systems': list(systems.values())}
            return {'ok': True, 'cabinetPads': home_pads.CLIENT.is_file(), **session, 'catalog': self.catalog_data, **self.preferences()}

    def preferences(self, data=None):
        with self.lock:
            if data is not None:
                updated = {**self.settings, **clean_settings(data)}
                atomic_json(self.directory/'display.json', updated)
                self.settings = updated
                self.version += 1
            return {'ok': True, 'settings': dict(self.settings), 'version': self.version}

    def request_walk(self, data):
        """Walk to a cabinet or travel to a destination on the current maps."""
        if set(data) == {'cancel'} and isinstance(data['cancel'], str):
            with self.lock:
                if self.walk and data['cancel'] == self.walk['id']:
                    self.walk = None
            return {'ok': True}
        identity = data.get('game')
        with self.agent.lock:
            game = self.agent.views.games.get(identity) if isinstance(identity, str) else None
            if 'location' in data or 'roomId' in data:
                target = travel_order(data)
            elif set(data) == {'game'} and game and is_library_game(game):
                target = {'game': identity}
            else:
                raise ValueError('Choose an installed game.')
            if self.agent.playing or self.agent.registered:
                raise ValueError('Return to the arcade floor first.')
            with self.lock:
                if self.clock() - self.updated > 3 or not self.state.get('layout') or not self.state.get('walkable'):
                    raise ValueError('Waiting for the arcade floor. Try again in a moment.')
                if 'roomId' in target and not has_room(self.state['layout'], target['roomId']):
                    raise ValueError('Choose a room on the current floor map.')
                if 'location' in target:
                    locations = self.state['layout'].get('town', {}).get('locations', [])
                    if not any(item['id'] == target['location'] for item in locations):
                        raise ValueError('Wait for the town map to update.')
                self.walk = {'id': secrets.token_hex(12), **target, 'status': 'pending'}
                return {'ok': True, 'walk': dict(self.walk)}

    def tour_state(self, data):
        """Match a floor's passive destination to the current lease and inventory."""
        with self.agent.lock:
            session = self.session()
            if not session['tourSeconds'] or data.get('signature') != session['signature']:
                return 0, None
            identity = data['tour']
            if identity is None:
                return session['tourSeconds'], None
            if isinstance(identity, dict):
                location = identity.get('location')
                if (set(identity) == {'location'} and isinstance(location, str)
                        and location in LOCATIONS and location != 'arcade'):
                    return session['tourSeconds'], {'location': location}
                return 0, None
            game = self.agent.views.games.get(identity) if isinstance(identity, str) else None
            if not game or not is_library_game(game) or (not session['locked'] and not self.allowed(identity)):
                return 0, None
            return session['tourSeconds'], identity

    def update(self, data):
        # Never trust a browser-supplied title, artwork URL, or ROM path.
        if not isinstance(data, dict):
            raise ValueError('Invalid map')
        state = {'player': {key: number(data['player'][key]) for key in ('x', 'y')},
                 'room': str(data.get('room', 'Concourse'))[:70], 'nearby': data.get('nearby')}
        if state['nearby'] is not None and not isinstance(state['nearby'], str):
            raise ValueError('Invalid cabinet')
        if data.get('player2') is not None:
            state['player2'] = {key: number(data['player2'][key]) for key in ('x', 'y')}
        if 'area' in data:
            state['area'] = str(data['area'])[:32]
            location = data.get('location')
            state['location'] = location if isinstance(location, str) and location in LOCATIONS else None
        layout = data.get('layout')
        if layout is not None:
            if not isinstance(layout, dict) or len(layout.get('rooms', [])) > 256 or len(layout.get('floors', [])) > 512 or len(layout.get('cabinets', [])) > 10000:
                raise ValueError('Map is too large')
            state['layout'] = {'rooms': [rectangle(r) for r in layout['rooms']], 'floors': [rectangle(r) for r in layout['floors']],
                               'cabinets': [{key: number(c[key]) for key in ('x', 'y')} for c in layout.get('cabinets', [])]}
            if 'town' in layout:
                state['layout']['town'] = town_plan(layout['town'])
            if 'plans' in layout:
                state['layout']['plans'] = floor_plans(layout['plans'])
        report = data.get('walk')
        state['walkable'] = 'walk' in data
        playing = bool(self.agent.playing or self.agent.registered)
        seconds = 0
        if 'tour' in data:
            seconds, state['tour'] = self.tour_state(data)
        with self.lock:
            if 'layout' not in state:
                state['layout'] = self.state.get('layout')
            room = data.get('roomId')
            if valid_room(room) and room.partition(':')[0] == state.get('area') and has_room(state['layout'], room):
                state['roomId'] = room
            if self.walk and 'roomId' in self.walk and not has_room(state['layout'], self.walk['roomId']):
                self.walk = None
            if playing or self.clock() - self.updated > 3 or not state['walkable']:
                self.walk = None
            if self.walk:
                # Reports from an earlier trip cannot cancel or finish its replacement.
                if isinstance(report, dict) and report.get('id') == self.walk['id']:
                    status = report.get('status')
                    if status in ('walking', 'cancelled', 'failed', 'arrived'):
                        if status == 'arrived' and not at_destination(self.walk, state):
                            status = 'cancelled'
                        self.walk['status'] = status
                        if status == 'walking' and self.walk.get('mode') == 'walk':
                            preview = route_preview(data.get('route'))
                            if preview:
                                state['route'] = (self.walk['id'], preview)
                elif self.walk['status'] == 'walking' and report is None:
                    self.walk = None  # Browser reloaded. Do not replay old movement.
                if self.walk and self.walk['status'] == 'arrived' and not at_destination(self.walk, state):
                    self.walk = None
            if self.walk and self.walk['status'] in ('pending', 'walking') and 'tour' in state:
                seconds, state['tour'] = 0, None
            if state.get('tour'):
                preview = route_preview(data.get('tourRoute'), wander=True)
                if preview:
                    state['tourRoute'] = preview
            self.state, self.updated = state, self.clock()
            order = self.walk if self.walk and self.walk['status'] in ('pending', 'walking') else None
            return {'ok': True, 'tourSeconds': seconds, 'walk': dict(order) if order else None}

    def companion(self):
        session = self.session()
        if session['playing']:
            with self.lock:
                self.walk = None
            return {'ok': True, 'active': False}
        with self.lock:
            if self.clock() - self.updated > 3 or not self.state.get('layout'):
                return {'ok': True, 'active': False}
            state = dict(self.state)
            state['walk'] = dict(self.walk) if self.walk else None
            # A replacement or cancellation may precede the next game frame.
            route = state.pop('route', None)
            if route and self.walk and self.walk['id'] == route[0] and self.walk['status'] == 'walking':
                state['walk']['route'] = route[1]
        if state.get('tour') and (not session['tourSeconds'] or state.get('walk') and
                                  state['walk']['status'] in ('pending', 'walking')):
            state['tour'] = None
        if not state.get('tour'):
            state.pop('tourRoute', None)
        identity = state.pop('nearby', None)
        game = self.agent.views.games.get(identity) if identity else None
        target = None
        if game:
            target = {'system': game['system'], 'rom': game['relative'], 'name': game['name'],
                      'art': '/art/' + urllib.parse.quote(game['system'], safe='') + '/' + urllib.parse.quote(game['relative'], safe='') + art_version(game)}
        return {'ok': True, 'active': True, **state, 'target': target}

    def serve(self):
        ThreadingHTTPServer(('127.0.0.1', 8100), handler_for(self)).serve_forever()


def art_version(game):
    version = game.get('media_version')
    return '?v='+str(version) if version else ''


def handler_for(view):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def reply(self, code, data, ctype='application/json'):
            raw = data if isinstance(data, bytes) else json.dumps(data).encode()
            self.send_response(code)
            self.send_header('Content-Type', ctype)
            self.send_header('Content-Length', str(len(raw)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('X-Frame-Options', 'DENY')
            self.end_headers()
            self.wfile.write(raw)

        def trusted(self):
            return (self.client_address[0] == '127.0.0.1' and self.headers.get('Host') in ('127.0.0.1:8100', 'localhost:8100'))

        def do_GET(self):
            if not self.trusted():
                return self.reply(403, {'ok': False})
            path = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
            try:
                if path == '/api/home-pads':
                    if (self.headers.get('Sec-Fetch-Site') != 'same-origin'
                            or self.headers.get('Accept') != 'text/event-stream'
                            or not home_pads.CLIENT.is_file()):
                        return self.reply(403, {'ok': False})
                    return home_pads.stream(self, view)
                if path == '/api/bootstrap':
                    return self.reply(200, view.catalog())
                if path == '/api/session':
                    return self.reply(200, {'ok': True, **view.session(), **view.preferences()})
                if path.startswith('/api/art/'):
                    identity = path.removeprefix('/api/art/')
                    if identity not in view.agent.views.games:
                        return self.reply(404, {'ok': False})
                    game = view.agent.views.games[identity]
                    if game.get('scraped'):
                        folder = Path(view.agent.views.systems[game['system']].findtext('path'))
                        screen = display_image(game, folder, ('image', 'boxart', 'thumbnail'))
                        if screen:
                            kind = 'image/png' if screen.startswith(b'\x89PNG') else 'image/jpeg'
                            return self.reply(200, screen, kind)
                        if game.get('storage') or set(game.get('edited', [])) & {'image','boxart','thumbnail'}:
                            return self.reply(404, {'ok':False})
                    url = 'http://127.0.0.1:8099/art/' + urllib.parse.quote(game['system'], safe='') + '/' + urllib.parse.quote(game['relative'], safe='')
                    with urllib.request.urlopen(url, timeout=4) as response:
                        raw = response.read(20_000_001)
                        if len(raw) > 20_000_000:
                            raise ValueError('Artwork too large')
                        return self.reply(200, raw, response.headers.get_content_type())
                root = (view.directory/'current').resolve()
                asset = (root/('Pocket-Arcade-Isometric-Prototype.html' if path == '/' else path.lstrip('/'))).resolve()
                if not asset.is_relative_to(root) or not asset.is_file() or asset.suffix.lower() not in ('.html', '.js', '.css', '.png', '.jpg', '.jpeg', '.webp', '.svg', '.woff2', '.json'):
                    return self.reply(404, {'ok': False})
                return self.reply(200, asset.read_bytes(), mimetypes.guess_type(asset.name)[0] or 'application/octet-stream')
            except (ValueError, OSError):
                self.reply(404, {'ok': False, 'message': 'Unavailable'})

        def do_POST(self):
            if (not self.trusted() or self.headers.get('Origin') != 'http://' + self.headers.get('Host', '')
                    or self.headers.get('X-Arcade-Control') != '1'):
                return self.reply(403, {'ok': False})
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= 600000 or self.headers.get('Content-Type', '').split(';')[0] != 'application/json':
                    raise ValueError('Invalid body')
                self.connection.settimeout(5)
                data = json.loads(self.rfile.read(length))
                if self.path == '/api/state':
                    result = view.update(data)
                elif self.path == '/api/settings':
                    result = view.preferences(data)
                elif self.path == '/api/launch':
                    result = view.agent.launch(data)
                else:
                    return self.reply(404, {'ok': False})
                self.reply(200, result)
            except (ValueError, TypeError, KeyError) as error:
                self.reply(400, {'ok': False, 'message': str(error)[:180]})
            except OSError:
                self.reply(503, {'ok': False, 'message': 'Arcade temporarily unavailable'})
    return Handler
