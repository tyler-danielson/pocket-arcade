"""Touchscreen controller status reflects actual imports, not service uptime."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arcaccess.agent import Agent
from arcaccess.controller_status import ControllerStatus, from_usb_free, public_status, read_status
from arcaccess.policy import Policy


class ControllerProbeTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.sysfs = Path(self.directory.name)
        self.status = {'host': '192.0.2.10',
                       'devices': [{'hub_port': '2', 'vid_pid': '0079:0006'},
                                   {'hub_port': '3', 'vid_pid': '0079:0006'}],
                       'resolved_devices': [], 'ports': []}
        for index, socket in enumerate(('2', '3')):
            busid, local = '1-1.2.' + socket, '3-' + str(index + 1)
            self.status['resolved_devices'].append({'hub_port': socket, 'vid_pid': '0079:0006', 'busid': busid})
            self.status['ports'].append({'host': '192.0.2.10', 'service': 3240, 'busid': busid,
                                         'local_busid': local, 'state': 6, 'port': index})
            path = self.sysfs / local
            path.mkdir()
            (path / 'idVendor').write_text('0079\n')
            (path / 'idProduct').write_text('0006\n')

    def test_complete_hub_pair_is_connected(self):
        self.assertEqual(from_usb_free(self.status, self.sysfs),
                         {'state': 'connected', 'connected': 2, 'total': 2})

    def test_legacy_fixed_port_status_is_supported(self):
        status = copy.deepcopy(self.status)
        status['devices'] = status.pop('resolved_devices')
        for device in status['devices']:
            device.pop('hub_port')
        self.assertEqual(from_usb_free(status, self.sysfs)['connected'], 2)

    def test_unresolved_hub_is_connecting(self):
        self.status['resolved_devices'] = []
        self.assertEqual(from_usb_free(self.status, self.sysfs),
                         {'state': 'connecting', 'connected': 0, 'total': 2})

    def test_missing_failed_wrong_identity_and_wrong_owner_are_not_connected(self):
        for change in [{'state': 7}, {'host': '192.0.2.99'}, {'service': 3241}, {'local_busid': '../outside'}]:
            status = copy.deepcopy(self.status)
            status['ports'][1].update(change)
            self.assertEqual(from_usb_free(status, self.sysfs),
                             {'state': 'connecting', 'connected': 1, 'total': 2})
        self.status['ports'].pop()
        self.assertEqual(from_usb_free(self.status, self.sysfs)['connected'], 1)
        (self.sysfs / '3-1' / 'idProduct').write_text('1234')
        self.assertEqual(from_usb_free(self.status, self.sysfs)['connected'], 0)
        (self.sysfs / '3-1' / 'idProduct').unlink()
        self.assertEqual(from_usb_free(self.status, self.sysfs)['connected'], 0)

    def test_duplicate_import_or_local_device_cannot_count_as_two_players(self):
        self.status['ports'][1]['local_busid'] = '3-1'
        self.assertEqual(from_usb_free(self.status, self.sysfs)['connected'], 1)
        self.status['ports'].append(dict(self.status['ports'][0]))
        self.assertLess(from_usb_free(self.status, self.sysfs)['connected'], 2)

    def test_read_only_probe_uses_fixed_status_command_and_timeout(self):
        reply = Mock(stdout=json.dumps(self.status))
        with patch('arcaccess.controller_status.subprocess.run', return_value=reply) as run:
            with patch('arcaccess.controller_status.from_usb_free', return_value={'state': 'connected', 'connected': 2, 'total': 2}):
                self.assertEqual(read_status()['state'], 'connected')
        self.assertEqual(run.call_args.args[0], ['/usr/bin/python3', '/userdata/system/usb-free/client.py', 'status'])
        self.assertEqual(run.call_args.kwargs['timeout'], 2)
        self.assertTrue(run.call_args.kwargs['check'])

    def test_missing_client_timeout_failed_command_or_bad_json_is_unavailable(self):
        for error in [FileNotFoundError(), subprocess.TimeoutExpired('status', 2),
                      subprocess.CalledProcessError(1, 'status')]:
            with patch('arcaccess.controller_status.subprocess.run', side_effect=error):
                self.assertEqual(read_status(), {'state': 'unavailable', 'connected': 0, 'total': 0})
        with patch('arcaccess.controller_status.subprocess.run', return_value=Mock(stdout='not json')):
            self.assertEqual(read_status()['state'], 'unavailable')

    def test_public_payload_contains_only_honest_counts(self):
        self.assertEqual(public_status({'state': 'connected', 'connected': 1, 'total': 2, 'secret': 'hidden'}),
                         {'state': 'connecting', 'connected': 1, 'total': 2})
        for invalid in [None, {}, {'state': 'connected', 'connected': 3, 'total': 2},
                        {'state': 'connected', 'connected': True, 'total': 2}]:
            self.assertEqual(public_status(invalid)['state'], 'unavailable')


class ControllerPropagationTests(unittest.TestCase):
    def setUp(self):
        self.now = 100
        self.good = {'state': 'connected', 'connected': 2, 'total': 2}
        self.clock = lambda: self.now

    def test_cached_status_does_not_run_probe_and_expires_in_two_seconds(self):
        probe = Mock(return_value=self.good)
        monitor = ControllerStatus(self.clock, probe)
        self.assertEqual(monitor.snapshot()['state'], 'unavailable')
        probe.assert_not_called()
        monitor.poll()
        self.assertEqual(monitor.snapshot(), self.good)
        self.now += 2.1
        self.assertEqual(monitor.snapshot(), {'state': 'unavailable', 'connected': 0, 'total': 2})
        probe.assert_called_once()
        probe.return_value = {'state': 'unavailable', 'connected': 0, 'total': 0}
        monitor.poll()
        self.assertEqual(monitor.snapshot()['total'], 2)

    def test_background_monitor_can_stop(self):
        sampled = threading.Event()
        def probe():
            sampled.set()
            return self.good
        monitor = ControllerStatus(self.clock, probe)
        worker = threading.Thread(target=monitor.worker)
        worker.start()
        try:
            self.assertTrue(sampled.wait(1))
        finally:
            monitor.stop()
            worker.join(2)
        self.assertFalse(worker.is_alive())

    def test_agent_sync_returns_cache_without_running_subprocess_or_starting_thread(self):
        views = Mock()
        views.games = {}
        views.preflight.return_value = {'ready': True}
        with patch('arcaccess.agent.threading.Thread') as thread:
            agent = Agent({'enabled': False}, views=views, clock=self.clock)
            thread.assert_not_called()
        agent.controller_status.probe = Mock(return_value=self.good)
        agent.controller_status.poll()
        with patch('arcaccess.controller_status.subprocess.run') as run:
            status = agent.sync({'enabled': False, 'allowed': [], 'epoch': 'e' * 32, 'revision': 1})
            self.assertEqual(status['controllers'], self.good)
            run.assert_not_called()

    def test_policy_offline_or_stale_report_never_keeps_connected_controllers(self):
        store = Mock()
        store.get.side_effect = lambda key: {'admin_password': 'configured', 'enforcement': False,
                                            'idle_seconds': 300}.get(key)
        store.profiles.return_value = []
        policy = Policy(store, self.clock)
        self.assertEqual(policy.state()['controllers']['state'], 'unavailable')
        policy.report({'controllers': self.good, 'playing': None})
        self.assertEqual(policy.state()['controllers'], self.good)
        self.now += 5.1
        self.assertEqual(policy.state()['controllers'], {'state': 'unavailable', 'connected': 0, 'total': 2})
        policy.report({'controllers': self.good, 'playing': None})
        policy.report(None)
        self.assertEqual(policy.state()['controllers'], {'state': 'unavailable', 'connected': 0, 'total': 2})
        policy.report({'playing': None})
        self.assertEqual(policy.state()['controllers']['state'], 'unavailable')


if __name__ == '__main__':
    unittest.main()
