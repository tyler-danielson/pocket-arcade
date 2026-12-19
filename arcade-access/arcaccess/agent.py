"""Batocera policy lease, launch guard and menu transitions."""
import base64
import json
import os
from pathlib import Path
import select
import signal
import struct
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import urllib.request
from .common import Signer, atomic_json, encode
from .views import Views, ROOT
from .artwork import Covers
from .favorites import profile_owner, projected_filename
from .controller_status import ControllerStatus
from .input_guard import InputGuard
from .lockscreen_play import LockscreenPlay
from .arcade_view import ArcadeView
from .nas_library import GameLibrary, installed
from .scraper import Scraper
from .game_metadata import display_image
from .arcade_home import ArcadeHome


def companion(path, data=None):
    body = encode(data) if data is not None else None
    req = urllib.request.Request('http://127.0.0.1:8099'+path, data=body,
                                 headers={'Content-Type':'application/json','X-Arcade-Control':'1'})
    with urllib.request.urlopen(req, timeout=3) as response:
        return json.load(response)


def pid_start(pid):
    try:
        return Path('/proc',str(pid),'stat').read_text().rsplit(')',1)[1].split()[19]
    except (OSError,IndexError):
        return None


def matches_rom(game, path):
    original = Path(game['path'])
    if not game.get('storage'):
        return path == original.resolve()
    return path == original or ('launch_stub' in game and path == Path(game['launch_stub']))


def menu_activity(kind, code, value, previous):
    """Use the same stick and hat axes as the cabinet navigation guard."""
    if kind == 1:
        return value == 1
    if kind != 3 or code not in (0, 1, 16, 17):
        # DragonRise's unused Z channel continuously reports analog noise.
        return False
    return previous is None or abs(value - previous) >= (1 if code >= 16 else 4)


