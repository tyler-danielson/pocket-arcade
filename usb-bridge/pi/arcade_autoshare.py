#!/usr/bin/env python3
"""Export only the configured cabinet encoders, including after Pi startup."""
import argparse
import json
import logging
import os
from pathlib import Path
import re
import signal
import subprocess
import tempfile
import threading

STOP = threading.Event()
LOG = logging.getLogger('usb-free-arcade')
SYSFS = Path('/sys/bus/usb/devices')
STATE = Path('/run/usb-free/arcade-autoshare.json')
SHARES = Path('/run/usb-free/shares.json')
BUSID = re.compile(r'[0-9]+-[0-9]+(?:\.[0-9]+)*')
USB_ID = re.compile(r'[0-9a-f]{4}:[0-9a-f]{4}')


def validate_config(config):
    devices = config.get('devices')
    if not isinstance(devices, list) or not devices:
        raise ValueError('Expected at least one encoder')
    portable = 'hub' in config
    if portable:
        hub = config['hub']
        if not isinstance(hub, dict) or set(hub) != {'vid_pid'} or not USB_ID.fullmatch(str(hub['vid_pid'])):
            raise ValueError('Expected hub vid_pid')
    seen = set()
    for device in devices:
        if not isinstance(device, dict) or not USB_ID.fullmatch(str(device.get('vid_pid', ''))):
            raise ValueError('Invalid USB identity')
        key, forbidden = ('hub_port', 'busid') if portable else ('busid', 'hub_port')
        value = device.get(key)
        pattern = r'[1-9][0-9]*' if portable else BUSID
        if forbidden in device or not isinstance(value, str) or not re.fullmatch(pattern, value):
            raise ValueError('Invalid or mixed USB port selection')
        if value in seen:
            raise ValueError('Duplicate USB port')
        seen.add(value)
    return config


def identity(path):
    return ':'.join((path / key).read_text().strip() for key in ('idVendor', 'idProduct'))


def fingerprint(path):
    result = {key: (path / name).read_text().strip()
              for key, name in [('vendor_id', 'idVendor'), ('product_id', 'idProduct'), ('devnum', 'devnum')]}
    try:
        result['serial'] = (path / 'serial').read_text().strip() or None
    except FileNotFoundError:
        result['serial'] = None
    return result


def resolve_devices(config, sysfs=SYSFS):
    """Select one matching hub, preserving sockets rather than upstream topology."""
    if 'hub' not in config:
        return config['devices']
    hubs = []
    for path in sysfs.iterdir():
        if not BUSID.fullmatch(path.name):
            continue
        try:
            if ((path / 'bDeviceClass').read_text().strip() == '09'
                    and identity(path) == config['hub']['vid_pid']):
                hubs.append(path.name)
        except FileNotFoundError:
            continue  # Normal while USB is enumerating.
    if len(hubs) != 1:
        raise ValueError('waiting for hub' if not hubs else 'multiple matching hubs; not sharing')
    devices = [dict(busid=hubs[0] + '.' + d['hub_port'], vid_pid=d['vid_pid'])
               for d in config['devices']]
    for device in devices:
        try:
            found = identity(sysfs / device['busid'])
        except FileNotFoundError:
            raise ValueError('waiting for all configured hub encoders') from None
        if found != device['vid_pid']:
            raise ValueError('different device in configured hub socket; not sharing')
    return devices


def resolve_selection(config, sysfs=SYSFS):
    """Read-only live selection for the client's restricted SSH discovery command."""
    validate_config(config)
    if 'hub' not in config:
        raise ValueError('Hub discovery is not configured')
    result = dict(schema_version=1, hub=dict(vid_pid=config['hub']['vid_pid'], busid=None),
                  devices=[], reason='')
    try:
        devices = resolve_devices(config, sysfs)
    except (OSError, ValueError) as error:
        result['reason'] = str(error)
    else:
        result['hub']['busid'] = devices[0]['busid'].rsplit('.', 1)[0]
        result['devices'] = [dict(device, hub_port=selected['hub_port'])
                             for device, selected in zip(devices, config['devices'])]
        result['reason'] = 'selected'
    return result


def helper(*args):
    result = subprocess.run(['/usr/local/bin/usb-free', *args, '--json'],
                            capture_output=True, text=True, timeout=20)
    if result.returncode:
        raise RuntimeError((result.stdout or result.stderr).strip()[-1200:])
    return json.loads(result.stdout)


def read_json(path):
    try:
        value = json.loads(path.read_text())
    except FileNotFoundError:
        return {}
    if not isinstance(value, dict):
        raise ValueError('Invalid ownership record: ' + str(path))
    return value


def valid_fingerprint(value):
    return (isinstance(value, dict)
            and set(value) == {'vendor_id', 'product_id', 'serial', 'devnum'}
            and USB_ID.fullmatch(str(value['vendor_id']) + ':' + str(value['product_id']))
            and (value['serial'] is None or isinstance(value['serial'], str))
            and isinstance(value['devnum'], str) and re.fullmatch(r'[1-9][0-9]*', value['devnum']))


