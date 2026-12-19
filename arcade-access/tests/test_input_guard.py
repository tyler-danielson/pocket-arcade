"""Input locking owns only configured gamepads and releases after a safe unlock."""
import errno
from io import BytesIO
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arcaccess.agent import Agent, serve
from arcaccess.input_guard import EVIOCGRAB, InputGuard, LinuxInput, node_identity, read_ioctl


class Backend:
    def __init__(self):
        self.inventory = {'event11': {'generation': 1}, 'event12': {'generation': 1}}
        self.opened = {}
        self.calls = []
        self.held = set()
        self.failure = None
        self.sequence = 0

    def targets(self):
        return dict(self.inventory)

    def alive(self, handle, target):
        return handle in self.opened

    def grab(self, target):
        if self.failure:
            raise OSError(self.failure)
        self.sequence += 1
        self.opened[self.sequence] = target
        self.calls.append(('grab', self.sequence))
        return self.sequence

    def drain(self, handle):
        pass

    def neutral(self, handle):
        return handle not in self.held

    def release(self, handle):
        self.calls.append(('release', handle))
        del self.opened[handle]


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.now = 100
        self.backend = Backend()
        self.guard = InputGuard(self.backend, lambda: self.now)

    def test_locked_pair_is_grabbed_once_and_held_while_inputs_are_pressed(self):
        self.assertEqual(self.guard.step('block')['state'], 'blocked')
        self.backend.held = {1, 2}
        self.guard.step('block')
        self.assertEqual(self.backend.calls, [('grab', 1), ('grab', 2)])
        self.assertEqual(self.guard.snapshot()['grabbed'], 2)

    def test_unlock_waits_for_all_buttons_and_axes_to_remain_neutral(self):
        self.guard.step('block')
        self.backend.held = {2}
        self.assertEqual(self.guard.step('release')['state'], 'releasing')
        self.now += 20
        self.assertEqual(self.guard.step('release')['grabbed'], 2)
        self.backend.held.clear()
        self.guard.step('release')
        self.now += .2
        self.assertEqual(self.guard.step('release')['state'], 'released')
        self.assertEqual(self.backend.opened, {})
        self.guard.step('release')
        self.assertEqual(len(self.backend.calls), 4)

    def test_reconnect_and_reused_event_node_get_new_verified_grabs(self):
        self.guard.step('block')
        self.backend.inventory.pop('event11')
        self.guard.step('block')
        self.assertNotIn(1, self.backend.opened)
        self.backend.inventory['event11'] = {'generation': 2}
        self.guard.step('block')
        self.assertEqual(self.guard.snapshot()['grabbed'], 2)
        self.assertEqual(self.backend.opened[3], {'generation': 2})

    def test_grab_failure_never_claims_ready_and_recovers(self):
        self.backend.failure = 'device busy'
        state = self.guard.step('block')
        self.assertFalse(state['ready'])
        self.assertEqual(state['state'], 'error')
        self.assertIn('device busy', state['error'])
        self.backend.failure = None
        self.assertTrue(self.guard.step('block')['ready'])

    def test_inventory_failure_retains_existing_grabs(self):
        self.guard.step('block')
        with patch.object(self.backend, 'targets', side_effect=OSError('selection unreadable')):
            state = self.guard.step('block')
        self.assertFalse(state['ready'])
        self.assertEqual(state['grabbed'], 2)

    def test_running_game_bypass_releases_immediately_even_when_held(self):
        self.guard.step('block')
        self.backend.held = {1, 2}
        self.assertEqual(self.guard.step('bypass')['state'], 'released')
        self.assertEqual(self.backend.opened, {})

    def test_stale_guard_health_is_never_ready(self):
        self.guard.step('block')
        self.now += 2
        self.assertFalse(self.guard.snapshot()['ready'])


