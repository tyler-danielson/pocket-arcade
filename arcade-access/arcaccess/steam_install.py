"""Install selected games with the cabinet's signed-in Steam Flatpak, off screen."""
from contextlib import contextmanager, ExitStack
import os
from pathlib import Path
import re
import secrets
import select
import shutil
import signal
import subprocess as sp
import tempfile
import time

from .steam_library import APP_ID, STEAM, install_state, workshop_pending
from .steam_session import in_use as _in_use, owner, release_for_install


CLIENT = ['flatpak', 'run', '--nosocket=wayland', '--nosocket=pulseaudio', '--nodevice=all',
          '--env=LIBGL_ALWAYS_SOFTWARE=1', 'com.valvesoftware.Steam']
QUIET = dict(stdin=sp.DEVNULL, stdout=sp.DEVNULL, stderr=sp.DEVNULL)


def _flatpak_path(ref):
    result = sp.run(['flatpak', 'info', '--show-location', ref], stdout=sp.PIPE,
                    stderr=sp.DEVNULL, text=True, timeout=6, check=True)
    return Path(result.stdout.strip())/'files'


def _stop(child):
    if child.poll() is None:
        child.terminate()
        try:
            child.wait(timeout=3)
        except sp.TimeoutExpired:
            child.kill()
            child.wait()


@contextmanager
def _display():
    """No fallback to the cabinet display. Give only our session access to Xvfb."""
    xvfb = shutil.which('Xvfb') or _flatpak_path('dev.lizardbyte.app.Sunshine')/'bin/Xvfb'
    drivers = _flatpak_path('org.freedesktop.Platform.GL.default/x86_64/25.08')/'lib/dri'
    display = next((f':{n}' for n in range(83, 99) if not Path(f'/tmp/.X11-unix/X{n}').exists()
                    and not Path(f'/tmp/.X{n}-lock').exists()), None)
    if not display or not drivers.is_dir():
        raise ValueError('Steam needs a private display and software graphics on the arcade PC.')
    with tempfile.TemporaryDirectory() as folder, ExitStack() as stack:
        auth = Path(folder)/'Xauthority'
        auth.touch(mode=0o600)
        env = dict(os.environ, HOME='/userdata/system', DISPLAY=display,
                   XAUTHORITY=str(auth), XDG_RUNTIME_DIR='/run/user/0')
        for name in ('WAYLAND_DISPLAY','DBUS_SESSION_BUS_ADDRESS','LIBGL_DRIVERS_PATH'):
            env.pop(name, None)
        sp.run(['xauth','-f',auth], env=env, input=f'add {display} . {secrets.token_hex(16)}\n',
               text=True, stdout=sp.DEVNULL, stderr=sp.DEVNULL, timeout=4, check=True)
        x = sp.Popen([xvfb, display, '-auth', auth, '-screen', '0', '1280x800x24',
                      '-nolisten', 'tcp', '-noreset'], **QUIET,
                     env=dict(env, LIBGL_DRIVERS_PATH=str(drivers), LIBGL_ALWAYS_SOFTWARE='1'))
        stack.callback(_stop, x)
        for _ in range(40):
            if x.poll() is not None:
                raise ValueError('The arcade PC could not start a private display for Steam.')
            if sp.run(['xdotool','getdisplaygeometry'], env=env, timeout=2, **QUIET).returncode == 0:
                break
            time.sleep(.1)
        else:
            raise ValueError('The private Steam display did not respond.')
        bus = sp.Popen(['dbus-daemon','--session','--nofork','--print-address=1'],
                       env=env, stdin=sp.DEVNULL, stdout=sp.PIPE, stderr=sp.DEVNULL, text=True)
        stack.callback(bus.stdout.close)
        stack.callback(_stop, bus)
        if not select.select([bus.stdout], [], [], 5)[0]:
            raise ValueError('Could not start the background Steam session.')
        address = bus.stdout.readline().strip()
        if not address.startswith('unix:'):
            raise ValueError('Private Steam session unavailable.')
        env['DBUS_SESSION_BUS_ADDRESS'] = address
        stack.callback(_stop, sp.Popen(['openbox','--sm-disable'], env=env, **QUIET))
        yield env


class _Log:
    """Read only new Steam events. Never send console or account logs to the admin."""
    def __init__(self, name):
        self.path = STEAM/'logs'/(name+'_log.txt')
        self.offset = self.path.stat().st_size if self.path.exists() else 0

    def read(self):
        try:
            with self.path.open('rb') as stream:
                size = os.fstat(stream.fileno()).st_size
                if size < self.offset:
                    self.offset = 0
                stream.seek(max(self.offset, size-256*1024))
                data = stream.read(256*1024)
                self.offset = stream.tell()
                return data.decode('utf8','replace')
        except OSError:
            return ''