class Agent:
    def __init__(self, config, views=None, clock=time.monotonic, input_guard=None):
        self.config, self.clock = config, clock
        self.views = views or Views()
        self.lock = threading.RLock()
        self.desired = None
        self.applied = None
        self.lease = 0
        self.last_input = clock()
        self.error = ''
        self.playing = None
        self.registered = None
        self.library = None
        self.steam_installing = False
        self.steam_launch_until = 0
        self.controls = {'ok':True,'available':False,'actions':[], 'message':'Checking game'}
        self.transitioning = False
        self.view_enabled = bool(config.get('enabled'))
        self.last_signature = None
        self.selector_catalog = False
        self.restrictions_admin = None
        self.consumed_grant = None
        self.exit_barrier = None
        self.covers = Covers()
        self.controller_status = ControllerStatus(clock=clock)
        self.input_guard = input_guard if input_guard is not None else InputGuard(clock=clock)
        self.lockscreen_play = None
        self.home = None

    def cover(self, body):
        identity = body.get('game')
        if not isinstance(identity, str) or identity not in self.views.games:
            raise ValueError('Unknown game')
        game = self.views.games[identity]
        folder = self.views.systems[game['system']].findtext('path', '')
        if body.get('full') is True:
            kinds = (body['kind'],) if 'kind' in body else ('boxart', 'thumbnail', 'image')
            raw = display_image(game, Path(folder), kinds)
            data = base64.b64encode(raw).decode('ascii') if raw else None
            return {'ok':True, 'image':data}
        return self.covers.get(game, folder)

    def sync(self, body):
        if not isinstance(body.get('enabled'), bool) or not isinstance(body.get('allowed'), list) or len(body['allowed']) > 100000:
            raise ValueError('Invalid policy')
        if any(g not in self.views.games for g in body['allowed']):
            raise ValueError('Game catalog changed. Refresh it in the admin panel.')
        if not isinstance(body.get('epoch'),str) or len(body['epoch']) != 32 or type(body.get('revision')) is not int:
            raise ValueError('Invalid policy version')
        destination = body.get('login_destination', 'all_games')
        if destination not in ('all_games', 'systems'):
            raise ValueError('Invalid login destination')
        owner = profile_owner(body.get('context'))
        favorite_profile = owner if body['enabled'] and body['allowed'] else None
        with self.lock:
            if body['enabled'] != self.config.get('enabled',False):
                if body['enabled'] and not self.views.preflight()['ready']:
                    raise ValueError('Arcade preflight checks have not passed')
                self.config['enabled'] = body['enabled']
                atomic_json(ROOT/'config.json',self.config)
            # Ownership comes from the authenticated policy context, never a separate hint.
            self.desired = {**body, 'login_destination': destination, 'favorite_profile': favorite_profile}
            self.lease = self.clock()+9
            return self.status()

    def status(self):
        guard = self.input_guard.snapshot()
        mode = self.input_mode()
        ready = mode == 'bypass' or (guard['ready'] and guard['state'] == {
            'block': 'blocked', 'home': 'home', 'release': 'released'}[mode])
        message = guard['error'] or ('Release the sticks and buttons to continue.' if guard['state'] == 'releasing'
                                    else 'Controller input lock is not ready.')
        preflight = dict(self.views.preflight())
        if not ready:
            preflight['ready'] = False
            preflight['errors'] = list(preflight.get('errors', [])) + [message]
        return {'ok':True,'playing':self.playing,'applied':self.applied if ready else None,
                'input_idle':max(0,self.clock()-self.last_input), 'error':self.error or ('' if ready else message),
                'preflight':preflight, 'transitioning':self.transitioning,
                'controllers':self.controller_status.snapshot(), 'input_guard':guard,
                'download':self.download_status()}

    def download_status(self):
        transfer = self.library.transfer if self.library else None
        if transfer and ('error' not in transfer or time.monotonic() < transfer['until']):
            return transfer
        return None

    def input_mode(self):
        with self.lock:
            if not self.config.get('enabled') or self.playing or self.registered:
                return 'bypass'
            # Browsing the home screen is public. This never grants launch permission.
            if self.home is not None and self.home.browsing() and not self.transitioning:
                return 'home'
            d = self.desired
            ready = (d and self.clock() < self.lease and d['allowed']
                     and self.applied == [d['epoch'],d['revision']] and not self.transitioning
                     and not d.get('closing') and self.exit_barrier != [d['epoch'],d['revision']]
                     and not ((d.get('context') or {}).get('kind') == 'game'
                              and d.get('grant') == self.consumed_grant))
            return 'release' if ready else 'block'

    def step_input_guard(self, force_block=False):
        # Mode and the actual grab are one operation relative to authorize().
        # A stale "block" decision must never run after a game registers.
        with self.lock:
            mode = self.input_mode()
            if force_block and mode != 'bypass':
                mode = 'block'
            if self.lockscreen_play is not None and (mode != 'block' or self.transitioning):
                self.lockscreen_play.hide()
            return self.input_guard.step(mode)

    def lockscreen_play_state(self):
        """Only an applied, live locked menu may consume decorative input."""
        with self.lock:
            d = self.desired
            guard = self.input_guard.snapshot()
            visible = bool(self.config.get('enabled') and d and d['enabled'] and not d['allowed']
                           and self.clock() < self.lease and self.applied == [d['epoch'], d['revision']]
                           and self.last_signature and self.last_signature[0] and not self.last_signature[1]
                           and self.view_enabled and not self.transitioning and not self.playing
                           and not self.registered and not d.get('closing')
                           and guard['ready'] and guard['state'] == 'blocked')
            return {'visible': visible, **(self.input_guard.play_snapshot() if visible else
                                           {'x': 0.0, 'y': 0.0, 'pulse': 0})}

    def input_guard_worker(self):
        try:
            while not self.input_guard.stopped.is_set():
                self.step_input_guard()
                self.input_guard.stopped.wait(.05)
        finally:
            self.input_guard.close()

    def permission(self, gid):
        d = self.desired
        guard = self.input_guard.snapshot()
        return bool(d and self.config.get('enabled') and self.clock() < self.lease
                    and guard['ready'] and (guard['state'] == 'released' or
                        (guard['state'] == 'home' and self.input_mode() == 'home'))
                    and self.applied == [d['epoch'],d['revision']] and not self.transitioning
                    and not d.get('closing') and self.exit_barrier != [d['epoch'],d['revision']]
                    and not ((d.get('context') or {}).get('kind') == 'game' and d.get('grant') == self.consumed_grant)
                    and gid in d['allowed'])

    def authorize(self, body):
        # Resolve the requested link once, outside the controller / policy lock.
        # Managed targets are already canonical and may be on a slow share.
        supplied = Path(str(body.get('path',''))).resolve()
        with self.lock:
            if not self.config.get('enabled'):
                # Installed wrappers during a controlled disable still preserve the normal launcher.
                eligible = self.views.games.values()
            else:
                eligible = [g for g in self.views.games.values() if self.permission(g['id'])]
            game = next((g for g in eligible if g['system'] == body.get('system') and matches_rom(g, supplied)),None)
            if not game or self.playing or self.registered or self.transitioning:
                raise ValueError('Arcade locked, game not allowed, or a game is already starting')
            transfer = self.download_status()
            if transfer and not transfer.get('error') and (
                    game['id'] != transfer['game'] or self.applied != transfer['policy']):
                raise ValueError('Another game is downloading.')
            if game.get('storage') == 'demand' and not installed(Path(game['path']), game['size']):
                raise ValueError('Start this download from Pocket Arcade or the touchscreen.')
            if game['system'] == 'steam' and self.steam_installing:
                raise ValueError('Steam is installing a game. Try again when it finishes.')
            pid = body.get('pid')
            started = pid_start(pid) if type(pid) is int else None
            if not started:
                raise ValueError('Launcher process is no longer running')
            self.registered = {'pid':pid,'started':started,'game':game['id'],'name':game['name'],'time':self.clock()}
            if self.desired and (self.desired.get('context') or {}).get('kind') == 'game':
                self.consumed_grant = self.desired.get('grant')
            return {'ok':True,'path':game['path']}

    def control(self, body=None):
        with self.lock:
            result = dict(self.controls)
            actions = list(result.get('actions',[]))
            d = self.desired
            admin = bool(d and d.get('admin') and self.clock() < self.lease and self.applied == [d['epoch'],d['revision']])
            if self.config.get('enabled') and not admin:
                actions = [a for a in actions if a != 'menu']
                if not self.playing:
                    actions = []
            result['actions'] = actions
            if body is None:
                return result
            if body.get('action') not in actions:
                raise ValueError('This command is unavailable for the current session')
            transition = body.get('access_transition') is True and d
            if transition:
                self.exit_barrier = [d['epoch'],d['revision']]
        try:
            return companion('/touch-controls', {k:v for k,v in body.items() if k != 'access_transition'})
        except Exception:
            if transition:
                self.exit_barrier = None
            raise

    def launch(self, body):
        gid = body.get('game')
        with self.lock:
            if not self.permission(gid) or self.playing or self.registered:
                raise ValueError('Unlock this game before launching')
            transfer = self.download_status()
            if transfer and 'error' not in transfer:
                raise ValueError('A game is downloading. Wait for it to finish.')
            if self.library:
                self.library.transfer = None
            game = self.views.games[gid]
            if game['system'] == 'steam':
                if self.steam_installing:
                    raise ValueError('Steam is installing a game. Try again when it finishes.')
                # Cover the handoff to Batocera before the launcher calls authorize().
                self.steam_launch_until = self.clock()+15
            owner = None if self.selector_catalog else self.desired.get('favorite_profile')
            filename = projected_filename(gid, Path(game['path']).suffix, owner)
            path = self.views.root/'active'/game['system']/filename
            policy = self.applied

            def check():
                with self.lock:
                    if (self.views.games.get(gid) is not game or not self.permission(gid)
                            or self.applied != policy or self.playing or self.registered):
                        raise ValueError('Player access changed. Select the game again.')

            if game.get('storage') == 'demand' and not installed(Path(game['path']), game['size']):
                self.library.start_download(game, policy, check, lambda: self._handoff(path))
                return {'ok':True, 'downloading':True}
        if game.get('storage') == 'nas':
            try:
                available = Path(game['path']).is_file()
            except OSError:
                available = False
            if not available:
                raise ValueError('The NAS game is offline. Check the connection or install a local copy.')
            check()
        return self._handoff(path)

    def _handoff(self, path):
        request = urllib.request.Request('http://127.0.0.1:1234/launch', data=str(path).encode(),
                                         headers={'Content-Type':'text/plain'})
        with urllib.request.urlopen(request,timeout=4) as reply:
            reply.read(4096)
        return {'ok':True}

    def poll_game(self):
        try:
            controls = companion('/touch-controls')
            with urllib.request.urlopen('http://127.0.0.1:1234/runningGame',timeout=2) as response:
                current = json.load(response)
            path = current.get('path','')
            if not path and isinstance(current.get('game'),dict):
                current = current['game']; path = current.get('path','')
            # Avoid asking the NAS for every file during each playing heartbeat.
            current_path = Path(path).resolve() if path else None
            matched = next((g for g in self.views.games.values() if current_path and matches_rom(g, current_path)),None)
            with self.lock:
                self.controls = controls
                registered = self.registered
                if registered and (pid_start(registered['pid']) != registered['started']):
                    self.registered = registered = None
                if matched or registered or controls.get('available'):
                    gid = matched['id'] if matched else registered['game'] if registered else None
                    identity = (str(registered['pid'])+':'+registered['started'] if registered else
                                self.playing.get('identity') if self.playing and self.playing.get('game') == gid else str(time.monotonic_ns()))
                    self.playing = {'game':matched['id'] if matched else registered['game'] if registered else None,
                                    'name':matched['name'] if matched else registered['name'] if registered else current.get('name','Current game'),
                                    'session':controls.get('session') or ('starting:'+str(registered['pid']) if registered else 'unknown'),
                                    'identity':identity,
                                    'controls_available':bool(controls.get('available'))}
                else:
                    self.playing = None
            return True
        except (OSError,ValueError):
            # No response is not evidence that a running game finished.
            return False

    def menu_policy(self, policy):
        """The selector owns visibility; the signed policy still owns launches."""
        selector = bool(policy['enabled'] and self.home is not None and self.home.enabled())
        if selector:
            # One guarded, ownerless library stays loaded behind Pocket Arcade.
            # Profile favorites are retained for the native-menu fallback; this
            # shared projection must never capture them under another player.
            return {'enabled': True, 'allowed': list(self.views.games), 'admin': False,
                    'login_destination': 'all_games', 'favorite_profile': None, 'selector': True}
        active = policy['enabled'] and policy['allowed']
        return {'enabled': policy['enabled'], 'allowed': policy['allowed'], 'admin': bool(policy.get('admin')),
                'login_destination': policy.get('login_destination', 'all_games') if active else 'all_games',
                'favorite_profile': policy.get('favorite_profile') if active else None, 'selector': False}

    def worker(self):
        while True:
            self.poll_game()
            with self.lock:
                d = self.desired
                if self.config.get('enabled') and self.clock() >= self.lease:
                    d = {'enabled':True,'allowed':[],'admin':False,'epoch':'expired','revision':0}
                    self.applied = None
                if d:
                    menu = self.menu_policy(d)
                    signature = (menu['enabled'], tuple(sorted(menu['allowed'])), menu['admin'],
                                 menu['login_destination'], menu['favorite_profile'], menu['selector'])
                    refresh = signature != self.last_signature and (d['enabled'] or self.view_enabled)
                    restrictions = menu['selector'] and self.restrictions_admin != bool(d.get('admin'))
                    if not self.playing and not self.registered:
                        if not refresh and not restrictions:
                            self.applied = [d['epoch'],d['revision']]
                            task = None
                        else:
                            self.transitioning = True
                            self.applied = None
                            task = (d, menu, signature, refresh)
                    else:
                        task = None
                        if signature == self.last_signature:
                            self.applied = [d['epoch'],d['revision']]
                else:
                    task = None
            if task:
                policy, menu, signature, refresh = task
                try:
                    guard = self.step_input_guard(force_block=True)
                    if policy['enabled'] and not (guard['ready'] and guard['state'] == 'blocked'):
                        raise ValueError(guard['error'] or 'Controller input lock is not ready.')
                    if self.home is not None:
                        # Establish the browser's layer before ES quits, not on
                        # the next polling tick after its splash has appeared.
                        self.home.step()
                    if refresh:
                        self.views.transition(menu['allowed'],menu['admin'],menu['enabled'],
                                              login_destination=menu['login_destination'],
                                              favorite_profile=menu['favorite_profile'])
                        # A healthy HTTP API is required before using a rebuilt view.
                        for attempt in range(40):
                            try:
                                with urllib.request.urlopen('http://127.0.0.1:1234/systems',timeout=2) as reply:
                                    systems = json.load(reply)
                                actual = {x['name'] for x in systems if str(x.get('gamesystem','true')).lower() == 'true' and str(x.get('collection','false')).lower() != 'true' and str(x.get('groupsystem','false')).lower() != 'true'}
                                expected = {self.views.games[g]['system'] for g in menu['allowed']} | {'arcade_access'}
                                if menu['enabled'] and actual-expected:
                                    raise ValueError('Unexpected systems visible: '+', '.join(sorted(actual-expected)))
                                break
                            except OSError:
                                time.sleep(.5)
                        else:
                            raise ValueError('Main menu did not return after refreshing')
                    if menu['selector']:
                        # Emulator restrictions can change without restarting ES.
                        # Preserve the real Admin's controls for the next game.
                        self.views.retroarch_restrictions(not bool(policy.get('admin')))
                    with self.lock:
                        self.last_signature = signature
                        self.selector_catalog = menu['selector']
                        self.restrictions_admin = bool(policy.get('admin'))
                        self.view_enabled = policy['enabled']
                        self.applied = [policy['epoch'],policy['revision']]
                        self.error = ''
                except Exception as error:
                    self.error = str(error)[:200]
                    time.sleep(3)
                finally:
                    self.transitioning = False
            self.step_input_guard()
            time.sleep(.35)

    def input_worker(self):
        handles, values = {}, {}
        event = struct.Struct('llHHi')
        while True:
            for path in Path('/dev/input').glob('event*'):
                if str(path) not in handles:
                    try:
                        handles[str(path)] = os.open(path,os.O_RDONLY|os.O_NONBLOCK)
                    except OSError:
                        pass
            ready,_,_ = select.select(list(handles.values()),[],[],1) if handles else ([],[],[])
            for fd in ready:
                try:
                    data = os.read(fd,event.size*64)
                    if not data:
                        raise OSError('device removed')
                    for offset in range(0,len(data)-event.size+1,event.size):
                        _,_,kind,code,value = event.unpack_from(data,offset)
                        key = (fd,code)
                        old = values.get(key)
                        if menu_activity(kind, code, value, old):
                            self.last_input = self.clock()
                        if kind == 3:
                            values[key] = value
                except OSError:
                    os.close(fd)
                    handles = {p:h for p,h in handles.items() if h != fd}
                    values = {k:v for k,v in values.items() if k[0] != fd}
            if not handles:
                time.sleep(1)


