"""Bounded game-exit and RetroArch controls. No USB reconfiguration."""
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import struct
import threading
import time
from urllib.parse import urlsplit

from game_exit import GameExit


COMMANDS = {
    'pause': ('PAUSE_TOGGLE', 'Pause / resume requested'),
    'save': ('SAVE_STATE', 'Save requested — check the main screen'),
    'load': ('LOAD_STATE', 'Load requested — check the main screen'),
    'slot_previous': ('STATE_SLOT_MINUS', 'Previous slot — see the number on the main screen'),
    'slot_next': ('STATE_SLOT_PLUS', 'Next slot — see the number on the main screen'),
    'menu': ('MENU_TOGGLE', 'Emulator menu toggled'),
    'screenshot': ('SCREENSHOT', 'Screenshot requested'),
    'fast_forward': ('FAST_FORWARD', 'Fast forward toggled'),
    'rewind': ('REWIND', 'Rewind requested'),
    'frame_advance': ('FRAMEADVANCE', 'Frame advance requested'),
    'eject_disc': ('DISK_EJECT_TOGGLE', 'Disc tray change requested'),
    'fps': ('FPS_TOGGLE', 'Frame rate display toggled'),
    'translate': ('AI_SERVICE', 'Translation requested'),
    'mute': ('MUTE', 'Mute toggled'),
    'reset': ('RESET', 'Restart requested'),
    'exit': ('QUIT', 'Returning to the arcade menu'),
}
CONFIRM = frozenset({'load', 'reset', 'exit', 'eject_disc'})
# Used only for new, user-named rows. Built-in rows have stable action IDs
# even when the saved keyboard labels predate Batocera's current bindings.
INPUT_ACTIONS = {
    'exit_emulator': 'exit', 'menu_toggle': 'menu', 'save_state': 'save',
    'load_state': 'load', 'state_slot_decrease': 'slot_previous',
    'state_slot_increase': 'slot_next', 'screenshot': 'screenshot',
    'pause_toggle': 'pause', 'rewind': 'rewind', 'toggle_fast_forward': 'fast_forward',
    'hold_fast_forward': 'fast_forward', 'frame_advance': 'frame_advance',
    'disk_eject_toggle': 'eject_disc', 'fps_toggle': 'fps', 'audio_mute': 'mute',
    'reset': 'reset', 'ai_service': 'translate',
}


def retroarch_actions(cfg, game):
    actions = list(COMMANDS)
    if cfg.get('rewind_enable', '').lower() != 'true':
        actions.remove('rewind')
    if cfg.get('ai_service_enable', '').lower() != 'true':
        actions.remove('translate')
    if (game.get('system') not in {'psx', 'saturn', 'dreamcast', 'segacd', 'pcenginecd', 'neogeocd', '3do'}
            and Path(game.get('rom') or '').suffix.lower() not in {'.cue', '.m3u', '.iso', '.chd', '.cdi', '.gdi'}):
        actions.remove('eject_disc')
    bindings = {}
    for field, action in INPUT_ACTIONS.items():
        key = cfg.get('input_' + field, '').lower()
        if action in actions and key and key != 'nul':
            key = 'esc' if key == 'escape' else key
            if bindings.setdefault(key, action) != action:
                bindings[key] = None  # Don't guess an ambiguous shortcut.
    return actions, {k: v for k, v in bindings.items() if v}
KEYS = {'enter': 28, 'return': 28, 'rshift': 54, 'shift': 42,
        'space': 57, 'tab': 15, 'escape': 1, 'esc': 1,
        'up': 103, 'down': 108, 'left': 105, 'right': 106}
KEYS.update(zip('1234567890', range(2, 12)))
KEYS.update(zip('qwertyuiop', range(16, 26)))
KEYS.update(zip('asdfghjkl', range(30, 39)))
KEYS.update(zip('zxcvbnm', range(44, 51)))


def read_config(path, depth=0):
    values = {}
    if depth > 4:
        return values
    try:
        lines = Path(path).read_text(errors='replace').splitlines()
    except OSError:
        return values
    for line in lines:
        include = re.fullmatch(r'\s*#include\s+"([^"]+)"\s*', line)
        if include:
            values.update(read_config(Path(path).parent / include[1], depth + 1))
        match = re.match(r'^\s*([a-zA-Z0-9_]+)\s*=\s*(?:"([^"]*)"|([^#]*))', line)
        if match:
            values[match[1]] = (match[2] if match[2] is not None else match[3]).strip()
    return values