@contextmanager
def _client(env, first):
    if _in_use():
        raise ValueError('Steam is already open on the arcade PC. Close it and retry.')
    proc = sp.Popen(CLIENT+['-silent','-cef-disable-gpu','-console','+app_status',first],
                    start_new_session=True, env=env, **QUIET)
    try:
        yield proc
    finally:
        if proc.poll() is None:
            try:
                sp.run(CLIENT+['-shutdown'], env=env, timeout=10, **QUIET)
            except (OSError, sp.TimeoutExpired):
                pass
            try:
                proc.wait(timeout=22)
            except sp.TimeoutExpired:
                # Only terminate the process group created for this private session.
                if proc.poll() is None:
                    os.killpg(proc.pid, signal.SIGTERM)
                _stop(proc)


def _check(proc):
    if proc.poll() is not None:
        raise ValueError('Background Steam closed. Check the connection and sign-in on the arcade PC, then retry.')


def _sign_in(proc, connection, console, progress):
    deadline = time.monotonic() + 150
    logged_in = ready = False
    while time.monotonic() < deadline:
        progress('Connecting to Steam on the arcade PC', 0, 0)
        _check(proc)
        logged_in |= '[Logged On,' in connection.read()
        ready |= 'app_status' in console.read()
        if logged_in and ready:
            return
        time.sleep(1)
    raise ValueError('Steam could not sign in. Check the network, Steam sign-in or Steam Guard on the arcade PC, then retry.')


def _download(proc, env, app, label, progress):
    previous = install_state(STEAM, app)
    if previous.get('ready'):
        return
    progress('Requesting '+label, 0, 0)
    _check(proc)
    content = _Log('content')
    sp.run(CLIENT+['-console','+app_install',app], env=env, timeout=20, check=True, **QUIET)
    deadline = time.monotonic() + 120
    while True:
        state = install_state(STEAM, app)
        if state.get('ready'):
            return
        _check(proc)
        for line in content.read().splitlines():
            if not re.search(r'\bAppID\s+' + app + r'\b',line,re.I):
                continue
            if 'not enough disk space' in line.lower():
                raise ValueError('Steam needs more space on the arcade PC for '+label+'.')
            if 'no licenses' in line.lower() or 'no subscription' in line.lower():
                raise ValueError('The signed-in Steam account does not have access to '+label+'.')
        if state and state != previous:
            previous = state
            deadline = time.monotonic() + 900
        if state.get('download',0) > state.get('downloaded',0):
            progress('Downloading '+label, state['downloaded'], state['download'])
        elif state.get('stage',0) > state.get('staged',0):
            progress('Installing '+label, state['staged'], state['stage'])
        else:
            progress(('Finishing ' if state.get('download') else 'Preparing ')+label,0,0)
        if time.monotonic() >= deadline:
            raise ValueError('Steam made no progress. Check access, free space and any required Steam prompts, then retry '+label+'.')
        time.sleep(1)


def _finish(proc, app, label, progress):
    # The main manifest can report Fully Installed before Steam starts Workshop.
    stable = 0
    previous = None
    deadline = time.monotonic() + 120
    while stable < 6:
        _check(proc)
        state = install_state(STEAM, app)
        pending = workshop_pending(STEAM, app)
        if state.get('ready') and not pending:
            stable += 1
            progress('Verifying '+label, 0, 0)
        else:
            stable = 0
            if previous is not None and previous != state:
                deadline = time.monotonic() + 900
            progress(('Downloading Workshop content for ' if pending else 'Finishing ')+label,
                     state.get('downloaded',0), state.get('download',0))
        if time.monotonic() >= deadline and not stable:
            raise ValueError('Steam has unfinished updates for '+label+'. Check the Steam download queue and retry.')
        previous = state
        time.sleep(1)


def install_games(agent, root, games, progress):
    """Reserve the Steam client while allowing ordinary arcade play to continue."""
    if root != STEAM or not games or any(not APP_ID.fullmatch(g['steamId']) for g in games):
        raise ValueError('Invalid Steam installation request.')
    while True:
        progress('Waiting for the current game or Steam session to close',0,0)
        if not _in_use() or owner():
            with agent.lock:
                if not (agent.playing or agent.registered or agent.transitioning
                        or agent.steam_installing or agent.steam_launch_until > agent.clock()):
                    agent.steam_installing = True
                    break
        time.sleep(2)
    try:
        release_for_install(progress)
        progress('Starting Steam in the background',0,0)
        with _display() as env:
            connection, console = _Log('connection'), _Log('console')
            with _client(env, games[0]['steamId']) as proc:
                _sign_in(proc, connection, console, progress)
                for i, game in enumerate(games, 1):
                    label = game['name']
                    if len(games) > 1:
                        label += f' ({i} of {len(games)})'
                    _download(proc, env, game['steamId'], label, progress)
                    _finish(proc, game['steamId'], label, progress)
                progress('Closing background Steam',0,0)
    except InterruptedError:
        raise
    except (OSError, sp.SubprocessError):
        raise ValueError('The background Steam client failed. Check the Steam Flatpak and private display on the arcade PC, then retry.') from None
    finally:
        with agent.lock:
            agent.steam_installing = False
