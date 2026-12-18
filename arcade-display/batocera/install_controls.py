#!/usr/bin/env python3
"""Install from a staged arcade-display directory; retain an exact rollback."""
import hashlib
import json
import os
from pathlib import Path
import py_compile
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from urllib.request import urlopen

ROOT = Path('/userdata/system/companion')
SERVICE = Path('/userdata/system/services/companion')


def service(action):
    subprocess.run(['batocera-services', action, 'companion'], check=True,
                   stdout=subprocess.DEVNULL, timeout=10)


def wait_stopped():
    entrypoints = {str(ROOT / 'src/server.py'), str(ROOT / 'src/touch_server.py')}
    for _ in range(100):
        running = False
        for directory in Path('/proc').iterdir():
            if not directory.name.isdigit():
                continue
            try:
                args = (directory / 'cmdline').read_bytes().decode(errors='replace').split('\0')
                if len(args) > 1 and Path(args[0]).name == 'python3' and args[1] in entrypoints:
                    running = True
                    break
            except OSError:
                continue
        try:
            urlopen('http://127.0.0.1:8099/health', timeout=0.2).close()
        except OSError:
            # The socket closes before shutdown finishes. Starting too early
            # makes the service's duplicate-process check skip the new daemon.
            if not running:
                return
        time.sleep(0.1)
    raise RuntimeError('Old companion did not stop')


def rollback(backup):
    backup = Path(backup).resolve()
    if backup.parent != ROOT / 'backups':
        raise ValueError('Choose an installation backup under companion/backups')
    entries = json.loads((backup / 'manifest.json').read_text())
    allowed = {SERVICE, ROOT / 'src/touch_controls.py', ROOT / 'src/touch_server.py'}
    allowed.update(ROOT / 'public/marquee' / name for name in ('pi.html', 'pi.css', 'pi.js', 'pi-controls.js'))
    if {Path(entry['destination']) for entry in entries} not in (allowed, allowed | {ROOT / 'src/game_exit.py'}):
        raise ValueError('Backup does not match the touch-control installation')
    for entry in entries:
        if entry['existed'] and (backup / entry['backup']).resolve().parent != backup:
            raise ValueError('Invalid backup path')
        if entry['existed'] and not (backup / entry['backup']).is_file():
            raise ValueError('Incomplete backup')
    service('stop')
    wait_stopped()
    for entry in entries:
        target = Path(entry['destination'])
        if entry['existed']:
            shutil.copy2(backup / entry['backup'], target)
        else:
            target.unlink(missing_ok=True)
    service('start')
    print(json.dumps({'ok': True, 'restored': str(backup)}))


def main():
    if len(sys.argv) == 3 and sys.argv[1] == '--rollback':
        return rollback(sys.argv[2])
    stage = Path(sys.argv[1]).resolve()
    original = SERVICE.read_text()
    before = 'DAEMON=/userdata/system/companion/src/server.py'
    after = 'DAEMON=/userdata/system/companion/src/touch_server.py'
    if before not in original and after not in original:
        raise RuntimeError('Unrecognized companion service; no changes made')
    for name in ('touch_controls.py', 'touch_server.py', 'game_exit.py'):
        py_compile.compile(str(stage / 'batocera' / name), doraise=True)
    sources = {SERVICE: None}
    for name in ('touch_controls.py', 'touch_server.py', 'game_exit.py'):
        sources[ROOT / 'src' / name] = stage / 'batocera' / name
    for name in ('pi.html', 'pi.css', 'pi.js', 'pi-controls.js'):
        sources[ROOT / 'public' / 'marquee' / name] = stage / 'public' / name
    for source in sources.values():
        if source and not source.is_file():
            raise RuntimeError('Incomplete staging directory')
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    backup = ROOT / 'backups' / ('pi-controls-' + stamp)
    backup.mkdir(parents=True)
    manifest = []
    for index, destination in enumerate(sources):
        entry = {'destination': str(destination), 'existed': destination.exists(), 'backup': str(index)}
        if destination.exists():
            shutil.copy2(destination, backup / str(index))
        manifest.append(entry)
    (backup / 'manifest.json').write_text(json.dumps(manifest, indent=2))
    original_server_hash = hashlib.sha256((ROOT / 'src/server.py').read_bytes()).hexdigest()
    try:
        service('stop')  # Stop using the OLD entrypoint before changing its path.
        wait_stopped()
        for destination, source in sources.items():
            if source:
                shutil.copy2(source, destination)
                destination.chmod(0o644)
        SERVICE.write_text(original.replace(before, after))
        SERVICE.chmod(0o755)
        service('start')
        for _ in range(40):
            try:
                with urlopen('http://127.0.0.1:8099/touch-controls', timeout=1) as reply:
                    status = json.load(reply)
                if status.get('ok'):
                    break
            except OSError:
                time.sleep(0.2)
        else:
            raise RuntimeError('Touch control endpoint did not start')
        assert hashlib.sha256((ROOT / 'src/server.py').read_bytes()).hexdigest() == original_server_hash
        os.sync()
        print(json.dumps({'ok': True, 'backup': str(backup), 'status': status,
                          'original_server_sha256': original_server_hash}, indent=2))
    except Exception:
        service('stop')
        wait_stopped()
        for entry in manifest:
            destination = Path(entry['destination'])
            if entry['existed']:
                shutil.copy2(backup / entry['backup'], destination)
            else:
                destination.unlink(missing_ok=True)
        service('start')
        raise


if __name__ == '__main__':
    main()
