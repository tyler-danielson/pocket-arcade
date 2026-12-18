"""Keep the browser home in front only while Batocera is at its menu."""
import os
from pathlib import Path
import signal
import subprocess
import threading
import time

from .steam_session import SteamKeeper


def renderer_pressure(group, proc=Path('/proc')):
    """Check only renderers in our dedicated start_new_session process group."""
    for directory in proc.iterdir():
        if not directory.name.isdigit():
            continue
        try:
            if os.getpgid(int(directory.name)) != group:
                continue
            # Flatpak Chromium rewrites argv into one space-separated title.
            args = (directory/'cmdline').read_bytes().replace(b'\0', b' ').split()
            if b'--type=renderer' not in args:
                continue
            limits = (directory/'limits').read_text().splitlines()
            soft = next(line.split()[3] for line in limits if line.startswith('Max open files'))
            if soft.isdigit() and len(os.listdir(directory/'fd')) >= int(soft) * .8:
                return True
        except (OSError, StopIteration, IndexError, ValueError):
            continue  # The renderer can exit during inspection.
    return False


class ArcadeHome:
    def __init__(self, agent, view):
        self.agent, self.view = agent, view
        self.process, self.window = None, None
        self.frontmost = False
        self.above, self.minimized = False, False
        self.lock = threading.RLock()
        self.stopped = threading.Event()
        self.retry = 0
        self.next_pressure_check = 0
        self.steam = SteamKeeper()
        self.env = {**os.environ, 'DISPLAY': ':0', 'XDG_RUNTIME_DIR': '/run/user/0'}

    def xdo(self, *args, check=False):
        result = subprocess.run(['xdotool', *args], env=self.env, capture_output=True, text=True, timeout=2)
        if check:
            result.check_returncode()
        return result.stdout.strip() if result.returncode == 0 else ''

    def browsing(self):
        return self.frontmost and self.view.clock() - self.view.updated < 3

    def enabled(self):
        return (self.view.directory/'enabled').exists()

    def show(self):
        # Keep the existing browser above the newly created ES splash/menu. Focus
        # alone is too late: ES maps its replacement window before HTTP is ready.
        if not self.above:
            self.xdo('windowstate', '--add', 'ABOVE', self.window, check=True)
            self.above = True
        active = self.xdo('getactivewindow')
        if self.minimized or active != self.window:
            self.xdo('windowmap', self.window, check=True)
            self.xdo('windowraise', self.window, check=True)
            self.xdo('windowactivate', self.window, check=True)
            self.minimized = False
            active = self.xdo('getactivewindow')
        # Visibility is not evidence of focus, nor a grant to launch games.
        self.frontmost = active == self.window

    def hide(self):
        self.frontmost = False
        if not self.window:
            return
        if self.above:
            self.xdo('windowstate', '--remove', 'ABOVE', self.window, check=True)
            self.above = False
        # Also minimize if ES/the launcher stole focus before we saw the game.
        if not self.minimized:
            self.xdo('windowminimize', self.window, check=True)
            self.minimized = True

    def step(self):
        with self.lock:
            try:
                if self.stopped.is_set():
                    return
                if not self.enabled():
                    self.hide()
                    return
                busy = bool(self.agent.playing or self.agent.registered)
                if self.process is None or self.process.poll() is not None:
                    self.frontmost = False
                    self.window = None
                    self.above, self.minimized = False, False
                    if busy or self.agent.transitioning or time.monotonic() < self.retry:
                        return
                    self.retry = time.monotonic() + 15
                    # Chromium identifies evdev gamepads through udev's property database.
                    # Device-node access alone leaves the Gamepad API empty in Flatpak.
                    args = ['dbus-run-session', '--', 'flatpak', 'run', '--filesystem=/run/udev/data:ro',
                            'org.chromium.Chromium', '--no-sandbox', '--no-first-run',
                            '--disable-session-crashed-bubble', '--disable-background-networking',
                            '--user-data-dir=/userdata/system/pocket-arcade/browser-profile', '--class=PocketArcadeHome',
                            '--remote-debugging-address=127.0.0.1', '--remote-debugging-port=9224',
                            '--kiosk', '--window-position=0,0', 'http://127.0.0.1:8100/']
                    with open(self.view.directory/'browser.log', 'ab') as log:
                        self.process = subprocess.Popen(args, env=self.env, stdout=log, stderr=log, start_new_session=True)
                    self.window = None
                if not self.window:
                    # Chromium creates an unmapped 10px helper before its kiosk.
                    # Mapping that helper ourselves would strand focus there.
                    windows = self.xdo('search', '--onlyvisible', '--class', '^PocketArcadeHome$').splitlines()
                    self.window = windows[-1] if windows else None
                if not self.window:
                    return
                if busy:
                    self.hide()
                else:
                    self.show()
            except (OSError, subprocess.SubprocessError):
                self.frontmost = False
                # A replaced browser window must be discovered again. Launch
                # permissions remain controlled by Agent even when X11 fails.
                self.window = None
                self.above, self.minimized = False, False

    def check_renderer(self):
        # Chromium can accumulate shared-memory handles across long tours.
        # Recycle just our kiosk while unattended, before allocation fails.
        now = self.view.clock()
        process = self.process
        if (now < self.next_pressure_check or not self.frontmost or not process
                or process.poll() is not None or self.stopped.is_set()):
            return
        self.next_pressure_check = now + 30

        def idle():
            a = self.agent
            if (a.playing or a.registered or a.transitioning or (a.desired or {}).get('context')
                    or self.view.clock() - max(a.last_input, getattr(self.view, 'pad_activity', 0)) < 30
                    or (self.view.walk or {}).get('status') in ('walking', 'pending')):
                return False
            session = self.view.session()
            return session['locked'] and session['tourSeconds'] and not session.get('download')

        if not idle() or not renderer_pressure(process.pid) or not idle():
            return
        with self.lock:
            if self.stopped.is_set() or process is not self.process or process.poll() is not None:
                return
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except OSError:
                return
            self.frontmost = False
            self.next_pressure_check = now + 600

    def worker(self):
        while not self.stopped.wait(.5):
            self.step()
            if self.frontmost and not self.stopped.is_set():
                self.check_renderer()
                if self.frontmost:
                    self.steam.step(self.agent)

    def stop(self):
        self.stopped.set()
        with self.lock:
            try:
                self.hide()
            except (OSError, subprocess.SubprocessError):
                self.frontmost = False
        if self.process and self.process.poll() is None:
            try:
                os.killpg(self.process.pid, signal.SIGTERM)
                self.process.wait(timeout=5)
            except (OSError, subprocess.TimeoutExpired):
                pass