class LinuxBackendTests(unittest.TestCase):
    def test_discovery_ignores_unconfigured_usb_and_failed_import(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            usb, dev = root / 'usb', root / 'dev'
            dev.mkdir()
            nodes = []
            for local, event in [('3-1', 'event11'), ('3-2', 'event12'), ('4-1', 'event13')]:
                folder = usb / local
                node = folder / 'input' / event
                node.mkdir(parents=True)
                nodes.append(node)
                (folder / 'idVendor').write_text('0079')
                (folder / 'idProduct').write_text('0006')
                (folder / 'devnum').write_text('5')
                (dev / event).write_bytes(b'')
            inputs = Mock()
            inputs.glob.return_value = nodes
            backend = LinuxInput(usb, inputs, dev)
            selected = {'devices': [{'busid': '1-1.2.2', 'vid_pid': '0079:0006'},
                                    {'busid': '1-1.2.3', 'vid_pid': '0079:0006'}]}
            ports = [{'busid': '1-1.2.2', 'local_busid': '3-1', 'state': 6},
                     {'busid': '1-1.2.3', 'local_busid': '3-2', 'state': 7}]
            with patch.object(backend, 'status', return_value=(selected, ports)):
                targets = backend.targets()
            self.assertEqual(list(targets), [str(dev / 'event11')])

    def test_open_rechecks_usb_identity_and_rejects_keyboard_interfaces(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'event11'
            path.write_bytes(b'')
            stat = path.stat()
            target = {'path': str(path), 'node': node_identity(stat),
                      'identity': '0079:0006'}
            backend = LinuxInput()
            def ioctl(handle, request, buffer):
                if request == read_ioctl(0x02, 8):
                    buffer[:] = struct.pack('HHHH', 3, 0x79, 6, 1)
                elif request == read_ioctl(0x21, 96):
                    buffer[36] = 1
                return 0
            with patch.object(backend, 'alive', return_value=True), patch('arcaccess.input_guard.fcntl') as api, \
                    patch.object(os, 'O_NONBLOCK', getattr(os, 'O_NONBLOCK', 0), create=True):
                api.ioctl.side_effect = ioctl
                handle = backend.grab(target)
                backend.release(handle)
                self.assertIn(EVIOCGRAB, [call.args[1] for call in api.ioctl.call_args_list])
                def keyboard(handle, request, buffer):
                    ioctl(handle, request, buffer)
                    if request == read_ioctl(0x21, 96):
                        buffer[3] = 1
                api.ioctl.reset_mock()
                api.ioctl.side_effect = keyboard
                with self.assertRaisesRegex(OSError, 'gamepad-only'):
                    backend.grab(target)
                self.assertNotIn(EVIOCGRAB, [call.args[1] for call in api.ioctl.call_args_list])

    def test_neutral_uses_buttons_sticks_and_hat_but_not_unused_axes(self):
        backend = LinuxInput()
        values, pressed = {0: 127, 1: 127, 16: 0, 17: 0}, [False]
        queried = []
        def ioctl(handle, request, buffer):
            if request == read_ioctl(0x18, 96):
                buffer[36] = int(pressed[0])
                return
            code = (request & 255) - 0x40
            queried.append(code)
            if code not in values:
                raise OSError(errno.EINVAL, 'no axis')
            low, high = (0, 255) if code < 16 else (-1, 1)
            buffer[:] = struct.pack('iiiiii', values[code], low, high, 0, 0, 0)
        with patch('arcaccess.input_guard.fcntl') as api:
            api.ioctl.side_effect = ioctl
            self.assertTrue(backend.neutral(1))
            values[0] = 0
            self.assertFalse(backend.neutral(1))
            values[0], values[16] = 127, 1
            self.assertFalse(backend.neutral(1))
            values[16], pressed[0] = 0, True
            self.assertFalse(backend.neutral(1))
        self.assertEqual(set(queried), {0, 1, 16, 17})


class StopLoop(BaseException):
    pass


class AgentGuardTests(unittest.TestCase):
    def setUp(self):
        self.now = 100
        self.backend = Backend()
        self.guard = InputGuard(self.backend, lambda: self.now)
        self.views = Mock()
        self.views.games = {'g': {'id': 'g', 'system': 'nes'}}
        self.views.preflight.return_value = {'ready': True}
        self.agent = Agent({'enabled': True}, self.views, lambda: self.now, input_guard=self.guard)
        self.body = {'epoch': 'e' * 32, 'revision': 1, 'enabled': True, 'allowed': ['g'],
                     'context': {'kind': 'profile', 'target': 'kid'}}

    def test_home_browsing_isolates_both_pads_without_launch_permission(self):
        self.agent.home = Mock()
        self.agent.home.browsing.return_value = True
        self.agent.step_input_guard()
        self.now += .2
        state = self.agent.step_input_guard()
        self.assertEqual(state['grabbed'], 2, 'ES must not receive the home button press')
        self.assertTrue(state['ready'])
        self.assertFalse(self.agent.permission('g'))
        self.agent.home.browsing.return_value = False
        self.assertEqual(self.agent.input_mode(), 'block')
        self.agent.home.browsing.return_value = True
        self.agent.transitioning = True
        self.assertEqual(self.agent.input_mode(), 'block')

    def test_home_holds_pads_through_unlock_until_game_registers(self):
        self.agent.home = Mock()
        self.agent.home.browsing.return_value = True
        self.agent.step_input_guard()
        self.now += .2
        self.agent.sync(self.body)
        self.agent.applied = [self.body['epoch'], 1]
        self.assertEqual(self.agent.step_input_guard()['grabbed'], 2)
        self.assertTrue(self.agent.permission('g'))
        self.assertEqual(self.agent.status()['applied'], self.agent.applied)
        self.assertFalse(self.agent.permission('other'))
        self.agent.registered = {'game': 'g'}
        self.assertEqual(self.agent.step_input_guard()['grabbed'], 0)
        self.agent.registered = None
        self.assertEqual(self.agent.step_input_guard()['grabbed'], 2)

    def test_startup_and_transition_block_until_valid_applied_unlock(self):
        self.assertEqual(self.agent.input_mode(), 'block')
        self.agent.sync(self.body)
        self.guard.step('block')
        self.assertEqual(self.agent.input_mode(), 'block')
        self.agent.applied = [self.body['epoch'], 1]
        self.assertEqual(self.agent.input_mode(), 'release')
        self.guard.step('release')
        self.assertFalse(self.agent.permission('g'))
        self.assertIsNone(self.agent.status()['applied'])
        self.now += .2
        self.guard.step(self.agent.input_mode())
        self.assertTrue(self.agent.permission('g'))
        self.agent.transitioning = True
        self.assertEqual(self.agent.input_mode(), 'block')

    def test_expired_lease_blocks_menu_but_never_running_or_registered_game(self):
        self.agent.sync(self.body)
        self.agent.applied = [self.body['epoch'], 1]
        self.now += 10
        self.assertEqual(self.agent.input_mode(), 'block')
        self.agent.playing = {'name': 'Current game'}
        self.assertEqual(self.agent.input_mode(), 'bypass')
        self.agent.playing, self.agent.registered = None, {'pid': 123}
        self.assertEqual(self.agent.input_mode(), 'bypass')
        self.agent.registered = None
        self.agent.config['enabled'] = False
        self.assertEqual(self.agent.input_mode(), 'bypass')

    def test_forced_transition_grab_never_overrides_registered_game(self):
        self.agent.registered = {'pid': 123}
        self.agent.step_input_guard(force_block=True)
        self.assertEqual(self.backend.calls, [])
        self.assertEqual(self.guard.snapshot()['state'], 'released')

    def test_startup_query_failures_do_not_grab_or_serve_before_existing_game_is_verified(self):
        self.views.games['g'].update(path='/userdata/roms/nes/game.nes', name='Existing game')
        running = BytesIO(json.dumps({'path': '/userdata/roms/nes/game.nes'}).encode())
        server = Mock()
        server.serve_forever.side_effect = StopLoop
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.views.root = root
            (root / 'config.json').write_text(json.dumps({'enabled': True, 'key': '00' * 32}))
            with patch('arcaccess.agent.ROOT', root), patch('arcaccess.agent.Agent', return_value=self.agent), \
                    patch('arcaccess.agent.GameLibrary') as library, \
                    patch('arcaccess.agent.threading.Thread') as thread, \
                    patch('arcaccess.agent.ThreadingHTTPServer') as http, \
                    patch('arcaccess.agent.companion', side_effect=[OSError('not ready'), OSError('still unavailable'),
                                                                  {'available': True, 'session': 'running-game'}]) as query, \
                    patch('arcaccess.agent.urllib.request.urlopen', return_value=running), \
                    patch('arcaccess.agent.time.sleep') as sleep:
                def retry(_):
                    self.assertEqual(self.backend.calls, [])
                    self.assertEqual(self.guard.snapshot()['state'], 'starting')
                    http.assert_not_called()
                    thread.assert_not_called()
                sleep.side_effect = retry
                def open_http(*args):
                    self.assertEqual(query.call_count, 3)
                    self.assertEqual(self.agent.playing['name'], 'Existing game')
                    self.assertEqual(self.guard.snapshot()['state'], 'released')
                    self.assertEqual(self.backend.calls, [])
                    return server
                http.side_effect = open_http
                with self.assertRaises(StopLoop):
                    serve()
                self.assertEqual(sleep.call_count, 2)
                http.assert_called_once()
            self.assertEqual(thread.call_count, 9)
            thread.assert_any_call(target=library.return_value.work, daemon=True)
            thread.assert_any_call(target=library.return_value.media.work, daemon=True)
            library.return_value.stop.assert_called_once_with()
        self.assertTrue(self.guard.stopped.is_set())

    def test_view_transition_happens_only_after_successful_grab(self):
        self.agent.sync(dict(self.body, allowed=[]))
        seen = []
        self.views.transition.side_effect = lambda *a, **k: seen.append(self.guard.snapshot())
        systems = BytesIO(json.dumps([{'name': 'arcade_access'}]).encode())
        with patch.object(self.agent, 'poll_game'), patch('arcaccess.agent.urllib.request.urlopen', return_value=systems), \
                patch('arcaccess.agent.time.sleep', side_effect=StopLoop):
            with self.assertRaises(StopLoop):
                self.agent.worker()
        self.assertEqual(seen[0]['state'], 'blocked')
        self.assertEqual(seen[0]['grabbed'], 2)

    def test_failed_grab_prevents_transition_and_applied_ready_claim(self):
        self.agent.sync(dict(self.body, allowed=[]))
        self.backend.failure = 'already grabbed elsewhere'
        with patch.object(self.agent, 'poll_game'), patch('arcaccess.agent.time.sleep', side_effect=StopLoop):
            with self.assertRaises(StopLoop):
                self.agent.worker()
        self.views.transition.assert_not_called()
        self.assertFalse(self.agent.permission('g'))
        self.assertIsNone(self.agent.status()['applied'])
        self.assertFalse(self.agent.status()['preflight']['ready'])
        self.assertIn('already grabbed', self.agent.status()['error'])


if __name__ == '__main__':
    unittest.main()
