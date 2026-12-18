"""Wait for the authorized Steam game, rather than the lifetime of the client."""
import os
from pathlib import Path
import re
import select
import subprocess as sp
import sys
import time

from .steam_session import CLIENT, QUIET, desktop, in_use, owner


def game_pids(app, proc=Path('/proc')):
    """Flatpak portal launches can have a different parent and an inner X11 PID."""
    match = b'SteamAppId=' + app.encode('ascii')
    pids = set()
    for directory in proc.iterdir():
        if not directory.name.isdigit():
            continue
        try:
            if not (directory/'root/.flatpak-info').is_file():
                continue
            env = (directory/'environ').read_bytes().split(b'\0')
            if match not in env or b'FLATPAK_ID=com.valvesoftware.Steam' not in env:
                continue
            pids.add(directory.name)
            for line in (directory/'status').read_text().splitlines():
                if line.startswith('NSpid:'):
                    pids.add(line.split()[-1])
                    break
        except (OSError, IndexError):
            continue
    return pids


def foreground(pids):
    try:
        result = sp.run(['xdotool','getactivewindow','getwindowpid'], stdout=sp.PIPE,
                        stderr=sp.DEVNULL, text=True, timeout=1)
        return result.returncode == 0 and result.stdout.strip() in pids
    except (OSError, sp.TimeoutExpired):
        return False


def show_cover(app):
    # Keep the splash out of the launcher process. Losing X or the parent pipe
    # cannot leave a stuck screen or end the registered game session.
    try:
        cover = sp.Popen([sys.executable, str(Path(__file__).with_name('steam_splash.py')), app],
                         stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.DEVNULL)
        if select.select([cover.stdout], [], [], 1.5)[0]:
            cover.stdout.read(1)
        return cover
    except (OSError, ValueError):
        return None


def hide_cover(cover):
    if cover is not None:
        cover.stdin.close()
        cover.stdout.close()
        try:
            cover.wait(timeout=.5)
        except sp.TimeoutExpired:
            cover.terminate()


def wait_for_game(app, sender, reveal):
    """Keep emulatorlauncher and its hotkeys alive through child process handoffs."""
    deadline = time.monotonic() + 120
    last_seen = None
    shown = False
    while True:
        now = time.monotonic()
        pids = game_pids(app)
        if pids:
            last_seen = now
            if not shown and foreground(pids):
                reveal()
                shown = True
        elif last_seen is not None:
            if now - last_seen >= 1.5:
                return 0
        elif sender.poll() not in (None, 0) or not owner():
            return 1
        elif now >= deadline:
            # Cancel an outstanding launch before releasing the single-game grant.
            if owner() and in_use():
                sp.run([*CLIENT,'-shutdown'], env=desktop(), timeout=12, **QUIET)
            return 1
        time.sleep(.5 if shown else .12)


def launch(args):
    match = re.fullmatch(r'steam://(?:run|rungameid)/([1-9][0-9]{0,9})/?', args[0]) if len(args) == 1 else None
    if not match or match[1] != os.environ.get('ARCADE_STEAM_APP'):
        return 1
    app = match[1]
    if not owner():
        # The client stopped between the authorization check and configgen.
        os.execv('/usr/bin/batocera-steam', ['batocera-steam', args[0]])
    cover = show_cover(app)

    def reveal():
        nonlocal cover
        hide_cover(cover)
        cover = None

    try:
        # A second Flatpak invocation forwards the URI to the resident process
        # and returns immediately, well before the game itself exits.
        deadline = time.monotonic() + 25
        while not in_use():
            if not owner() or time.monotonic() >= deadline:
                return 1
            time.sleep(.2)
        sender = sp.Popen([*CLIENT,'-silent',f'steam://rungameid/{app}'], **QUIET)
        return wait_for_game(app, sender, reveal)
    finally:
        reveal()
