"""Read-only USB Free controller health for the touchscreen status indicator."""
import json
from pathlib import Path
import re
import subprocess
import threading
import time


CLIENT = '/userdata/system/usb-free/client.py'
BUSID = re.compile(r'[0-9]+-[0-9]+(?:\.[0-9]+)*')
USB_ID = re.compile(r'[0-9a-f]{4}:[0-9a-f]{4}')


def unavailable(total=0):
    return {'state': 'unavailable', 'connected': 0, 'total': total}


def public_status(value):
    """Keep only bounded counters and an honest state; never forward diagnostics."""
    if not isinstance(value, dict):
        return unavailable()
    total, connected = value.get('total'), value.get('connected')
    if (type(total) is not int or not 0 <= total <= 128
            or type(connected) is not int or not 0 <= connected <= total
            or value.get('state') not in ('connected', 'connecting', 'unavailable')):
        return unavailable()
    if value['state'] == 'unavailable' or total == 0:
        return unavailable(total)
    state = 'connected' if connected == total else 'connecting'
    return {'state': state, 'connected': connected, 'total': total}


def from_usb_free(status, sysfs=Path('/sys/bus/usb/devices')):
    """Count only configured imports with state 6 and matching local USB IDs."""
    if not isinstance(status, dict):
        raise ValueError('Invalid USB Free status')
    configured, ports = status.get('devices'), status.get('ports')
    if (not isinstance(configured, list) or not 1 <= len(configured) <= 128
            or not isinstance(ports, list) or not isinstance(status.get('host'), str)):
        raise ValueError('Invalid USB Free status')
    total = len(configured)
    resolved = status.get('resolved_devices', configured)
    if not isinstance(resolved, list):
        raise ValueError('Invalid resolved controller selection')
    connected, used_busids, used_local = 0, set(), set()
    for device in configured:
        if not isinstance(device, dict) or not USB_ID.fullmatch(str(device.get('vid_pid', ''))):
            raise ValueError('Invalid configured controller identity')
        key = 'hub_port' if 'hub_port' in device else 'busid'
        matches = [item for item in resolved if isinstance(item, dict)
                   and item.get(key) == device.get(key) and item.get('vid_pid') == device['vid_pid']]
        if len(matches) != 1:
            continue
        busid = matches[0].get('busid')
        if not isinstance(busid, str) or not BUSID.fullmatch(busid) or busid in used_busids:
            continue
        candidates = [port for port in ports if isinstance(port, dict)
                      and port.get('host') == status['host'] and port.get('service') == 3240
                      and port.get('busid') == busid and port.get('state') == 6]
        if len(candidates) != 1:
            continue
        local = candidates[0].get('local_busid')
        if not isinstance(local, str) or not BUSID.fullmatch(local) or local in used_local:
            continue
        try:
            actual = ':'.join((sysfs / local / part).read_text().strip()
                              for part in ('idVendor', 'idProduct'))
        except OSError:
            continue
        if actual == device['vid_pid']:
            connected += 1
            used_busids.add(busid)
            used_local.add(local)
    return {'state': 'connected' if connected == total else 'connecting',
            'connected': connected, 'total': total}


def read_status():
    try:
        result = subprocess.run(['/usr/bin/python3', CLIENT, 'status'],
                                capture_output=True, text=True, timeout=2, check=True)
        return from_usb_free(json.loads(result.stdout))
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        return unavailable()


class ControllerStatus:
    """Background sampling keeps USB subprocesses out of the policy/HTTP lock."""
    def __init__(self, clock=time.monotonic, probe=None):
        self.clock, self.probe = clock, probe or read_status
        self.lock = threading.Lock()
        self.stopped = threading.Event()
        self.value = unavailable()
        self.updated = None

    def poll(self):
        value = public_status(self.probe())
        with self.lock:
            if value['state'] == 'unavailable' and not value['total']:
                value['total'] = self.value['total']
            self.value, self.updated = value, self.clock()

    def snapshot(self):
        with self.lock:
            if self.updated is None or self.clock() - self.updated > 2:
                return unavailable(self.value['total'])
            return dict(self.value)

    def worker(self):
        while not self.stopped.is_set():
            self.poll()
            self.stopped.wait(1)

    def stop(self):
        self.stopped.set()
