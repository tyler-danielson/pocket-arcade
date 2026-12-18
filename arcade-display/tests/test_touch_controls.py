import io
import json
from pathlib import Path
import socket
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'batocera'))
from touch_controls import Controls, NetworkCommands, TouchKeyboard, make_handler, running_retroarch


class Keyboard:
    ready = True
    def __init__(self): self.keys = []
    def press(self, code): self.keys.append(code)


class Network:
    def __init__(self): self.sent = []
    def query(self, port): return 'GET_STATUS PLAYING snes,Test Game,crc32=12345678'
    def send(self, port, command): self.sent.append((port, command))


class Exit:
    def __init__(self): self.target = None; self.closed = []; self.available = {}; self.pressed = []
    def inspect(self, game): return self.target
    def close(self, game, target): self.closed.append((game, target))
    def tools(self, game, target): return self.available
    def tap(self, game, target, action):
        self.pressed.append((game, target, action))
        return 'Requested'


class ControlsTest(unittest.TestCase):
    def setUp(self):
        self.state = {'mode': 'game', 'game': {'system': 'snes', 'rom': 'test.sfc', 'name': 'Test'}}
        self.process = {'pid': '42', 'started': '100', 'config': {}, 'config_known': True}
        self.keyboard = Keyboard()
        self.network = Network()
        self.exit = Exit()
        self.controls = Controls(lambda: self.state, self.keyboard, self.network, lambda: self.process, self.exit)
        self.session = self.controls.status()['session']

    def send(self, action, **extra):
        return self.controls.execute({'action': action, 'session': self.session, **extra})

    def test_save_uses_udp_command_without_touching_inputs(self):
        self.assertEqual(self.send('save')[0], 200)
        self.assertEqual(self.network.sent, [(55355, 'SAVE_STATE')])
        self.assertEqual(self.keyboard.keys, [])

    def test_marquee_buttons_use_named_commands_independent_of_key_captions(self):
        self.process['config'].update(rewind_enable='true', ai_service_enable='true',
                                      input_save_state='f3', input_fps_toggle='f2', input_rewind='f11',
                                      input_screenshot='nul', input_exit_emulator='escape')
        self.assertEqual(self.controls.status()['bindings'],
                         {'f3': 'save', 'f2': 'fps', 'f11': 'rewind', 'esc': 'exit'})
        for action, command in [('save','SAVE_STATE'), ('rewind','REWIND'), ('fast_forward','FAST_FORWARD'),
                                ('frame_advance','FRAMEADVANCE'), ('fps','FPS_TOGGLE'),
                                ('translate','AI_SERVICE'), ('screenshot','SCREENSHOT')]:
            with self.subTest(action=action):
                self.controls.last_command = 0
                self.assertEqual(self.send(action, key='F11', cmd='QUIT')[0], 200)
                self.assertEqual(self.network.sent.pop(), (55355, command))
        self.assertFalse(self.keyboard.keys)

    def test_rewind_translation_and_disc_availability(self):
        self.process['config'].update(rewind_enable='false', ai_service_enable='false')
        for action in ('rewind','translate','eject_disc'):
            self.assertNotIn(action, self.controls.status()['actions'])
            self.assertEqual(self.send(action, confirmed=True)[0], 409)
        self.state['game'].update(system='dreamcast', rom='Game.cdi')
        self.session = self.controls.status()['session']
        self.assertEqual(self.send('eject_disc')[0], 400)
        self.assertFalse(self.network.sent)
        self.assertEqual(self.send('eject_disc', confirmed=True)[0], 200)
        self.assertEqual(self.network.sent, [(55355, 'DISK_EJECT_TOGGLE')])

    def test_standalone_tools_only_use_verified_window_and_named_action(self):
        self.standalone()
        self.exit.available = {'screenshot': None}
        self.assertEqual(self.controls.status()['actions'], ['exit', 'screenshot'])
        self.assertEqual(self.send('pause')[0], 409)
        self.assertEqual(self.send('screenshot', key='F11')[0], 200)
        self.assertEqual(self.exit.pressed, [(self.state['game'], self.exit.target, 'screenshot')])
        self.assertFalse(self.network.sent or self.keyboard.keys or self.exit.closed)

    def test_start_uses_current_keyboard_binding_not_a_joystick(self):
        self.process['config']['input_player1_start'] = 'space'
        self.assertEqual(self.send('start')[0], 200)
        self.assertEqual(self.keyboard.keys, [57])
        self.assertEqual(self.network.sent, [])

    def test_disabled_keyboard_binding_cannot_send_default_start(self):
        self.process['config']['input_player1_start'] = 'nul'
        self.assertNotIn('start', self.controls.status()['actions'])
        self.assertEqual(self.send('start')[0], 409)
        self.assertEqual(self.keyboard.keys, [])

    def test_menu_is_not_targeted_when_game_exits(self):
        self.state = {'mode': 'browse', 'game': None}
        self.assertEqual(self.send('exit', confirmed=True)[0], 409)
        self.assertFalse(self.network.sent)

    def test_stale_session_rejected_after_game_or_process_changes(self):
        self.process['started'] = '200'
        self.assertEqual(self.send('load', confirmed=True)[0], 409)
        self.assertFalse(self.network.sent)

    def test_standalone_emulator_is_not_given_retroarch_commands(self):
        self.process = None
        self.assertEqual(self.send('save')[0], 409)
        self.assertFalse(self.network.sent)

    def test_load_reset_and_exit_require_confirmation(self):
        for action in ('load', 'reset', 'exit'):
            self.assertEqual(self.send(action)[0], 400)
        self.assertFalse(self.network.sent)

    def test_retroarch_exit_keeps_its_normal_quit_command(self):
        self.assertEqual(self.send('exit', confirmed=True)[0], 200)
        self.assertEqual(self.network.sent, [(55355, 'QUIT')])
        self.assertFalse(self.exit.closed)

    def standalone(self):
        self.process = None
        self.state = {'mode': 'game', 'game': {'system': 'steam', 'rom': 'King Boo.steam', 'name': 'King Boo'}}
        self.exit.target = {'window': '500', 'pid': '80', 'started': '100', 'launcher': '42', 'launcher_started': '90'}
        self.session = self.controls.status()['session']

    def test_standalone_game_exposes_only_confirmed_exit(self):
        self.standalone()
        self.assertEqual(self.controls.status()['actions'], ['exit'])
        for confirmed in (None, False, 'true', 1):
            self.assertEqual(self.send('exit', confirmed=confirmed)[0], 400)
        self.assertEqual(self.send('save')[0], 409)
        self.assertFalse(self.exit.closed)
        self.assertEqual(self.send('exit', confirmed=True)[0], 200)
        self.assertEqual(self.exit.closed, [(self.state['game'], self.exit.target)])
        self.assertFalse(self.keyboard.keys)
        self.assertFalse(self.network.sent)

    def test_replaced_window_cannot_receive_old_confirmation(self):
        self.standalone()
        self.exit.target = {**self.exit.target, 'window': '501'}
        self.assertEqual(self.send('exit', confirmed=True)[0], 409)
        self.assertFalse(self.exit.closed)

    def test_duplicate_exit_waits_but_allows_a_deliberate_retry(self):
        self.standalone()
        with patch('touch_controls.time.monotonic', return_value=100):
            self.assertEqual(self.send('exit', confirmed=True)[0], 200)
        with patch('touch_controls.time.monotonic', return_value=101):
            self.assertEqual(self.send('exit', confirmed=True)[0], 409)
        with patch('touch_controls.time.monotonic', return_value=106):
            self.assertEqual(self.send('exit', confirmed=True)[0], 200)
        self.assertEqual(len(self.exit.closed), 2)

    def test_game_vanishing_during_exit_fails_without_fallback_keys(self):
        self.standalone()
        self.exit.close = lambda *args: (_ for _ in ()).throw(OSError('Game changed'))
        self.assertEqual(self.send('exit', confirmed=True)[0], 503)
        self.assertFalse(self.keyboard.keys)
        self.assertFalse(self.network.sent)

    def test_unknown_or_malformed_actions_never_dispatch(self):
        for body in (None, [], {'action': []}, {'action': 'QUIT\nRESET'}, {'action': 'RUN_SHELL'}):
            self.assertEqual(self.controls.execute(body)[0], 400)
        self.assertFalse(self.network.sent)

    def test_duplicate_and_concurrent_taps_are_rejected(self):
        self.assertEqual(self.send('save')[0], 200)
        self.assertEqual(self.send('save')[0], 429)
        with self.controls.lock:
            self.assertEqual(self.send('save')[0], 429)
        self.assertEqual(len(self.network.sent), 1)

    def test_offline_emulator_disables_all_controls(self):
        self.network.query = lambda port: (_ for _ in ()).throw(TimeoutError())
        self.assertFalse(self.controls.status()['available'])
        self.assertEqual(self.send('save')[0], 409)

    def test_keyboard_releases_key_even_when_hold_is_interrupted(self):
        keyboard = TouchKeyboard.__new__(TouchKeyboard)
        keyboard.fd = 123
        events = []
        keyboard.emit = lambda *event: events.append(event)
        with patch('touch_controls.time.sleep', side_effect=RuntimeError('interrupted')):
            with self.assertRaises(RuntimeError): keyboard.press(28)
        self.assertEqual(events, [(1, 28, 1), (0, 0, 0), (1, 28, 0), (0, 0, 0)])

    def test_process_read_uses_append_config_and_process_start_time(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            proc = root / '42'; proc.mkdir()
            base = root / 'base.cfg'; base.write_text('input_player1_start = "enter"\n')
            override = root / 'override.cfg'; override.write_text('input_player1_start = "space" # actual binding\n')
            (proc / 'comm').write_text('retroarch\n')
            (proc / 'cmdline').write_bytes(('retroarch\0-c\0' + str(base) + '\0--appendconfig\0' + str(override) + '\0').encode())
            (proc / 'stat').write_text('42 (retroarch) ' + ' '.join(['S'] + ['0'] * 18 + ['1234'] + ['0'] * 30))
            result = running_retroarch(root)
            self.assertEqual(result['started'], '1234')
            self.assertEqual(result['config']['input_player1_start'], 'space')


class TransportTest(unittest.TestCase):
    def test_real_loopback_udp_query_and_single_command(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as listener:
            listener.bind(('127.0.0.1', 0)); listener.settimeout(2)
            received = []
            def respond():
                message, peer = listener.recvfrom(2048); received.append(message)
                listener.sendto(b'GET_STATUS PAUSED snes,test,crc32=0\n', peer)
                received.append(listener.recvfrom(2048)[0])
            thread = threading.Thread(target=respond); thread.start()
            network = NetworkCommands(); port = listener.getsockname()[1]
            self.assertTrue(network.query(port).startswith('GET_STATUS PAUSED'))
            network.send(port, 'SAVE_STATE'); thread.join(timeout=3)
            self.assertFalse(thread.is_alive())
            self.assertEqual(received, [b'GET_STATUS\n', b'SAVE_STATE\n'])

    def test_cross_origin_and_oversized_body_never_execute(self):
        class Bridge:
            def execute(self, body): raise AssertionError('Must not dispatch')
        class Base:
            def _json(self, code, result): return code
            def _route_get(self): return 'existing GET route'
            def _route_post(self): return 'existing POST route'
        Handler = make_handler(Base, Bridge())
        h = Handler(); h.path = '/touch-controls'; h.headers = {
            'X-Arcade-Control': '1', 'Origin': 'http://unrelated.example', 'Host': 'cabinet:8099'}
        self.assertEqual(h._route_post(), 403)
        h.headers = {'X-Arcade-Control': '1', 'Content-Length': '99999', 'Content-Type': 'application/json'}
        self.assertEqual(h._route_post(), 400)
        h.path = '/overrides'
        self.assertEqual(h._route_post(), 'existing POST route')
        self.assertEqual(h._route_get(), 'existing GET route')


if __name__ == '__main__':
    unittest.main()
