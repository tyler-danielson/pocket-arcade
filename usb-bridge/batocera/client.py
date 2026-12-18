#!/usr/bin/env python3
"""Keep only the configured Pi arcade encoders attached to Batocera."""
import argparse
import fcntl
import hashlib
import ipaddress
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import re
import signal
import subprocess
import threading
import time

ROOT = Path(__file__).resolve().parent
PID = Path('/var/run/usb-free-arcade.pid')
LOCK = Path('/var/run/usb-free-arcade.lock')
SELECTION = Path('/run/usb-free-arcade-selection.json')
STOP = threading.Event()
LOG = logging.getLogger('usb-free-arcade')


def load_config(path):
    config = json.loads(Path(path).read_text())
    ipaddress.IPv4Address(config['host'])
    if config.get('port') != 3240 or not config.get('devices'):
        raise ValueError('Expected USB/IP port 3240 and at least one encoder')
    portable = 'hub' in config
    if portable and (not isinstance(config['hub'], dict) or not re.fullmatch(
            r'[0-9a-f]{4}:[0-9a-f]{4}', str(config['hub'].get('vid_pid', '')))):
        raise ValueError('Invalid USB hub identity')
    if portable:
        discovery = config.get('discovery', {})
        if (not re.fullmatch(r'[a-z_][a-z0-9_-]*', str(discovery.get('user', '')))
                or any(not isinstance(discovery.get(key), str)
                       or not discovery[key].startswith('/')
                       or '\n' in discovery[key] or '\r' in discovery[key]
                       for key in ('identity_file', 'known_hosts_file'))):
            raise ValueError('Hub discovery requires an SSH user, private key, and pinned known-hosts file')
        if discovery.get('client', 'openssh') not in ('openssh', 'dropbear'):
            raise ValueError('Unsupported SSH discovery client')
        if (discovery.get('client') == 'dropbear'
                and not discovery['known_hosts_file'].endswith('/.ssh/known_hosts')):
            raise ValueError('Dropbear discovery requires its own HOME/.ssh/known_hosts')
    seen = set()
    for device in config['devices']:
        identity = device['vid_pid']
        key = 'hub_port' if portable else 'busid'
        other_key = 'busid' if portable else 'hub_port'
        busid = device.get(key, '')
        pattern = r'[1-9][0-9]*' if portable else r'[0-9]+-[0-9]+(?:\.[0-9]+)*'
        if other_key in device or not isinstance(busid, str) or not re.fullmatch(pattern, busid):
            raise ValueError('Invalid or mixed USB device selection')
        if not re.fullmatch(r'[0-9a-f]{4}:[0-9a-f]{4}', identity):
            raise ValueError('Invalid USB vendor/product ID')
        if busid in seen:
            raise ValueError('Duplicate USB bus ID')
        seen.add(busid)
    return config


def usbip(*args):
    result = subprocess.run([str(ROOT / 'bin/usbip'), *args],
                            capture_output=True, text=True, timeout=12)
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout).strip()[-1200:])
    return result.stdout


def read_ports(sysfs=Path('/sys/devices/platform'), runtime=Path('/run/vhci_hcd')):
    ports = []
    for status in sysfs.glob('vhci_hcd.*/status*'):
        for line in status.read_text().splitlines()[1:]:
            fields = line.split()
            if len(fields) != 7:
                continue
            port, state = int(fields[1]), int(fields[2])
            if state == 4:  # VDEV_ST_NULL: runtime metadata may be stale.
                continue
            record = runtime / ('port' + str(port))
            try:
                host, service, busid = record.read_text().split()
            except (OSError, ValueError):
                continue
            ports.append(dict(port=port, state=state, local_busid=fields[6],
                              host=host, service=int(service), busid=busid))
    return ports


def owned(port, config):
    return (port['host'] == config['host'] and port['service'] == config['port']
            and port['busid'] in {d.get('busid') for d in config['devices']})


