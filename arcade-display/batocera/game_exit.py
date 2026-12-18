"""Window controls for the application owned by the current Batocera game."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from datetime import datetime


SWITCH_CONFIG = Path('/userdata/system/configs/yuzu/qt-config.ini')
SWITCH_SHORTCUTS = {
    'pause': (r'Continue\Pause%20Emulation', {'F4': 'F4', 'P': 'p'}),
    'fast_forward': ('Toggle%20Turbo%20Speed', {'Ctrl+Z': 'ctrl+z'}),
    'mute': (r'Audio%20Mute\Unmute', {'Ctrl+M': 'ctrl+m'}),
}


def switch_shortcuts():
    # The launcher can rewrite these assignments for each game. Only accept
    # the specific chords supported by this cabinet's Eden/Yuzu adapter.
    values = {}
    for line in SWITCH_CONFIG.read_text(encoding='utf-8', errors='replace').splitlines():
        key, _, value = line.partition('=')
        if key.startswith('Shortcuts\\Main%20Window\\') and key.endswith('\\KeySeq'):
            values[key.split('\\', 2)[2][:-len('\\KeySeq')]] = value.strip()
    return {action: accepted[values[name]] for action, (name, accepted) in SWITCH_SHORTCUTS.items()
            if values.get(name) in accepted}


def transient_parent(window):
    # Isolate Xlib in a short-lived helper: a disappearing window must never
    # let Xlib's default fatal error handler terminate the companion server.
    try:
        reply = subprocess.run([sys.executable, str(Path(__file__).resolve()), '--parent', window],
                               check=True, capture_output=True, text=True, timeout=1)
        parent = reply.stdout.strip()
        if not parent.isdigit():
            raise OSError('Invalid window parent')
        return parent if parent != '0' else None
    except subprocess.SubprocessError as exc:
        raise OSError('Game window unavailable') from exc


def read_transient_parent(window):
    import ctypes
    x11 = ctypes.CDLL('libX11.so.6')
    x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
    x11.XOpenDisplay.restype = ctypes.c_void_p
    x11.XGetTransientForHint.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong)]
    x11.XGetTransientForHint.restype = ctypes.c_int
    x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
    display = x11.XOpenDisplay(os.environ.get('DISPLAY', ':0').encode())
    if not display:
        raise OSError('Display unavailable')
    try:
        parent = ctypes.c_ulong()
        found = x11.XGetTransientForHint(display, int(window), ctypes.byref(parent))
        return parent.value if found else 0
    finally:
        x11.XCloseDisplay(display)


def processes(proc):
    found = {}
    for directory in proc.iterdir():
        if not directory.name.isdigit():
            continue
        try:
            fields = (directory / 'stat').read_text().rsplit(')', 1)[1].split()
            args = (directory / 'cmdline').read_bytes().decode(errors='replace').split('\0')
            namespaces = next((line.split()[1:] for line in
                               (directory / 'status').read_text().splitlines()
                               if line.startswith('NSpid:')), [])
            found[directory.name] = {
                'pid': directory.name, 'parent': fields[1], 'started': fields[19],
                'args': args, 'namespace_pid': namespaces[-1] if namespaces else directory.name,
            }
        except (OSError, IndexError):
            continue
    return found


def belongs_to(pid, launcher, table):
    seen = set()
    while pid in table and pid not in seen:
        if pid == launcher['pid']:
            return table[pid]['started'] == launcher['started']
        seen.add(pid)
        pid = table[pid]['parent']
    return False


def game_launcher(game, table):
    matches = []
    for process in table.values():
        args = process['args']
        if not any(Path(arg).name in ('emulatorlauncher', 'switchlauncher.py') for arg in args if arg):
            continue
        try:
            system = args[args.index('-system') + 1]
            rom = args[args.index('-rom') + 1]
        except (ValueError, IndexError):
            continue
        if system == game.get('system') and Path(rom).name == Path(game.get('rom') or '').name:
            matches.append(process)
    return matches[0] if len(matches) == 1 else None


class GameExit:
    def __init__(self, proc=Path('/proc'), run=subprocess.run, parent=transient_parent):
        self.proc = proc
        self.run = run
        self.parent = parent

    def owns_game(self, owner, launcher, table):
        if belongs_to(owner['pid'], launcher, table):
            return True
        # Flatpak's portal can parent Steam games outside emulatorlauncher.
        # Match that game's Steam App ID against the exact active launch file.
        try:
            args = launcher['args']
            if args[args.index('-system') + 1] != 'steam':
                return False
            rom = Path(args[args.index('-rom') + 1])
            if rom.suffix != '.steam':
                return False
            app = re.fullmatch(r'steam://rungameid/(\d+)', rom.read_text().strip())
            if not app:
                return False
            environment = dict(item.split(b'=', 1) for item in
                               (self.proc / owner['pid'] / 'environ').read_bytes().split(b'\0') if b'=' in item)
            return (environment.get(b'FLATPAK_ID') == b'com.valvesoftware.Steam'
                    and environment.get(b'SteamAppId') == app[1].encode('ascii'))
        except (OSError, ValueError, IndexError):
            return False

    def xdo(self, *args):
        try:
            result = self.run(['xdotool', *args], check=True, capture_output=True,
                              text=True, timeout=1,
                              env={**os.environ, 'DISPLAY': os.environ.get('DISPLAY', ':0')})
            return result.stdout.strip()
        except subprocess.SubprocessError as exc:
            raise OSError('Game window unavailable') from exc

    def inspect(self, game):
        try:
            table = processes(self.proc)
            launcher = game_launcher(game, table)
            if not launcher:
                return None
            window = self.xdo('getactivewindow')
            if not window.isdigit():
                return None
            window_class = self.xdo('getwindowclassname', window).lower()
            # A launch can still be active while its game closes or Steam loads.
            if not window_class or window_class in ('emulationstation', 'steam', 'steamwebhelper'):
                return None
            window_pid = self.xdo('getwindowpid', window)
            # Flatpak/Proton can advertise a PID from an inner namespace in X11.
            owners = [p for p in table.values()
                      if window_pid in (p['pid'], p['namespace_pid'])
                      and p['pid'] != launcher['pid']
                      and self.owns_game(p, launcher, table)]
            if len(owners) != 1:
                return None
            owner = owners[0]
            # The active window is managed by the window manager. Rendering
            # children can be larger but do not handle close requests. Follow
            # only explicit dialog-parent hints, within this same application.
            seen = set()
            for _ in range(5):
                if window in seen:
                    return None
                seen.add(window)
                parent = self.parent(window)
                if not parent:
                    break
                if (self.xdo('getwindowpid', parent) != window_pid
                        or self.xdo('getwindowclassname', parent).lower() != window_class):
                    return None
                window = parent
            else:
                return None
            return {'window': window, 'pid': owner['pid'], 'started': owner['started'],
                    'launcher': launcher['pid'], 'launcher_started': launcher['started']}
        except (OSError, ValueError):
            return None

    def tools(self, game, target):
        tools = {}
        try:
            window = target['window']
            if self.xdo('getactivewindow') != window:
                return tools  # Never type into a dialog or the desktop.
            if shutil.which('ffmpeg'):
                tools['screenshot'] = None
            if game.get('system') == 'switch' and self.xdo('getwindowclassname', window).lower() in (
                    'eden', 'eden-emu', 'org.eden_emu.eden', 'yuzu', 'yuzu-mainline', 'org.yuzu_emu.yuzu'):
                tools.update(switch_shortcuts())
        except OSError:
            pass
        return tools

    def tap(self, game, expected, action):
        if self.inspect(game) != expected:
            raise OSError('The running game changed')
        tools = self.tools(game, expected)
        if action not in tools:
            raise OSError('No binding for this game')
        window = expected['window']
        if action == 'screenshot':
            # Capture just the verified X11 game window. Eden's own screenshot
            # shortcut opens a Save As dialog on this cabinet.
            output = datetime.now().strftime('/userdata/screenshots/game-%Y%m%d-%H%M%S-%f.png')
            try:
                self.run(['ffmpeg', '-nostdin', '-loglevel', 'error', '-n',
                          '-f', 'x11grab', '-window_id', window, '-draw_mouse', '0',
                          '-i', os.environ.get('DISPLAY', ':0'), '-frames:v', '1',
                          '-compression_level', '1', output],
                         check=True, capture_output=True, timeout=2)
            except subprocess.SubprocessError as exc:
                raise OSError('Screenshot unavailable') from exc
            return 'Screenshot saved'
        self.xdo('key', '--window', window, tools[action])
        return {'pause': 'Pause / resume requested', 'fast_forward': 'Turbo speed toggled',
                'mute': 'Mute toggled'}[action]

    def close(self, game, expected):
        if self.inspect(game) != expected:
            raise OSError('The running game changed')
        # WM_DELETE_WINDOW asks this specific application to close normally.
        # Never send a global Escape/Alt-F4 or kill the frontend/process tree.
        self.xdo('windowquit', expected['window'])


if __name__ == '__main__':
    if len(sys.argv) != 3 or sys.argv[1] != '--parent' or not sys.argv[2].isdigit():
        raise SystemExit('Usage: game_exit.py --parent WINDOW_ID')
    print(read_transient_parent(sys.argv[2]))