def running_retroarch(proc=Path('/proc')):
    found = []
    for directory in proc.iterdir():
        if not directory.name.isdigit():
            continue
        try:
            if (directory / 'comm').read_text().strip() != 'retroarch':
                continue
            args = (directory / 'cmdline').read_bytes().decode(errors='replace').split('\0')
            # Field 22, after the parenthesized process name (which may contain spaces).
            started = (directory / 'stat').read_text().rsplit(')', 1)[1].split()[19]
        except (OSError, IndexError):
            continue
        configs = []
        for i, arg in enumerate(args):
            if arg in ('-c', '--config', '--appendconfig') and i + 1 < len(args):
                configs.extend(args[i + 1].split('|'))
            elif arg.startswith(('--config=', '--appendconfig=')):
                configs.extend(arg.split('=', 1)[1].split('|'))
        config = {}
        for path in configs:
            config.update(read_config(path))
        found.append({'pid': directory.name, 'started': started, 'config': config,
                      'config_known': bool(configs)})
    return found[0] if len(found) == 1 else None


class NetworkCommands:
    def query(self, port, command='GET_STATUS'):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(0.45)
            sock.connect(('127.0.0.1', port))
            sock.send((command + '\n').encode('ascii'))
            return sock.recv(2048).decode('utf-8', 'replace').strip()

    def send(self, port, command):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(('127.0.0.1', port))
            sock.send((command + '\n').encode('ascii'))


class TouchKeyboard:
    """One keyboard, never a joystick. Each press releases in a finally block."""
    def __init__(self):
        self.fd = None
        self.error = ''
        try:
            import fcntl
            self.fd = os.open('/dev/uinput', os.O_WRONLY | os.O_NONBLOCK)
            fcntl.ioctl(self.fd, 0x40045564, 1)  # UI_SET_EVBIT, EV_KEY
            # Full ordinary keyboard capabilities let udev classify it correctly.
            # No EV_ABS, axes, or gamepad buttons: player order remains unchanged.
            for code in range(1, 249):
                fcntl.ioctl(self.fd, 0x40045565, code)  # UI_SET_KEYBIT
            setup = struct.pack('HHHH80sI', 0x06, 0, 0, 1,
                                b'Arcade touchscreen keys', 0)
            fcntl.ioctl(self.fd, 0x405c5503, setup)  # UI_DEV_SETUP
            fcntl.ioctl(self.fd, 0x5501)  # UI_DEV_CREATE
        except (OSError, ImportError) as exc:
            self.error = str(exc)
            self.close()

    @property
    def ready(self):
        return self.fd is not None

    def emit(self, kind, code, value):
        os.write(self.fd, struct.pack('llHHi', 0, 0, kind, code, value))

    def press(self, code):
        if not self.ready:
            raise OSError('Touch keyboard unavailable')
        try:
            self.emit(1, code, 1)
            self.emit(0, 0, 0)
            time.sleep(0.12)
        finally:
            self.emit(1, code, 0)
            self.emit(0, 0, 0)

    def close(self):
        if self.fd is not None:
            os.close(self.fd)  # Kernel removes the virtual device and releases keys.
            self.fd = None