def serve():
    def terminate(*_):
        raise SystemExit(0)
    signal.signal(signal.SIGTERM, terminate)
    config = json.loads((ROOT/'config.json').read_text())
    agent, signer = Agent(config), Signer(config['key'])
    library = agent.library = GameLibrary(agent, scraper=Scraper(agent.views.root))
    arcade_view = ArcadeView(agent)
    agent.home = ArcadeHome(agent, arcade_view)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass

        def do_POST(self):
            try:
                length = int(self.headers.get('Content-Length','0'))
                if not 0 <= length <= 8_000_000:
                    raise ValueError('Request too large')
                self.connection.settimeout(10)
                raw = self.rfile.read(length)
                if not signer.verify('POST',self.path,raw,self.headers):
                    self.reply(403,{'ok':False,'message':'Authentication required'}); return
                body = json.loads(raw)
                if self.path == '/sync':
                    result = agent.sync(body)
                    result['library_pending'] = library.pending
                elif self.path == '/game-library':
                    result = library.handle(body)
                elif self.path == '/game-library/cover':
                    result = library.preview(body.get('key'))
                elif self.path == '/catalog':
                    with agent.lock:
                        if agent.playing or agent.registered or agent.transitioning or (
                                library.transfer and 'error' not in library.transfer):
                            raise ValueError('Refresh the catalog from the arcade menu')
                        before = agent.views.library_revision
                        games = agent.views.refresh_catalog()
                        if before != agent.views.library_revision:
                            agent.last_signature = None
                        library.cache = None
                    result = {'ok':True,'games':[{k:v for k,v in g.items() if k != 'metadata'} for g in games.values()]}
                elif self.path == '/authorize' and self.client_address[0] == '127.0.0.1':
                    result = agent.authorize(body)
                elif self.path == '/cover':
                    result = agent.cover(body)
                elif self.path == '/controls':
                    result = agent.control(body or None)
                elif self.path == '/launch':
                    result = agent.launch(body)
                elif self.path == '/arcade-view':
                    result = arcade_view.companion()
                elif self.path == '/arcade-walk':
                    result = arcade_view.request_walk(body)
                elif self.path == '/arcade-display':
                    result = arcade_view.preferences(body.get('settings'))
                else:
                    self.reply(404,{'ok':False,'message':'Unknown request'}); return
                self.reply(200,result)
            except (ValueError,KeyError,TypeError) as error:
                self.reply(400,{'ok':False,'message':str(error)[:200]})
            except OSError:
                self.reply(503,{'ok':False,'message':'Arcade service temporarily unavailable'})

        def reply(self,code,data):
            raw = encode(data)
            self.send_response(code); self.send_header('Content-Type','application/json')
            self.send_header('Content-Length',str(len(raw))); self.end_headers(); self.wfile.write(raw)
    # Find an already running game before deciding whether startup should grab
    # its controllers. Otherwise acquire the menu lock before accepting policy.
    while not agent.poll_game():
        time.sleep(.5)
    agent.step_input_guard()
    agent.lockscreen_play = LockscreenPlay(agent.lockscreen_play_state)
    for target in (library.work,library.media.work,agent.worker,agent.input_worker,agent.controller_status.worker,
                   agent.input_guard_worker,agent.lockscreen_play.worker,arcade_view.serve,agent.home.worker):
        threading.Thread(target=target,daemon=True).start()
    try:
        ThreadingHTTPServer(('0.0.0.0',8098),Handler).serve_forever()
    finally:
        library.stop()
        agent.controller_status.stop()
        agent.input_guard.stop()
        agent.lockscreen_play.stop()
        agent.home.stop()


if __name__ == '__main__':
    serve()
