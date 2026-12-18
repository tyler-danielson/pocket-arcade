"""Pi-local panel and LAN admin, with an authenticated Batocera command route."""
import argparse
import base64
from collections import OrderedDict
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import ipaddress
import mimetypes
from pathlib import Path
import re
import secrets
import signal
import socket
import threading
import time
import urllib.parse
import urllib.request
from .common import RPC, RateLimit, atomic_json, check_secret, encode, hash_secret
from .game_metadata import IMAGES
from .policy import Policy
from .reader import start_reader
from .store import Store, TOUCH_DEFAULTS, TOUCH_CHOICES
from .tablet_reader import TabletReader
from .touch_display import TouchDisplay
from .town import travel_order


def local_admin_peer(address):
    """Use the socket peer, never forwarded headers, for password-free LAN access."""
    try:
        peer = ipaddress.ip_address(address)
        if isinstance(peer, ipaddress.IPv6Address) and peer.ipv4_mapped:
            peer = peer.ipv4_mapped
        return any(peer in ipaddress.ip_network(network) for network in (
            '127.0.0.0/8', '10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16',
            '::1/128', 'fc00::/7', 'fe80::/10'))
    except ValueError:
        return False


def byte_range(header, size):
    """Return a single HTTP byte range, inclusive, or None for a 416."""
    if header is None:
        return 0, size - 1
    match = re.fullmatch(r'bytes=([0-9]{0,16})-([0-9]{0,16})', header.strip())
    if not match or not any(match.groups()):
        return None
    left, right = match.groups()
    start = int(left) if left else max(0, size - int(right))
    end = min(size - 1, int(right)) if left and right else size - 1
    return (start, end) if start <= end else None


def panel_media(games):
    """Match the library path, launcher ID and an unambiguous running ROM basename."""
    paths, names = {}, {}
    for game in games:
        relative = game.get('relative','')
        if not relative:
            continue
        system = game['system']
        file = Path(relative)
        alias = (system, file.name.casefold())
        names[alias] = None if alias in names else game
        if not game.get('scraped'):
            continue
        art = '/art/' + urllib.parse.quote(system,safe='') + '/' + urllib.parse.quote(relative,safe='')
        record = {'id':game['id'], 'scraped':{**game['scraped'], 'art':art if game.get('cover_url') else ''}}
        record['edited'] = game.get('edited', [])
        record['version'] = game.get('media_version')
        paths[system, relative.casefold()] = record
        paths[system, (game['id']+file.suffix).casefold()] = record
    for alias, game in names.items():
        if game and game.get('scraped'):
            paths[alias] = paths[game['system'], game['relative'].casefold()]
    return paths


