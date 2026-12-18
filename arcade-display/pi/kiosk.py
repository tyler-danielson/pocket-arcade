#!/usr/bin/env python3
"""Wait for the existing companion, then run its small-screen page on the Pi."""
import os
from pathlib import Path
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import urlopen
from invisible_cursor import configure as configure_cursor


def main():
    url = os.environ['ARCADE_DISPLAY_URL']
    parsed = urlsplit(url)
    if parsed.scheme not in ('http', 'https') or not parsed.hostname:
        raise ValueError('ARCADE_DISPLAY_URL must be an HTTP(S) URL')
    profile = Path.home() / '.local/share/arcade-display/chromium'
    profile.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault('XDG_RUNTIME_DIR', '/run/user/' + str(os.getuid()))
    os.environ.setdefault('DBUS_SESSION_BUS_ADDRESS', 'unix:path=' + os.environ['XDG_RUNTIME_DIR'] + '/bus')
    transform = os.environ.get('ARCADE_DISPLAY_TRANSFORM', 'normal')
    if transform not in ('normal', '90', '180', '270'):
        raise ValueError('ARCADE_DISPLAY_TRANSFORM must be normal, 90, 180, or 270')
    # Scope pointer hiding to this Cage/Chromium session, including Cage's
    # initial compositor cursor which page CSS cannot reliably remove.
    configure_cursor()
    client = sys.argv[1:] == ['--client']
    while not client:
        try:
            with urlopen(url, timeout=5) as response:
                if response.status == 200:
                    break
        except (HTTPError, URLError, OSError) as error:
            print('Waiting for Batocera companion: ' + str(error), flush=True)
        time.sleep(5)
    browser = [
        '/usr/bin/chromium', '--ozone-platform=wayland', '--kiosk',
        '--no-first-run', '--no-default-browser-check',
        '--disable-session-crashed-bubble', '--disable-infobars',
        '--disable-background-networking', '--disable-component-update',
        '--disable-features=Translate,MediaRouter', '--disable-pinch',
        '--password-store=basic', '--disk-cache-size=33554432',
        '--user-data-dir=' + str(profile), url,
    ]
    if client:
        # This stage runs inside Cage, where WAYLAND_DISPLAY is available.
        subprocess.run([
            '/usr/bin/wlr-randr', '--output', os.environ.get('ARCADE_DISPLAY_OUTPUT', 'DSI-1'),
            '--transform', transform,
        ], check=True, timeout=8)
        args = browser
    else:
        command = ([sys.executable, str(Path(__file__).resolve()), '--client']
                   if transform != 'normal' else browser)
        args = ['/usr/bin/cage', '-s', '--', *command]
    os.execv(args[0], args)


if __name__ == '__main__':
    main()