class Controls:
    def __init__(self, snapshot, keyboard, network=None, process=None, exit_control=None):
        self.snapshot = snapshot
        self.keyboard = keyboard
        self.network = network or NetworkCommands()
        self.process = process or running_retroarch
        self.exit_control = exit_control or GameExit()
        self.lock = threading.Lock()
        self.last_command = 0
        self.exiting_session = None
        self.exit_requested_at = 0

    def inspect_exit(self, result, game):
        target = self.exit_control.inspect(game)
        if not target:
            result['message'] = 'Waiting for the game window — Arcade Menu is not ready yet'
            return result, None
        identity = [target, game.get('system'), game.get('rom'), game.get('since')]
        session = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:24]
        tools = self.exit_control.tools(game, target)
        result.update(available=True, actions=['exit', *tools], session=session,
                      message='Use the available controls for this game.')
        return result, {'exit_target': target}

    def inspect(self):
        state = self.snapshot()
        game = state.get('game') if state.get('mode') == 'game' else None
        result = {'ok': True, 'available': False, 'actions': [], 'session': '',
                  'message': 'Launch a game on the main screen', 'game': game}
        if not game:
            return result, None
        process = self.process()
        if not process:
            return self.inspect_exit(result, game)
        cfg = process['config']
        try:
            port = int(cfg.get('network_cmd_port', 55355))
            if not 1 <= port <= 65535:
                raise ValueError('Invalid command port')
            reply = self.network.query(port)
        except (OSError, ValueError):
            return self.inspect_exit(result, game)
        match = re.match(r'^GET_STATUS (PLAYING|PAUSED)\b', reply)
        if not match:
            result['message'] = 'Waiting for the game to finish starting'
            return result, None
        identity = [process['pid'], process['started'], game.get('system'), game.get('rom')]
        session = hashlib.sha256(json.dumps(identity).encode()).hexdigest()[:24]
        keys = {}
        if self.keyboard.ready and process['config_known']:
            for action, default in [('start', 'enter'), ('select', 'rshift')]:
                code = KEYS.get(cfg.get('input_player1_' + action, default).lower())
                if code is not None:
                    keys[action] = code
        paused = match[1] == 'PAUSED'
        actions, bindings = retroarch_actions(cfg, game)
        result.update(available=True, actions=actions + list(keys), bindings=bindings,
                      session=session, paused=paused,
                      message='Paused' if paused else 'Ready • Player 1 Start / Select')
        return result, {'port': port, 'keys': keys}

    def status(self):
        return self.inspect()[0]

    def execute(self, body):
        if (not isinstance(body, dict) or not isinstance(body.get('action'), str)
                or body['action'] not in {*COMMANDS, 'start', 'select'}):
            return 400, {'ok': False, 'message': 'Unknown control'}
        action = body['action']
        if action in CONFIRM and body.get('confirmed') is not True:
            return 400, {'ok': False, 'message': 'Confirm this action on the touchscreen'}
        if not self.lock.acquire(blocking=False):
            return 429, {'ok': False, 'message': 'Wait for the current button press'}
        try:
            status, details = self.inspect()
            if not status['available']:
                return 409, {'ok': False, 'message': status['message']}
            if body.get('session') != status['session']:
                return 409, {'ok': False, 'message': 'The running game changed; tap again'}
            if action not in status['actions']:
                return 409, {'ok': False, 'message': 'This control is unavailable for the current setup'}
            if (status['session'] == self.exiting_session
                    and time.monotonic() - self.exit_requested_at < 5):
                return 409, {'ok': False, 'message': 'Already returning to the arcade menu'}
            if time.monotonic() - self.last_command < 0.35:
                return 429, {'ok': False, 'message': 'Please wait a moment between taps'}
            self.last_command = time.monotonic()
            if 'exit_target' in details:
                if action == 'exit':
                    self.exit_control.close(status['game'], details['exit_target'])
                    message = 'Returning to the arcade menu'
                else:
                    message = self.exit_control.tap(status['game'], details['exit_target'], action)
            elif action in ('start', 'select'):
                self.keyboard.press(details['keys'][action])
                message = 'Player 1 Start pressed' if action == 'start' else 'Player 1 Select / Coin pressed'
            else:
                command, message = COMMANDS[action]
                self.network.send(details['port'], command)
            if action == 'exit':
                self.exiting_session = status['session']
                self.exit_requested_at = time.monotonic()
            return 200, {'ok': True, 'message': message, 'action': action}
        except OSError:
            return 503, {'ok': False, 'message': 'The emulator did not receive the command; try again'}
        finally:
            self.lock.release()


def make_handler(base, controls):
    class TouchHandler(base):
        def _route_get(self):
            if urlsplit(self.path).path.rstrip('/') == '/touch-controls':
                return self._json(200, controls.status())
            return super()._route_get()

        def _route_post(self):
            if urlsplit(self.path).path.rstrip('/') != '/touch-controls':
                return super()._route_post()
            # A cross-origin browser cannot provide this header without a CORS
            # preflight, which the companion does not grant. CLI clients can.
            origin = self.headers.get('Origin')
            if (self.headers.get('X-Arcade-Control') != '1'
                    or (origin and origin != 'http://' + self.headers.get('Host', ''))):
                self.close_connection = True
                return self._json(403, {'ok': False, 'message': 'Open controls from the companion page'})
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= 2048 or self.headers.get('Content-Type', '').split(';')[0] != 'application/json':
                    raise ValueError('Invalid body')
                self.connection.settimeout(2)
                body = json.loads(self.rfile.read(length))
            except (ValueError, OSError):
                self.close_connection = True
                return self._json(400, {'ok': False, 'message': 'Invalid control request'})
            status, result = controls.execute(body)
            return self._json(status, result)
    return TouchHandler