class App:
    def __init__(self, directory, config, rpc=None, touch_display=None):
        self.directory, self.config = Path(directory), config
        self.store = Store(self.directory/'access.sqlite3')
        self.policy = Policy(self.store)
        self.tablet_reader = TabletReader(self.directory)
        self.rpc = rpc or RPC(config['agent'],config['key'])
        self.sessions = {}
        self.auth_lock = threading.Lock()
        self.login_limit, self.global_limit = RateLimit(), RateLimit(count=30)
        self.pair_code = str(secrets.randbelow(90_000_000)+10_000_000)
        self.assets = Path(__file__).resolve().parent.parent
        self.catalog_lock = threading.Lock()
        self.cover_cache = OrderedDict()
        self.art_cache = OrderedDict()
        self.game_info = {}
        self.cover_lock = threading.Lock()
        self.touch_display = touch_display if touch_display is not None else TouchDisplay()

    def cover(self, identity, full=False, kind=None):
        game = self.store.catalog().get(identity)
        if not game or (not kind and not game.get('cover_url')):
            return None
        key = (identity, game.get('cover_url'), game.get('media_version'), kind)
        cache = self.art_cache if full else self.cover_cache
        with self.cover_lock:
            if key in cache:
                cache.move_to_end(key)
                return cache[key]
            request = {'game': identity}
            if full:
                request['full'] = True
                if kind:
                    request['kind'] = kind
            data = self.rpc.call('/cover', request, timeout=10).get('image')
            raw = None
            if data:
                if not isinstance(data, str) or len(data) > (3_500_000 if full else 150_000):
                    raise ValueError('Invalid cover')
                raw = base64.b64decode(data, validate=True)
                if not raw.startswith(b'\xff\xd8\xff') and not (full and raw.startswith(b'\x89PNG\r\n\x1a\n')):
                    raise ValueError('Invalid cover')
            cache[key] = raw
            while len(cache) > (16 if full else 256):
                cache.popitem(last=False)
            return raw

    def session(self, headers):
        try:
            cookie = SimpleCookie(headers.get('Cookie',''))
            token = cookie['arcade_admin'].value
        except (KeyError,ValueError):
            return None
        with self.auth_lock:
            session = self.sessions.get(token)
            if session and session['expires'] > time.monotonic():
                return {**session,'token':token}
        return None

    @property
    def passwordless_admin(self):
        return self.config.get('admin_password_required', True) is False

    def login(self, passwordless=False):
        token, csrf = secrets.token_hex(32), secrets.token_hex(24)
        with self.auth_lock:
            self.sessions = {k:v for k,v in self.sessions.items() if v['expires'] > time.monotonic()}
            if len(self.sessions) > 100:
                self.sessions.clear()
            self.sessions[token] = {'csrf':csrf,'expires':time.monotonic()+8*3600,
                                    'passwordless':passwordless}
        return token, csrf

    def refresh_catalog(self):
        with self.catalog_lock:
            data = self.rpc.call('/catalog',timeout=30)
            self.store.update_catalog(data['games'])
            self.game_info = panel_media(data['games'])
            self.policy.refresh_policy()
        return len(data['games'])

    def snapshot(self):
        state = self.policy.state()
        enrollment = self.policy.enrollment
        return {'ok':True, **state, 'profiles':self.store.profiles(), 'cards':self.store.cards(),
                'games':list(self.store.catalog(include_missing=True).values()),
                'settings':{'idle_seconds':self.store.get('idle_seconds'),
                            'touch_choices': TOUCH_CHOICES, 'touch_defaults': TOUCH_DEFAULTS,
                            'day': self.policy.day_plan(),
                            'recovery_verified':self.store.get('recovery_verified')},
                'agent':self.policy.agent,
                'enrollment':enrollment if enrollment and enrollment['expires'] > self.policy.clock() else None,
                'history':self.store.history()}

    def admin_action(self, action, data):
        s,p = self.store,self.policy
        if action == 'game-library':
            return self.rpc.call('/game-library', data, timeout=12)
        if action == 'arcade-display':
            return self.rpc.call('/arcade-display', {'settings': data})
        if action == 'profiles':
            identity = s.save_profile(data); p.refresh_policy()
            return {'id':identity}
        if action == 'cards':
            uid = p.enrolled_uid(data.get('enrollment')) if not data.get('id') else None
            identity = s.save_card(data,uid)
            with p.lock:
                p.enrollment = None
            p.refresh_policy()
            return {'id':identity}
        if action == 'enroll':
            return p.begin_enrollment()
        if action == 'cancel-enroll':
            with p.lock:
                p.enrollment = None
            return {}
        if action == 'catalog':
            return {'count':self.refresh_catalog()}
        if action == 'touchpanel':
            with p.lock:
                panel = data.get('touchpanel') if isinstance(data, dict) else None
                choice = panel.get('daily_game') if isinstance(panel, dict) else None
                if (choice not in (None, 'rotate', 'off') and choice != s.touchpanel()['daily_game']
                        and choice not in p.day_plan()['ids']):
                    raise ValueError('Select a game that is still in the library.')
                s.save_touchpanel(data)
                p.collection_revision += 1
            return {}
        if action == 'settings':
            s.save_settings(data)
            return {}
        if action == 'recovery-check':
            self.login_limit.attempt('recovery')
            if not check_secret(str(data.get('pin','')),s.profile('admin')['pin']):
                raise ValueError('The Admin PIN did not match.')
            s.set('recovery_verified',True)
            return {}
        if action == 'enforcement':
            enable = data.get('enabled')
            if type(enable) is not bool:
                raise ValueError('Choose enabled or disabled.')
            with p.lock:
                if p.playing or p.closing or p.launch:
                    raise ValueError('Return to the arcade menu before changing access control.')
                if not p.connected:
                    raise ValueError('Reconnect the arcade first.')
                if p.agent.get('transitioning'):
                    raise ValueError('Wait for the main arcade menu to finish updating.')
                if enable:
                    admin = s.profile('admin')
                    secret_format = r'scrypt\$[a-f0-9]{32}\$[a-f0-9]{128}'
                    if (not admin or not admin['enabled'] or not admin['all_games']
                            or not re.fullmatch(secret_format, admin.get('pin', ''))):
                        raise ValueError('Set up an enabled Admin profile with a recovery PIN first.')
                    if not re.fullmatch(secret_format, s.get('admin_password', '') or ''):
                        raise ValueError('Set up the admin web password first.')
                    if not s.get('recovery_verified'):
                        raise ValueError('Verify your recovery Admin PIN first.')
                    if p.agent.get('preflight',{}).get('ready') is not True:
                        raise ValueError('The main arcade checks have not passed. Check the dashboard.')
                s.set('enforcement',enable)
                p._change(None,'Arcade locked' if enable else 'Setup mode; access control disabled')
            return {}
        if action == 'password':
            self.login_limit.attempt('password')
            if not check_secret(str(data.get('current','')),s.get('admin_password','')):
                raise ValueError('The current web password did not match.')
            password = str(data.get('password',''))
            if not 12 <= len(password) <= 200:
                raise ValueError('Use a web password of 12–200 characters.')
            s.set('admin_password',hash_secret(password))
            with self.auth_lock:
                self.sessions.clear()
            s.audit('web_password_changed')
            return {'logged_out':True}
        if action == 'restore':
            if p.playing:
                raise ValueError('Return to the arcade menu before restoring settings.')
            before = s.backup()
            s.restore(data)
            atomic_json(self.directory/('before-restore-'+str(int(time.time()))+'.json'),before)
            with p.lock:
                p._change(None,'Settings restored; verify the recovery PIN again')
            return {}
        raise ValueError('Unknown admin action')

    def worker(self):
        last_catalog = 0
        while True:
            try:
                if not last_catalog:
                    self.refresh_catalog()
                    last_catalog = time.monotonic()
                result = self.rpc.call('/sync',self.policy.sync(),timeout=5)
                self.policy.report(result)
                if result.get('library_pending') and not result.get('playing') and not result.get('transitioning'):
                    try:
                        self.refresh_catalog()
                    except (OSError, ValueError):
                        # A launch can register between the heartbeat and catalog request.
                        # The agent keeps the change pending until the next idle refresh.
                        pass
            except (OSError,ValueError):
                self.policy.report(None)
            game = self.policy.next_launch()
            if game:
                try:
                    self.rpc.call('/launch',{'game':game},timeout=6)
                except (OSError,ValueError) as error:
                    with self.policy.lock:
                        self.policy._change(None,'Game launch failed: '+str(error)[:100])
            time.sleep(1.5)