def local_identity(busid):
    path = Path('/sys/bus/usb/devices') / busid
    try:
        return ':'.join((path / name).read_text().strip()
                        for name in ('idVendor', 'idProduct'))
    except OSError:
        return None


def exports(output):
    return dict(re.findall(r'^\s*([0-9]+-[0-9]+(?:\.[0-9]+)*):.*'
                           r'\(([0-9a-f]{4}:[0-9a-f]{4})\)\s*$', output, re.M))


def config_fingerprint(config):
    return hashlib.sha256(json.dumps(config, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def validate_selection(config, manifest):
    """Accept only the Pi's authoritative, complete hub/socket selection."""
    if not isinstance(manifest, dict) or manifest.get('schema_version') != 1:
        raise ValueError('Invalid Pi hub discovery manifest')
    devices = manifest.get('devices')
    hub = manifest.get('hub')
    if devices == []:
        if hub is not None and (not isinstance(hub, dict)
                                or hub.get('vid_pid') != config['hub']['vid_pid']):
            raise ValueError('Pi hub discovery configuration does not match this client')
        return []
    if (not isinstance(hub, dict) or hub.get('vid_pid') != config['hub']['vid_pid']
            or not isinstance(hub.get('busid'), str)
            or not re.fullmatch(r'[0-9]+-[0-9]+(?:\.[0-9]+)*', hub['busid'])):
        raise ValueError('Pi selected an unexpected USB hub')
    expected = [dict(d, busid=hub['busid'] + '.' + d['hub_port']) for d in config['devices']]
    if devices != expected:
        raise ValueError('Pi hub ports or controller identities do not match this client')
    return devices


def discover(config):
    discovery = config['discovery']
    environment = os.environ.copy()
    environment.pop('SSH_AUTH_SOCK', None)
    environment.pop('DROPBEAR_PASSWORD', None)
    command = ['ssh', '-T', '-p', '22', '-o', 'BatchMode=yes',
               '-o', 'PasswordAuthentication=no', '-o', 'StrictHostKeyChecking=yes']
    if discovery.get('client', 'openssh') == 'dropbear':
        # Dropbear uses HOME/.ssh/known_hosts and ignores OpenSSH's custom-file
        # option. Isolate HOME rather than accidentally consulting another pin.
        environment['HOME'] = str(Path(discovery['known_hosts_file']).parent.parent)
    else:
        command.extend(['-F', '/dev/null', '-o', 'IdentitiesOnly=yes', '-o', 'ConnectTimeout=5',
                        '-o', 'GlobalKnownHostsFile=/dev/null',
                        '-o', 'UserKnownHostsFile=' + discovery['known_hosts_file']])
    command.extend(['-i', discovery['identity_file'], discovery['user'] + '@' + config['host'],
                    '/usr/bin/python3 /usr/local/libexec/usb-free-arcade-autoshare.py --resolve'])
    result = subprocess.run(command, stdin=subprocess.DEVNULL, env=environment,
                            capture_output=True, text=True, timeout=8)
    if result.returncode:
        raise RuntimeError('Pi hub discovery unavailable: ' + result.stderr.strip()[-600:])
    return validate_selection(config, json.loads(result.stdout))


def effective_config(config, path=None):
    """Return only exact paths previously selected by this configured importer."""
    if 'hub' not in config:
        return config
    path = SELECTION if path is None else Path(path)
    empty = dict(config, devices=[])
    try:
        receipt = json.loads(path.read_text())
    except FileNotFoundError:
        return empty
    if not isinstance(receipt, dict) or receipt.get('fingerprint') != config_fingerprint(config):
        raise ValueError('Controller selection belongs to another configuration; inspect before replacing it')
    devices = receipt.get('devices', [])
    if devices:
        try:
            parent = devices[0]['busid'].rsplit('.', 1)[0]
            validate_selection(config, dict(schema_version=1,
                               hub=dict(vid_pid=config['hub']['vid_pid'], busid=parent), devices=devices))
        except (IndexError, KeyError, TypeError, AttributeError, ValueError) as error:
            raise ValueError('Invalid saved controller selection') from error
    elif devices != []:
        raise ValueError('Invalid saved controller selection')
    return dict(config, devices=devices)


def save_selection(config, devices, path=None):
    path = SELECTION if path is None else Path(path)
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_text(json.dumps(dict(fingerprint=config_fingerprint(config), devices=devices)) + '\n')
    os.chmod(temporary, 0o600)
    temporary.replace(path)


class HubClient:
    """Keep the portable pair together, retaining exact ownership across restart."""

    def __init__(self, config, state_path=None):
        self.config = config
        self.state_path = state_path
        self.selected = effective_config(config, state_path)
        self.pending_since = None

    def clear(self):
        # Do not discard the receipt if a detach fails: retry that ownership.
        release(self.selected)
        if any(owned(port, self.selected) for port in read_ports()):
            raise RuntimeError('Waiting for old controller imports to detach')
        save_selection(self.config, [], self.state_path)
        self.selected = dict(self.config, devices=[])
        self.pending_since = None

    def step(self):
        # A failed SSH read leaves healthy existing imports alone. A valid empty
        # manifest explicitly revokes selection (missing/ambiguous/wrong hub).
        devices = discover(self.config)
        if not devices:
            self.clear()
            return 'waiting for the complete controller hub'
        if devices != self.selected['devices']:
            self.clear()
            candidate = dict(self.config, devices=devices)
            # Existing imports without our receipt belong to another invocation.
            if any(owned(port, candidate) for port in read_ports()):
                raise RuntimeError('Matching controller imports are already owned elsewhere')
            advertised = exports(usbip('list', '--remote=' + self.config['host']))
            if any(advertised.get(d['busid']) != d['vid_pid'] for d in devices):
                return 'waiting for the selected controller exports'
            save_selection(self.config, devices, self.state_path)
            self.selected = candidate

        ports = [p for p in read_ports() if owned(p, self.selected)]
        expected = {d['busid']: d['vid_pid'] for d in devices}
        healthy = (len(ports) == len(devices)
                   and len({p['busid'] for p in ports}) == len(devices)
                   and all(p['state'] == 6 and local_identity(p['local_busid']) == expected[p['busid']]
                           for p in ports))
        if healthy:
            self.pending_since = None
            return 'connected: ' + ', '.join(d['busid'] for d in devices)
        failed = any(p['state'] == 7 or local_identity(p['local_busid']) not in
                     (None, expected[p['busid']]) for p in ports)
        if self.pending_since is None and any(p['state'] != 7 and local_identity(p['local_busid']) is None
                                             for p in ports):
            self.pending_since = time.monotonic()
        if self.pending_since is not None and not failed and time.monotonic() - self.pending_since < 25:
            return 'waiting for controller enumeration'

        # Reattach the complete pair in socket order after partial hotplug too.
        # This avoids keeping P2 in the first free virtual slot while P1 returns.
        release(self.selected)
        if any(owned(port, self.selected) for port in read_ports()):
            return 'waiting for old controller imports to detach'
        advertised = exports(usbip('list', '--remote=' + self.config['host']))
        if any(advertised.get(d['busid']) != d['vid_pid'] for d in devices):
            self.pending_since = None
            return 'waiting for the selected controller exports'
        self.pending_since = time.monotonic()
        try:
            for device in devices:
                if STOP.is_set():
                    return 'stopping'
                usbip('attach', '--remote=' + self.config['host'], '--busid=' + device['busid'])
        except (OSError, RuntimeError, subprocess.SubprocessError):
            # A half-attached pair must not silently establish reversed order.
            release(self.selected)
            self.pending_since = None
            raise
        return 'attached: ' + ', '.join(d['busid'] for d in devices)


def release(config):
    errors = []
    for port in read_ports():
        if owned(port, config):
            try:
                usbip('detach', '--port=' + str(port['port']))
                LOG.info('Released %s (port %s)', port['busid'], port['port'])
            except (OSError, RuntimeError, subprocess.SubprocessError) as error:
                LOG.error('Could not release %s: %s', port['busid'], error)
                errors.append(str(error))
    if errors:
        raise RuntimeError('; '.join(errors))


def run_fixed(config):
    subprocess.run(['modprobe', 'vhci_hcd'], check=True, timeout=12)
    previous, pending = {}, {}

    def report(busid, message):
        if previous.get(busid) != message:
            LOG.info('%s: %s', busid, message)
            previous[busid] = message

    while not STOP.is_set():
        try:
            ports = [p for p in read_ports() if owned(p, config)]
            advertised = None
            for device in config['devices']:
                if STOP.is_set():
                    break
                busid = device['busid']
                attached = [p for p in ports if p['busid'] == busid]
                if attached:
                    port = attached[0]
                    identity = local_identity(port['local_busid'])
                    if port['state'] == 6 and identity == device['vid_pid']:
                        report(busid, 'connected')
                        pending.pop(busid, None)
                        continue
                    pending.setdefault(busid, time.monotonic())
                    wrong_device = identity is not None and identity != device['vid_pid']
                    if wrong_device or port['state'] == 7 or time.monotonic() - pending[busid] > 25:
                        usbip('detach', '--port=' + str(port['port']))
                        report(busid, 'released failed or unexpected device; waiting')
                        pending.pop(busid, None)
                    continue
                pending.pop(busid, None)
                try:
                    if advertised is None:
                        advertised = exports(usbip('list', '--remote=' + config['host']))
                    if advertised.get(busid) != device['vid_pid']:
                        report(busid, 'waiting for the expected encoder on the Pi')
                        continue
                    usbip('attach', '--remote=' + config['host'], '--busid=' + busid)
                    report(busid, 'attached; waiting for enumeration')
                except (OSError, RuntimeError, subprocess.SubprocessError) as error:
                    report(busid, 'waiting: ' + str(error))
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            report('client', 'waiting: ' + str(error))
        STOP.wait(5)


def run(config):
    if 'hub' not in config:
        return run_fixed(config)
    subprocess.run(['modprobe', 'vhci_hcd'], check=True, timeout=12)
    client = HubClient(config)
    previous = None
    while not STOP.is_set():
        try:
            state = client.step()
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            state = 'waiting: ' + str(error)
        if state != previous:
            LOG.info('hub: %s', state)
            previous = state
        STOP.wait(5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['run', 'status', 'detach'])
    parser.add_argument('--config', default=str(ROOT / 'arcade.json'))
    args = parser.parse_args()
    config = load_config(args.config)
    if args.action == 'status':
        resolved = effective_config(config)
        print(json.dumps(dict(host=config['host'], devices=config['devices'],
                              resolved_devices=resolved['devices'],
                              ports=[p for p in read_ports() if owned(p, resolved)]), indent=2))
        return
    (ROOT / 'logs').mkdir(exist_ok=True)
    handler = RotatingFileHandler(ROOT / 'logs/client.log', maxBytes=262144, backupCount=2)
    handler.setFormatter(logging.Formatter('%(asctime)s %(message)s'))
    LOG.addHandler(handler)
    LOG.setLevel(logging.INFO)
    with LOCK.open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.action == 'detach':
            if 'hub' in config:
                HubClient(config).clear()
            else:
                release(config)
            return
        PID.write_text(str(os.getpid()) + '\n')
        for sig in (signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, lambda *_: STOP.set())
        try:
            LOG.info('Starting arcade client for %s', config['host'])
            run(config)
        finally:
            try:
                if 'hub' in config:
                    HubClient(config).clear()
                else:
                    release(config)
            finally:
                PID.unlink(missing_ok=True)
                LOG.info('Arcade client stopped')


if __name__ == '__main__':
    main()
