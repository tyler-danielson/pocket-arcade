"""Exercise example configurations through the Pi, Batocera and panel without hardware."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


BRIDGE = Path(__file__).resolve().parents[1]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


pi = load_module('exporter', BRIDGE / 'pi/arcade_autoshare.py')
client = load_module('importer', BRIDGE / 'batocera/client.py')
panel = load_module('monitor', BRIDGE.parent / 'arcade-access/arcaccess/controller_status.py')


def usb_device(root, busid, vid_pid, device_class='00'):
    path = root / busid
    path.mkdir(parents=True, exist_ok=True)
    vendor, product = vid_pid.split(':')
    (path / 'idVendor').write_text(vendor)
    (path / 'idProduct').write_text(product)
    (path / 'bDeviceClass').write_text(device_class)


class ControllerIntegration(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.selection = self.root / 'selection.json'
        self.local = self.root / 'batocera'
        self.runtime = self.root / 'run'
        self.runtime.mkdir()
        self.vhci = self.root / 'vhci_hcd.0'
        self.vhci.mkdir()

    def configure(self, example):
        self.path = BRIDGE / 'batocera' / example
        self.config = pi.validate_config(client.load_config(self.path))

    def attach(self, devices):
        lines = ['hub port sta spd dev sockfd local_busid']
        for index, device in enumerate(devices):
            local_id = f'3-{index + 1}'
            usb_device(self.local, local_id, device['vid_pid'])
            lines.append(f'hs {index:04d} 006 001 00010006 000003 {local_id}')
            (self.runtime / f'port{index}').write_text(
                f"{self.config['host']} {self.config['port']} {device['busid']}\n")
        (self.vhci / 'status').write_text('\n'.join(lines) + '\n')

    def check_panel(self, expected):
        ports = client.read_ports(self.root, self.runtime)
        output = io.StringIO()
        with (patch.object(client, 'SELECTION', self.selection),
              patch.object(client, 'read_ports', return_value=ports),
              patch.object(sys, 'argv', ['client.py', 'status', '--config', str(self.path)]),
              contextlib.redirect_stdout(output)):
            client.main()
        status = json.loads(output.getvalue())
        self.assertEqual(panel.from_usb_free(status, self.local), {
            'state': 'connected' if expected == 2 else 'connecting',
            'connected': expected, 'total': 2,
        })

    def test_fixed_ports_reject_wrong_device_and_foreign_import(self):
        self.configure('arcade.example.json')
        self.attach(pi.resolve_devices(self.config))
        self.check_panel(2)
        usb_device(self.local, '3-1', 'ffff:ffff')
        self.check_panel(1)
        (self.runtime / 'port1').write_text(
            f"192.0.2.99 3240 {self.config['devices'][1]['busid']}\n")
        self.check_panel(0)

    def test_hub_relocation_drops_stale_ports_and_keeps_socket_order(self):
        self.configure('arcade.hub.example.json')
        for hub in ['1-2', '1-4']:
            remote = self.root / hub
            usb_device(remote, hub, self.config['hub']['vid_pid'], '09')
            for device in self.config['devices']:
                usb_device(remote, hub + '.' + device['hub_port'], device['vid_pid'])
            devices = client.validate_selection(self.config, pi.resolve_selection(self.config, remote))
            self.assertEqual([d['busid'] for d in devices], [hub + '.2', hub + '.3'])
            client.save_selection(self.config, devices, self.selection)
            self.check_panel(0)
            self.attach(devices)
            self.check_panel(2)


if __name__ == '__main__':
    unittest.main()