def handler_for(app):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.1'

        def log_message(self,*args):
            pass

        def local(self):
            return self.client_address[0] in ('127.0.0.1','::1')

        def valid_host(self):
            host=self.headers.get('Host','').split(':',1)[0].lower()
            allowed={'localhost','127.0.0.1',socket.gethostname().lower(),socket.gethostname().lower()+'.local',self.connection.getsockname()[0]}
            allowed.update(app.config.get('public_hosts',[]))
            return host in allowed

        def panel_allowed(self):
            return self.local() or bool(self.admin_session())

        def admin_session(self):
            if app.passwordless_admin and not local_admin_peer(self.client_address[0]):
                return None
            session = app.session(self.headers)
            if session and session.get('passwordless') and not app.passwordless_admin:
                return None
            return session

        def reply(self,code,data,ctype='application/json',headers=None):
            raw = data if isinstance(data, bytes) else encode(data) if ctype == 'application/json' else data
            self.send_response(code)
            self.send_header('Content-Type',ctype)
            self.send_header('Content-Length',str(len(raw)))
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Referrer-Policy','same-origin')
            self.send_header('X-Frame-Options','DENY')
            self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self' data:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; font-src 'self'; frame-ancestors 'none'; base-uri 'none'")
            for k,v in (headers or {}).items():
                self.send_header(k,v)
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            path = urllib.parse.urlsplit(self.path).path
            try:
                if not self.valid_host():
                    return self.reply(403,{'ok':False,'message':'Open the Pi hostname or its local IP address.'})
                session = self.admin_session()
                if path == '/tablet.apk':
                    if not local_admin_peer(self.client_address[0]) or not (session or (
                            app.passwordless_admin and app.store.get('admin_password'))):
                        return self.reply(403, {'ok':False,'message':'Sign in on the local network.'})
                    apk = app.assets / 'ArcadeCompanion.apk'
                    if not apk.is_file():
                        return self.reply(404, {'ok':False,'message':'Tablet installer unavailable.'})
                    return self.reply(200, apk.read_bytes(), 'application/vnd.android.package-archive',
                        headers={'Content-Disposition':'attachment; filename="ArcadeCompanion.apk"'})
                if path == '/api/public':
                    setup = not app.store.get('admin_password')
                    headers = None
                    if app.passwordless_admin:
                        origin = self.headers.get('Origin')
                        if (not local_admin_peer(self.client_address[0])
                                or self.headers.get('Sec-Fetch-Site') == 'cross-site'
                                or (origin and origin != 'http://'+self.headers.get('Host',''))):
                            return self.reply(403,{'ok':False,'message':'Open the admin page directly on your local network.'})
                        if not setup and not session:
                            token, csrf = app.login(passwordless=True)
                            session = {'csrf':csrf}
                            headers = {'Set-Cookie':f'arcade_admin={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age=28800'}
                    return self.reply(200,{'ok':True,'setup':setup,'authenticated':bool(session),
                                          'password_required':not app.passwordless_admin,
                                          'csrf':session['csrf'] if session else None},headers=headers)
                if path.startswith('/api/admin'):
                    if not session:
                        return self.reply(401,{'ok':False,'message':'Sign in to manage the arcade.'})
                    if path == '/api/admin/backup':
                        return self.reply(200,app.store.backup(),headers={'Content-Disposition':'attachment; filename="arcade-access-backup.json"'})
                    if path == '/api/admin/arcade-display':
                        return self.reply(200,app.rpc.call('/arcade-display'))
                    if path.startswith('/api/admin/cover/'):
                        raw = app.cover(path.removeprefix('/api/admin/cover/'))
                        return self.reply(200,raw,'image/jpeg') if raw else self.reply(404,{'ok':False,'message':'Cover unavailable'})
                    media = re.fullmatch(r'/api/admin/game-library/file/([a-f0-9]{32})/(video|manual)', path)
                    if media:
                        return self.library_file({'key':media[1], 'kind':media[2]}, self.admin_session)
                    preview = re.fullmatch(r'/api/admin/game-library/cover/([a-f0-9]{32})', path)
                    if preview:
                        result = app.rpc.call('/game-library/cover', {'key':preview[1]}, timeout=18)
                        encoded = result.get('image')
                        if not encoded:
                            return self.reply(204,b'','image/jpeg')
                        if not isinstance(encoded,str) or len(encoded)>500_000:
                            raise ValueError('Invalid cover')
                        raw = base64.b64decode(encoded, validate=True)
                        if not raw.startswith(b'\xff\xd8\xff'):
                            raise ValueError('Invalid cover')
                        return self.reply(200,raw,'image/jpeg')
                    if path != '/api/admin':
                        return self.reply(404,{'ok':False,'message':'Page not found'})
                    return self.reply(200,app.snapshot())
                if path == '/api/panel':
                    if not self.panel_allowed():
                        return self.reply(403,{'ok':False,'message':'Use the touchscreen or sign in.'})
                    state = app.policy.state(public=True)
                    if state['setup'] and self.local():
                        state['pair_code'] = app.pair_code
                    return self.reply(200,{'ok':True,**state})
                if path == '/api/panel/display':
                    if not self.local():
                        return self.reply(403,{'ok':False,'message':'Use the physical touchscreen.'})
                    return self.reply(200,{'ok':True,**app.touch_display.status()})
                if path == '/api/panel/arcade-view':
                    if not self.panel_allowed():
                        return self.reply(403,{'ok':False,'message':'Use the touchscreen or sign in.'})
                    return self.reply(200,app.rpc.call('/arcade-view',timeout=2))
                if path == '/api/panel/library':
                    if not self.panel_allowed():
                        return self.reply(403,{'ok':False,'message':'Use the touchscreen or sign in.'})
                    return self.reply(200,{'ok':True,**app.policy.library()})
                if path.startswith('/api/panel/library/cover/'):
                    if not self.panel_allowed():
                        return self.reply(403,{'ok':False,'message':'Use the touchscreen or sign in.'})
                    raw = app.cover(path.removeprefix('/api/panel/library/cover/'))
                    return self.reply(200,raw,'image/jpeg') if raw else self.reply(404,{'ok':False,'message':'Cover unavailable'})
                if path.startswith('/api/panel/cover/'):
                    identity = path.removeprefix('/api/panel/cover/')
                    if not self.panel_allowed() or not app.policy.selection_game_allowed(identity):
                        return self.reply(403,{'ok':False,'message':'Enter your PIN and choose an available game.'})
                    raw = app.cover(identity)
                    return self.reply(200,raw,'image/jpeg') if raw else self.reply(404,{'ok':False,'message':'Cover unavailable'})
                if path == '/touch-controls':
                    if not self.panel_allowed():
                        return self.reply(403,{'ok':False,'message':'Sign in to use controls.'})
                    return self.reply(200,app.rpc.call('/controls'))
                if path in ('/','/admin'):
                    return self.file(app.assets/'public'/'admin.html')
                if path == '/panel':
                    if not self.panel_allowed():
                        return self.reply(403,{'ok':False,'message':'Use the Pi touchscreen or sign in to the admin panel.'})
                    return self.reply(302,b'',ctype='text/plain',headers={'Location':'/marquee/pi.html'})
                if path in ('/admin.js','/access.css','/panel.css','/access-panel.js','/touch-display.js',
                            '/game-metadata.js','/game-library.js','/game-library.css'):
                    return self.file(app.assets/'public'/path[1:])
                if path.startswith('/marquee/'):
                    if not self.panel_allowed():
                        return self.reply(403,{'ok':False,'message':'Sign in to preview the touchscreen.'})
                    if path[9:] in ('pi.html','pi.css','pi.js','pi-controls.js','pi-map.js','pi-library.js','pi-library.css',
                                    'pi-attract.js','pi-game-info.js','pi-game-info.css'):
                        return self.file(app.assets/'display'/path[9:])
                if (path in ('/events','/health','/overrides') or any(path.startswith(p) for p in
                    ('/art/','/meta/','/media/','/resolve/','/controls/','/marquee-art/','/syslogo/','/fonts/','/shared/'))):
                    if not self.panel_allowed():
                        return self.reply(403,{'ok':False,'message':'Sign in to view the companion.'})
                    pair = re.fullmatch(r'/(meta|art|media/[a-z]+)/([^/]+)/(.+)', path)
                    if pair and app.game_info:
                        kind, system, rom = pair.groups()
                        game = app.game_info.get((urllib.parse.unquote(system), urllib.parse.unquote(rom).casefold()))
                        if game:
                            if kind == 'meta':
                                return self.reply(200, {'ok':True, **game['scraped']})
                            slot = kind.removeprefix('media/') if kind != 'art' else None
                            if slot in ('video', 'manual') and slot in game['edited']:
                                if not game['scraped'].get('media', {}).get(slot):
                                    return self.reply(404, {'ok':False})
                                return self.library_file({'game':game['id'], 'version':game['version'], 'kind':slot},
                                    lambda: app.policy.media_allowed(game['id']))
                            if slot and slot not in IMAGES:
                                return self.proxy()
                            raw = app.cover(game['id'], full=True, kind=slot)
                            if raw:
                                ctype = 'image/png' if raw.startswith(b'\x89PNG') else 'image/jpeg'
                                return self.reply(200,raw,ctype)
                            # Keep native companion media available after a text-only edit.
                            edited = set(game['edited'])
                            if edited and not edited.intersection({slot} if slot else {'boxart','image','thumbnail'}):
                                return self.proxy()
                            return self.reply(404,{'ok':False})
                    return self.proxy()
                self.reply(404,{'ok':False,'message':'Page not found'})
            except (OSError,ValueError):
                if not self.wfile.closed:
                    self.reply(503,{'ok':False,'message':'Arcade is temporarily unavailable.'})

        def file(self,path):
            if not path.is_file():
                return self.reply(404,{'ok':False,'message':'Page not found'})
            self.reply(200,path.read_bytes(),mimetypes.guess_type(str(path))[0] or 'application/octet-stream')

        def library_file(self, request, allowed):
            """Relay signed reads with seeking. Never hold a whole trailer on the Pi."""
            if not allowed():
                return self.reply(403, {'ok':False})
            request['action'] = 'media-read'
            info = app.rpc.call('/game-library', request, timeout=10)
            size, mime = info.get('size'), info.get('mime')
            if not size or mime not in ('application/pdf', 'video/mp4', 'video/webm'):
                return self.reply(404, {'ok':False})
            header = self.headers.get('Range')
            bounds = byte_range(header, size)
            if not bounds:
                return self.reply(416, b'', mime, {'Content-Range':f'bytes */{size}'})
            pos, end = bounds
            self.send_response(206 if header else 200)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(end-pos+1))
            self.send_header('Accept-Ranges', 'bytes')
            self.send_header('Cache-Control', 'private, no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            if header:
                self.send_header('Content-Range', f'bytes {pos}-{end}/{size}')
            if mime == 'application/pdf':
                self.send_header('Content-Disposition', 'attachment; filename="manual.pdf"')
            self.end_headers()
            try:
                while pos <= end:
                    if not allowed():
                        self.close_connection = True
                        return
                    length = min(512*1024, end-pos+1)
                    part = app.rpc.call('/game-library',
                        dict(request, offset=pos, length=length, stamp=info['stamp']), timeout=12)
                    buf = base64.b64decode(part.get('chunk',''), validate=True)
                    if len(buf) != length or not allowed():
                        self.close_connection = True
                        return
                    self.wfile.write(buf)
                    pos += length
            except (OSError, ValueError):
                # A seek or a new cabinet can close the stream between chunks.
                self.close_connection = True

        def proxy(self):
            # Only fixed read-only paths reach the original companion. No arbitrary URL proxy.
            target = app.config['companion'].rstrip('/') + self.path
            with urllib.request.urlopen(target,timeout=30) as response:
                ctype = response.headers.get('Content-Type','application/octet-stream')
                if self.path.split('?',1)[0] == '/events':
                    self.send_response(200); self.send_header('Content-Type','text/event-stream')
                    self.send_header('Cache-Control','no-store'); self.send_header('Connection','close'); self.end_headers()
                    self.close_connection = True
                    try:
                        while True:
                            line = response.readline()
                            if not line:
                                break
                            self.wfile.write(line); self.wfile.flush()
                    except OSError:
                        pass  # Stream has already sent headers; never append a JSON error.
                else:
                    raw = response.read(20_000_001)
                    if len(raw) > 20_000_000:
                        raise ValueError('Asset too large')
                    self.reply(200,raw,ctype)

        def do_POST(self):
            try:
                if not self.valid_host():
                    return self.reply(403,{'ok':False,'message':'Open the Pi hostname or its local IP address.'})
                path = urllib.parse.urlsplit(self.path).path
                origin = self.headers.get('Origin')
                if (origin and origin != 'http://'+self.headers.get('Host','')):
                    return self.reply(403,{'ok':False,'message':'Open this page directly on the Pi.'})
                if self.headers.get('X-Arcade-Control') != '1':
                    return self.reply(403,{'ok':False,'message':'Request header required.'})
                length = int(self.headers.get('Content-Length','0'))
                if not 0 < length <= 4_000_000 or self.headers.get('Content-Type','').split(';')[0] != 'application/json':
                    raise ValueError('Invalid request body')
                self.connection.settimeout(10)
                data = json.loads(self.rfile.read(length))
                if not isinstance(data,dict):
                    raise ValueError('Invalid request body')
                if path == '/api/panel/display':
                    if not self.local():
                        return self.reply(403,{'ok':False,'message':'Use the physical touchscreen.'})
                    if set(data) != {'awake'} or type(data['awake']) is not bool:
                        raise ValueError('Choose whether the touchscreen is awake.')
                    return self.reply(200,{'ok':True,**app.touch_display.request(data['awake'])})
                session = self.admin_session()
                if path in ('/api/setup','/api/login'):
                    if app.passwordless_admin and not local_admin_peer(self.client_address[0]):
                        return self.reply(403,{'ok':False,'message':'Use the local network to manage the arcade.'})
                    app.login_limit.attempt(self.client_address[0]); app.global_limit.attempt('web')
                    password = str(data.get('password',''))
                    if path == '/api/setup':
                        with app.auth_lock:
                            if app.store.get('admin_password'):
                                raise ValueError('Setup is already complete. Sign in instead.')
                            if not secrets.compare_digest(str(data.get('code','')),app.pair_code):
                                raise ValueError('Enter the setup code shown on the Pi touchscreen.')
                            if not 12 <= len(password) <= 200:
                                raise ValueError('Use a web password of 12–200 characters.')
                            app.store.save_profile({'id':'admin','name':'Admin','all_games':True,'enabled':True,'pin':data.get('pin','')})
                            if not app.store.profile('admin')['pin']:
                                raise ValueError('Choose a 6–12 digit recovery PIN.')
                            app.store.set('admin_password',hash_secret(password))
                    elif app.passwordless_admin and not app.store.get('admin_password'):
                        raise ValueError('Complete owner setup on the Pi first.')
                    elif not app.passwordless_admin and not check_secret(password,app.store.get('admin_password','')):
                        raise ValueError('Password did not match.')
                    token, csrf = app.login(passwordless=app.passwordless_admin)
                    return self.reply(200,{'ok':True,'csrf':csrf},headers={'Set-Cookie':f'arcade_admin={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age=28800'})
                if path in ('/api/panel/reader/challenge', '/api/panel/reader/present'):
                    if not session or not secrets.compare_digest(self.headers.get('X-CSRF-Token',''),session['csrf']):
                        return self.reply(403,{'ok':False,'message':'Sign in again to continue.'})
                    if path.endswith('/challenge'):
                        if data:
                            raise ValueError('Unexpected reader data.')
                        return self.reply(200,{'ok':True,**app.tablet_reader.begin(session['token'])})
                    accepted = app.tablet_reader.present(session['token'], data, app.policy)
                    return self.reply(200,{'ok':True,'accepted':bool(accepted)})
                if path.startswith('/api/admin/') or path == '/api/logout':
                    if not session or not secrets.compare_digest(self.headers.get('X-CSRF-Token',''),session['csrf']):
                        return self.reply(403,{'ok':False,'message':'Sign in again to continue.'})
                    if path == '/api/logout':
                        with app.auth_lock:
                            app.sessions.pop(session['token'],None)
                        return self.reply(200,{'ok':True},headers={'Set-Cookie':'arcade_admin=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0'})
                    result = app.admin_action(path.removeprefix('/api/admin/'),data)
                    return self.reply(200,{'ok':True,**result})
                if not self.panel_allowed():
                    return self.reply(403,{'ok':False,'message':'Use the Pi touchscreen or sign in.'})
                if not self.local() and (not session or not secrets.compare_digest(self.headers.get('X-CSRF-Token',''),session['csrf'])):
                    return self.reply(403,{'ok':False,'message':'Refresh the page before using controls.'})
                if path == '/touch-controls':
                    app.policy.activity()
                    return self.reply(200,app.rpc.call('/controls',data))
                if path == '/api/panel/pin':
                    app.policy.begin_pin_selection(data.get('pin',''))
                elif path == '/api/panel/library/favorite':
                    if set(data) != {'game', 'version', 'favorite'}:
                        raise ValueError('Unexpected favorite data.')
                    return self.reply(200, {'ok': True, **app.policy.set_favorite(
                        data['game'], data['version'], data['favorite'])})
                elif path == '/api/panel/library/card-target':
                    if set(data) - {'action', 'key', 'game', 'version'}:
                        raise ValueError('Unexpected panel selection data.')
                    active = app.policy.set_card_target(session['token'] if session else None,
                        data.get('action'), data.get('key'), data.get('game'), data.get('version'))
                    return self.reply(200, {'ok': True, 'active': active})
                elif path == '/api/panel/library/walk':
                    if set(data) == {'cancel'} and isinstance(data['cancel'], str):
                        order = {'cancel': data['cancel']}
                    elif 'location' in data or 'roomId' in data:
                        order = travel_order(data)
                    elif set(data) == {'game', 'version'} and isinstance(data['game'], str):
                        access = app.policy.library_access()
                        if data['version'] != access['version'] or access['status'] not in ('locked', 'ready'):
                            raise ValueError('Wait for the arcade floor and check your selection.')
                        order = {'game': data['game']}
                    else:
                        raise ValueError('Invalid destination.')
                    return self.reply(200, app.rpc.call('/arcade-walk', order, timeout=2))
                elif path == '/api/panel/library/launch':
                    if 'pin' in data:
                        app.policy.launch_with_pin(data.get('game'), data.get('version'), data['pin'])
                    else:
                        app.policy.launch_from_library(data.get('game'), data.get('version'),
                            lambda game: app.rpc.call('/launch', {'game': game}, timeout=6))
                elif path == '/api/panel/select':
                    app.policy.select_choice(data.get('token',''),data.get('kind'),data.get('target'))
                elif path == '/api/panel/selection-cancel':
                    app.policy.cancel_selection(data.get('token',''))
                elif path == '/api/panel/lock':
                    app.policy.request_lock()
                elif path in ('/api/panel/confirm','/api/panel/cancel'):
                    game_session = app.policy.confirmation(data.get('token',''),cancel=path.endswith('cancel'))
                    if game_session:
                        try:
                            app.rpc.call('/controls',{'action':'exit','session':game_session,'confirmed':True,'access_transition':True})
                        except (ValueError,OSError) as error:
                            app.policy.close_failed('Game could not close. Use Arcade Menu, then try again.')
                            raise ValueError('Game could not close. Current access was kept.') from error
                elif path == '/api/panel/activity':
                    app.policy.activity()
                else:
                    return self.reply(404,{'ok':False,'message':'Unknown request'})
                self.reply(200,{'ok':True})
            except (ValueError,KeyError,TypeError) as error:
                self.reply(400,{'ok':False,'message':str(error)[:200]})
            except OSError:
                self.reply(503,{'ok':False,'message':'Arcade is temporarily unavailable.'})
    return Handler


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--data',default='/var/lib/arcade-access')
    parser.add_argument('--config',default='/etc/arcade-access.json')
    parser.add_argument('--port',type=int,default=8088)
    args = parser.parse_args()
    app = App(args.data,json.loads(Path(args.config).read_text()))
    def terminate(*_):
        raise SystemExit(0)
    signal.signal(signal.SIGTERM, terminate)
    app.touch_display.start()
    start_reader(app.policy, app.config.get('reader'))
    threading.Thread(target=app.worker,daemon=True).start()
    threading.Thread(target=app.touch_display.worker,daemon=True).start()
    try:
        with ThreadingHTTPServer(('0.0.0.0',args.port),handler_for(app)) as server:
            server.serve_forever()
    finally:
        app.touch_display.stop()


if __name__ == '__main__':
    main()
