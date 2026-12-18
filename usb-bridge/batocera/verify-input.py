#!/usr/bin/env python3
"""Observe controller events without grabbing inputs away from EmulationStation."""
import argparse
import json
import os
from pathlib import Path
import select
import struct
import time

from client import ROOT, effective_config, load_config, local_identity, owned, read_ports

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--seconds', type=int, default=300)
parser.add_argument('--output', default=str(ROOT / 'logs/input-verification.json'))
args = parser.parse_args()
config = load_config(ROOT / 'arcade.json')
event = struct.Struct('@llHHi')
started = time.monotonic()
def device_key(device):
    return ('hub-port:' + device['hub_port']) if 'hub_port' in device else device['busid']


devices = {device_key(d): {'axes': {}, 'buttons_pressed': []} for d in config['devices']}
handles = {}
output = Path(args.output)
output.parent.mkdir(exist_ok=True, parents=True)
result = dict(elapsed_seconds=0, devices=devices, passed=False)
try:
    while time.monotonic() - started < args.seconds:
        resolved = effective_config(config)
        selected = {d['busid']: d for d in resolved['devices']}
        mapping = {p['local_busid']: device_key(selected[p['busid']]) for p in read_ports()
                   if owned(p, resolved) and p['state'] == 6
                   and local_identity(p['local_busid']) == selected[p['busid']]['vid_pid']}
        for path in Path('/sys/class/input').glob('event*'):
            resolved = path.resolve()
            busid = next((mapping[parent.name] for parent in resolved.parents
                          if parent.name in mapping), None)
            device_path = '/dev/input/' + path.name
            if busid and device_path not in {data[0] for data in handles.values()}:
                try:
                    fd = os.open(device_path, os.O_RDONLY | os.O_NONBLOCK)
                    handles[fd] = (device_path, busid)
                except OSError:
                    pass
        ready, _, _ = select.select(list(handles), [], [], 1)
        for fd in ready:
            busid = handles[fd][1]
            try:
                data = os.read(fd, event.size * 64)
                if not data:
                    raise OSError('Input removed')
            except OSError:
                os.close(fd)
                del handles[fd]
                continue
            for offset in range(0, len(data) - event.size + 1, event.size):
                _, _, kind, code, value = event.unpack_from(data, offset)
                if kind == 3 and code in (0, 1):
                    axis = devices[busid]['axes'].setdefault(str(code), [value, value])
                    axis[0], axis[1] = min(axis[0], value), max(axis[1], value)
                elif kind == 1 and value == 1:
                    buttons = devices[busid]['buttons_pressed']
                    if code not in buttons:
                        buttons.append(code)
        passed = all(all(high - low >= 64 for low, high in d['axes'].values())
                     and set(d['axes']) == {'0', '1'} and len(d['buttons_pressed']) >= 2
                     for d in devices.values())
        result = dict(elapsed_seconds=round(time.monotonic() - started, 1),
                      devices=devices, passed=passed)
        temporary = output.with_suffix('.tmp')
        temporary.write_text(json.dumps(result, indent=2) + '\n')
        temporary.replace(output)
        if passed:
            break
finally:
    for fd in handles:
        os.close(fd)
print(json.dumps(result, indent=2))
