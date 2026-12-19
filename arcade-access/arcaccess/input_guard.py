"""Suppress only USB Free arcade input while the main screen is locked."""
import errno
import importlib.util
import os
from pathlib import Path
import re
import struct
import threading
import time

try:
    import fcntl
except ImportError:  # Unit tests inject a backend on non-Linux hosts.
    fcntl = None


CLIENT = Path('/userdata/system/usb-free/client.py')
BUSID = re.compile(r'[0-9]+-[0-9]+(?:\.[0-9]+)*')
EVIOCGRAB = 0x40044590


def read_ioctl(number, length):
    return (2 << 30) | (length << 16) | (ord('E') << 8) | number


def node_identity(stat):
    return stat.st_dev, stat.st_ino, getattr(stat, 'st_rdev', 0)


class LinuxInput:
    """Read the installed USB Free selection; grab verified gamepad event nodes."""
    def __init__(self, usb_root=Path('/sys/bus/usb/devices'),
                 input_root=Path('/sys/class/input'), device_root=Path('/dev/input')):
        self.usb_root, self.input_root, self.device_root = usb_root, input_root, device_root
        self.client = None

    def status(self):
        if self.client is None:
            spec = importlib.util.spec_from_file_location('arcade_guard_usb_free', CLIENT)
            if spec is None or spec.loader is None:
                raise OSError('USB Free controller selection is unavailable')
            client = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(client)
            self.client = client
        config = self.client.load_config(CLIENT.with_name('arcade.json'))
        selected = self.client.effective_config(config)
        return selected, [port for port in self.client.read_ports() if self.client.owned(port, selected)]

    def targets(self):
        selected, ports = self.status()
        expected = {d['busid']: d['vid_pid'] for d in selected['devices']}
        # Configured USB Free order survives hotplug, unlike eventN and jsN.
        stations = {d['busid']: i for i, d in enumerate(selected['devices'])}
        parents = {}
        for port in ports:
            local, remote = port.get('local_busid'), port.get('busid')
            if (port.get('state') != 6 or remote not in expected or not isinstance(local, str)
                    or not BUSID.fullmatch(local)):
                continue
            path = self.usb_root / local
            try:
                identity = ':'.join((path / key).read_text().strip() for key in ('idVendor', 'idProduct'))
                if identity == expected[remote]:
                    parents[path.resolve(strict=True)] = (stations[remote], identity, (path / 'devnum').read_text().strip())
            except FileNotFoundError:
                continue
        targets = {}
        for node in self.input_root.glob('event*'):
            try:
                resolved = node.resolve(strict=True)
                parent = next((p for p in resolved.parents if p in parents), None)
                if parent is None:
                    continue
                device = self.device_root / node.name
                stat = device.stat()
                station, identity, generation = parents[parent]
                targets[str(device)] = dict(path=str(device), sysfs=str(resolved), usb=str(parent),
                                            station=station, identity=identity, generation=generation,
                                            node=node_identity(stat))
            except FileNotFoundError:
                continue
        return targets

    def alive(self, handle, target):
        try:
            stat = os.stat(target['path'])
            return (target['node'] == node_identity(stat)
                    and str((self.input_root / Path(target['path']).name).resolve(strict=True)) == target['sysfs']
                    and (Path(target['usb']) / 'devnum').read_text().strip() == target['generation'])
        except FileNotFoundError:
            return False

    def open_verified(self, target):
        """Open only a configured gamepad. The home reader never takes a grab."""
        if fcntl is None:
            raise OSError('Controller input requires Linux')
        handle = os.open(target['path'], os.O_RDONLY | os.O_NONBLOCK)
        try:
            stat = os.fstat(handle)
            if target['node'] != node_identity(stat) or not self.alive(handle, target):
                raise OSError('Controller changed before input locking')
            identity = bytearray(8)
            fcntl.ioctl(handle, read_ioctl(0x02, 8), identity)
            bus, vendor, product, _ = struct.unpack('HHHH', identity)
            if bus != 3 or f'{vendor:04x}:{product:04x}' != target['identity']:
                raise OSError('Input device does not match the configured USB controller')
            keys = bytearray(96)
            fcntl.ioctl(handle, read_ioctl(0x21, len(keys)), keys)
            # A USB identity alone is not permission to grab a keyboard interface.
            if any(keys[:32]) or not any(keys[36:42]):
                raise OSError('Configured input is not a gamepad-only interface')
            return handle
        except BaseException:
            os.close(handle)
            raise

    def grab(self, target):
        handle = self.open_verified(target)
        try:
            fcntl.ioctl(handle, EVIOCGRAB, 1)
            return handle
        except BaseException:
            os.close(handle)
            raise

    def neutral(self, handle):
        keys = bytearray(96)
        fcntl.ioctl(handle, read_ioctl(0x18, len(keys)), keys)
        if any(keys):
            return False
        # Only the sticks and D-pad affect navigation. Unused encoder axes can
        # jitter and must not prevent a real player from unlocking the cabinet.
        for code in (0, 1, 16, 17):
            raw = bytearray(24)
            try:
                fcntl.ioctl(handle, read_ioctl(0x40 + code, len(raw)), raw)
            except OSError as error:
                if error.errno == errno.EINVAL:
                    continue
                raise
            value, low, high, fuzz, flat, _ = struct.unpack('iiiiii', raw)
            middle = (low + high) / 2
            tolerance = max(flat, fuzz, (high - low) * .15)
            if abs(value - middle) > tolerance:
                return False
        return True

    def play(self, handle):
        """Sample current evdev values on a verified open controller."""
        keys = bytearray(96)
        fcntl.ioctl(handle, read_ioctl(0x18, len(keys)), keys)
        axes = {}
        for code in (0, 1, 16, 17):
            raw = bytearray(24)
            try:
                fcntl.ioctl(handle, read_ioctl(0x40 + code, len(raw)), raw)
            except OSError as error:
                if error.errno == errno.EINVAL:
                    continue
                raise
            value, low, high, fuzz, flat, _ = struct.unpack('iiiiii', raw)
            half = (high - low) / 2
            dead = max(flat, fuzz, (high - low) * .15)
            delta = value - (low + high) / 2
            if half <= dead or abs(delta) <= dead:
                axes[code] = 0.0
            else:
                amount = min(1.0, (abs(delta) - dead) / (half - dead))
                axes[code] = amount if delta > 0 else -amount
        return {'x': max((axes.get(0, 0.0), axes.get(16, 0.0)), key=abs),
                'y': max((axes.get(1, 0.0), axes.get(17, 0.0)), key=abs),
                'buttons': frozenset(code for code in range(288, 336)
                                     if keys[code // 8] & (1 << (code % 8)))}

    def drain(self, handle):
        for _ in range(8):
            try:
                if not os.read(handle, struct.calcsize('llHHi') * 64):
                    raise OSError('Controller disconnected')
            except BlockingIOError:
                return

    def release(self, handle):
        # Closing the file releases EVIOCGRAB even after device removal.
        os.close(handle)


class InputGuard:
    """Own grabs while blocked; release an unlocked pair only after neutral."""
    def __init__(self, backend=None, clock=time.monotonic):
        self.backend, self.clock = backend or LinuxInput(), clock
        self.lock = threading.RLock()
        self.handles = {}
        self.state = 'starting'
        self.error = ''
        self.neutral_since = None
        self.updated = None
        self.stopped = threading.Event()
        self.play_x = self.play_y = 0.0
        self.play_pulse = 0
        self.play_buttons = {}
        self.play_updated = None

    def _close(self, path):
        handle, _ = self.handles[path]
        self.backend.release(handle)
        del self.handles[path]
        self.play_buttons.pop(handle, None)

    def _clear_play(self):
        self.play_x = self.play_y = 0.0
        self.play_buttons.clear()
        self.play_updated = None

    def _sample_play(self):
        # Decoration is optional. A failed visual input read must neither release
        # a grab nor make menu authorization depend on the animation working.
        sample = getattr(self.backend, 'play', None)
        if not callable(sample):
            self._clear_play()
            return
        try:
            x = y = 0.0
            pressed = False
            buttons = {}
            for handle, _ in self.handles.values():
                state = sample(handle)
                x += state['x']
                y += state['y']
                buttons[handle] = state['buttons']
                previous = self.play_buttons.get(handle)
                # A newly grabbed/reconnected held button establishes a baseline.
                pressed |= previous is not None and bool(state['buttons'] - previous)
            self.play_x, self.play_y = max(-1.0, min(1.0, x)), max(-1.0, min(1.0, y))
            self.play_buttons = buttons
            self.play_pulse += int(pressed)
            self.play_updated = self.clock()
        except (OSError, ValueError, KeyError, TypeError, struct.error):
            self._clear_play()

    def close(self):
        with self.lock:
            for path in list(self.handles):
                self._close(path)
            self.state = 'released'
            self.neutral_since = None
            self._clear_play()

    def step(self, mode):
        if mode not in ('block', 'home', 'release', 'bypass'):
            raise ValueError('Invalid controller input guard mode')
        with self.lock:
            try:
                if mode == 'bypass':
                    self.close()
                    self.error = ''
                    self.updated = self.clock()
                    return self.snapshot()
                targets = self.backend.targets()
                for path, (handle, target) in list(self.handles.items()):
                    if targets.get(path) != target or not self.backend.alive(handle, target):
                        self._close(path)
                if mode in ('block', 'home') or self.state != 'released':
                    for path, target in targets.items():
                        if path not in self.handles:
                            self.handles[path] = (self.backend.grab(target), target)
                for handle, _ in self.handles.values():
                    self.backend.drain(handle)
                if mode in ('block', 'home'):
                    # HomePads reads current values via ioctl while this handle
                    # keeps the same button events out of EmulationStation.
                    self.state = 'home' if mode == 'home' else 'blocked'
                    self.neutral_since = None
                elif self.handles:
                    if all(self.backend.neutral(handle) for handle, _ in self.handles.values()):
                        if self.neutral_since is None:
                            self.neutral_since = self.clock()
                        if self.clock() - self.neutral_since >= .15:
                            self.close()
                        else:
                            self.state = 'releasing'
                    else:
                        self.neutral_since = None
                        self.state = 'releasing'
                else:
                    self.state = 'released'
                self.error = ''
                if self.state == 'blocked':
                    self._sample_play()
                else:
                    self._clear_play()
            except (OSError, ValueError, KeyError, ImportError) as error:
                self.state = 'error'
                self.error = ('Controller input lock: ' + str(error))[:180]
                self._clear_play()
            self.updated = self.clock()
            return self.snapshot()

    def snapshot(self):
        with self.lock:
            fresh = self.updated is not None and self.clock() - self.updated <= 1
            return {'state': self.state if fresh else 'starting', 'grabbed': len(self.handles),
                    'ready': fresh and self.state in ('blocked', 'home', 'released') and not self.error,
                    'error': self.error}

    def play_snapshot(self):
        """Only bounded, current lock-screen input; no keys or device identities."""
        with self.lock:
            active = (self.state == 'blocked' and not self.error and self.handles
                      and not self.stopped.is_set() and self.play_updated is not None
                      and self.clock() - self.play_updated <= .25)
            return {'x': self.play_x if active else 0.0,
                    'y': self.play_y if active else 0.0, 'pulse': self.play_pulse}

    def worker(self, mode):
        try:
            while not self.stopped.is_set():
                self.step(mode())
                self.stopped.wait(.05)
        finally:
            self.close()

    def stop(self):
        self.stopped.set()