class PortableExports:
    """Remember only this service's export intents, including interrupted binds."""
    def __init__(self, state=STATE, shares=SHARES, sysfs=SYSFS, invoke=helper):
        self.state, self.shares, self.sysfs, self.invoke = state, shares, sysfs, invoke
        if state.is_symlink():
            raise ValueError('Arcade ownership record must not be a symlink')
        self.owned = read_json(state)
        for busid, fingerprints in self.owned.items():
            if (not BUSID.fullmatch(busid) or not isinstance(fingerprints, list)
                    or not 1 <= len(fingerprints) <= 2 or not all(map(valid_fingerprint, fingerprints))):
                raise ValueError('Invalid arcade export ownership record')

    def save(self):
        self.state.parent.mkdir(mode=0o700, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=self.state.parent, delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(self.owned, stream, sort_keys=True)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.replace(temporary, self.state)
        finally:
            temporary.unlink(missing_ok=True)

    def reconcile(self, devices, report):
        wanted = {d['busid'] for d in devices}
        for busid in list(self.owned):
            if busid in wanted:
                continue
            try:
                saved = read_json(self.shares).get(busid)
                if saved is None:
                    del self.owned[busid]
                    self.save()
                    continue
                if saved not in self.owned[busid]:
                    raise RuntimeError('export ownership changed; not releasing')
                try:
                    current = fingerprint(self.sysfs / busid)
                except FileNotFoundError:
                    current = None
                if current is not None and current != saved:
                    raise RuntimeError('device at old port changed; not releasing')
                self.invoke('unshare', busid)
                del self.owned[busid]
                self.save()
                report(busid, 'old export released')
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
                report(busid, 'cleanup pending: ' + str(error))

        for device in devices:
            if STOP.is_set():
                break
            busid = device['busid']
            try:
                before = fingerprint(self.sysfs / busid)
                if before['vendor_id'] + ':' + before['product_id'] != device['vid_pid']:
                    raise RuntimeError('device changed; not sharing')
                saved = read_json(self.shares).get(busid)
                if saved is not None and saved not in self.owned.get(busid, []):
                    raise RuntimeError('port already managed outside hub detection; not taking ownership')
                if saved is None and (self.sysfs / busid / 'driver').resolve().name == 'usbip-host':
                    raise RuntimeError('untracked USB/IP export; not taking ownership')
                # Keep old and intended fingerprints until the helper reports success.
                # A timeout can happen either before or after its own ownership write.
                intent = [saved] if saved is not None and saved != before else []
                self.owned[busid] = intent + [before]
                self.save()
                reply = self.invoke('share', busid, '--expected', device['vid_pid'], '--allow-replug')
                actual = {key: reply['device'][key] for key in before}
                if actual != before:
                    raise RuntimeError('device changed during sharing')
                self.owned[busid] = [actual]
                self.save()
                report(busid, 'exported')
            except (OSError, ValueError, RuntimeError, KeyError, subprocess.SubprocessError) as error:
                report(busid, 'waiting: ' + str(error))


def main():
    config = validate_config(json.loads(Path('/etc/usb-free/arcade.json').read_text()))
    portable = PortableExports() if 'hub' in config else None
    logging.basicConfig(level=logging.INFO, format='%(message)s')
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: STOP.set())
    previous = {}

    def report(busid, state):
        if previous.get(busid) != state:
            LOG.info('%s: %s', busid, state)
            previous[busid] = state

    while not STOP.is_set():
        if portable is not None:
            try:
                devices = resolve_devices(config)
                report('hub', 'selected ' + devices[0]['busid'].rsplit('.', 1)[0])
            except (OSError, ValueError) as error:
                devices = []
                report('hub', str(error))
            portable.reconcile(devices, report)
            STOP.wait(5)
            continue
        for device in config['devices']:
            if STOP.is_set():
                break
            busid = device['busid']
            path = Path('/sys/bus/usb/devices') / busid
            try:
                identity = ':'.join((path / name).read_text().strip()
                                    for name in ('idVendor', 'idProduct'))
                if identity != device['vid_pid']:
                    state = 'different device present; not sharing'
                else:
                    result = subprocess.run([
                        '/usr/local/bin/usb-free', 'share', busid, '--expected',
                        device['vid_pid'], '--allow-replug', '--json'],
                        capture_output=True, text=True, timeout=20)
                    state = ('exported' if result.returncode == 0 else
                             'waiting: ' + (result.stdout or result.stderr).strip()[-1200:])
            except FileNotFoundError:
                state = 'waiting for encoder'
            except (OSError, subprocess.SubprocessError) as error:
                state = 'waiting: ' + str(error)
            report(busid, state)
        STOP.wait(5)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--resolve', action='store_true', help='Print live hub selection without changing USB ownership')
    args = parser.parse_args()
    if args.resolve:
        print(json.dumps(resolve_selection(json.loads(Path('/etc/usb-free/arcade.json').read_text()))))
        raise SystemExit(0)
    import fcntl
    STATE.parent.mkdir(mode=0o700, exist_ok=True)
    metadata = STATE.parent.stat()
    if STATE.parent.is_symlink() or metadata.st_uid != 0 or metadata.st_mode & 0o022:
        raise RuntimeError('Unsafe USB Free runtime directory')
    with (STATE.parent / 'arcade-autoshare.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        main()
