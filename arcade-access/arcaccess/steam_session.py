"""Keep one full-capability Steam client behind Pocket Arcade on the cabinet X display."""
import logging
import os
from pathlib import Path
import subprocess as sp
import time

from .steam_library import STEAM

ENABLED = Path('/userdata/system/arcade-access/steam-keepalive')
OWNER = Path('/run/arcade-steam.pid')
CLIENT = ['flatpak', 'run', 'com.valvesoftware.Steam']
QUIET = dict(stdin=sp.DEVNULL, stdout=sp.DEVNULL, stderr=sp.DEVNULL)


def desktop():
    # Use the player's display, audio and controllers, including Batocera's xpadneo workaround.
    return dict(os.environ, HOME='/userdata/system', DISPLAY=':0', XDG_RUNTIME_DIR='/run/user/0',
                SDL_JOYSTICK_HIDAPI_XBOX='0')


def _start(pid):
    fields = (Path('/proc')/str(pid)/'stat').read_text().rsplit(')',1)[1].split()
    return fields[19] if fields[0] != 'Z' else None


def owner():
    """A service restart can inherit our client. Never take over a manually opened Steam."""
    try:
        pid, stamp = OWNER.read_text().split()
        if pid.isdecimal() and _start(pid) == stamp:
            return int(pid)
    except (OSError, IndexError, ValueError):
        pass
    return None


def in_use():
    return sp.run(['pidof','steam'], timeout=3, **QUIET).returncode == 0


class SteamKeeper:
    def __init__(self):
        self.process = None
        self.next_check = 0

    def step(self, agent):
        # Only called while ArcadeHome is in front. Never spawn behind an active game.
        now = time.monotonic()
        if now < self.next_check:
            return
        self.next_check = now + 3
        if not ENABLED.is_file() or not (STEAM/'steamapps').is_dir():
            return
        if self.process is not None:
            if self.process.poll() is None:
                return
            self.process = None
        try:
            if owner() or in_use():
                return
            with agent.lock:
                if (agent.playing or agent.registered or agent.transitioning or
                        agent.steam_installing or agent.steam_launch_until > agent.clock()):
                    return
                # Own a separate session so ending emulatorlauncher never kills Steam.
                self.next_check = now + 45
                self.process = sp.Popen(['dbus-run-session','--',*CLIENT,'-silent'],
                                        env=desktop(), start_new_session=True, **QUIET)
                pid = self.process.pid
                OWNER.write_text(f'{pid} {_start(pid)}\n')
        except (OSError, IndexError, sp.SubprocessError):
            logging.warning('Steam could not be started in the background. Will retry at the menu.')
            self.next_check = now + 60


def release_for_install(progress):
    """Give the isolated installer sole use of Steam while the agent holds its reservation."""
    pid = owner()
    if not pid:
        return
    progress('Closing background Steam for installation',0,0)
    deadline = time.monotonic() + 40
    # A request can arrive during the initial client update or login.
    retry = 0
    while owner() == pid:
        now = time.monotonic()
        if now >= deadline:
            raise ValueError('Background Steam is still busy. Wait for it to finish starting and retry.')
        if now >= retry and in_use() and owner() == pid:
            sp.run([*CLIENT,'-shutdown'], env=desktop(), timeout=10, **QUIET)
            retry = now + 10
        time.sleep(.5)
    if in_use():
        raise ValueError('Steam is still open on the arcade PC. Retry when it closes.')
