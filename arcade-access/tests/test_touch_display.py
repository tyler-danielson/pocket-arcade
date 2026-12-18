"""Physical panel sleep cannot affect game authorization or remote browsers."""
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch
import urllib.error
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arcaccess.server import App, handler_for
from arcaccess.touch_display import Backlight, TouchDisplay


class FakeBacklight:
    def __init__(self, level=173, maximum=255):
        self.level, self.maximum = level, maximum
        self.writes = []
        self.failed = False

    def read(self):
        if self.failed:
            raise OSError('missing display')
        return self.maximum, self.level

    def write(self, value):
        if self.failed:
            raise OSError('missing display')
        self.writes.append(value)
        self.level = value


class BacklightTests(unittest.TestCase):
    def test_wrong_driver_never_writes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/'device'/'driver').mkdir(parents=True)
            (root/'brightness').write_text('140')
            with patch('arcaccess.touch_display.BACKLIGHT', root):
                with self.assertRaises(OSError):
                    Backlight().write(0)
            self.assertEqual((root/'brightness').read_text(), '140')

    def test_verified_driver_writes_only_bounded_integer(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, value in [('brightness','140'), ('max_brightness','255'), ('type','raw')]:
                (root/name).write_text(value)
            original = Path.resolve
            def resolve(path, **kwargs):
                return Path('/sys/bus/i2c/drivers/rpi_touchscreen_attiny') if path.name == 'driver' else original(path, **kwargs)
            with patch('arcaccess.touch_display.BACKLIGHT', root), patch.object(Path, 'resolve', resolve):
                for invalid in (-1, 256, True, 1.0):
                    with self.assertRaises(ValueError):
                        Backlight().write(invalid)
                Backlight().write(0)
            self.assertEqual((root/'brightness').read_text(), '0\n')


class DisplayTests(unittest.TestCase):
    def setUp(self):
        self.now = 100
        self.backend = FakeBacklight()
        self.display = TouchDisplay(self.backend, lambda: self.now)

    def test_startup_preserves_nonzero_brightness_and_recovers_zero(self):
        self.assertTrue(self.display.start()['awake'])
        self.assertEqual(self.backend.writes, [])
        self.backend.level = 0
        second = TouchDisplay(self.backend)
        second.start()
        self.assertEqual(self.backend.writes, [255])

    def test_sleep_and_wake_restore_brightness_without_repeated_heartbeat_writes(self):
        self.display.start()
        self.display.request(False)
        for _ in range(10):
            self.now += 1
            self.display.request(False)
            self.display.tick()
        self.assertEqual(self.backend.writes, [0])
        self.assertFalse(self.display.status()['awake'])
        self.display.request(True)
        self.display.request(True)
        self.assertEqual(self.backend.writes, [0, 173])

    def test_watchdog_restores_screen_after_missing_page_heartbeat(self):
        self.display.request(False)
        self.now += 5
        self.display.tick()
        self.assertFalse(self.display.status()['awake'])
        self.now += .01
        self.display.tick()
        self.assertTrue(self.display.status()['awake'])
        self.assertEqual(self.backend.level, 173)

    def test_shutdown_wakes_and_late_requests_cannot_blank_again(self):
        self.display.request(False)
        self.display.stop()
        self.assertTrue(self.display.request(False)['awake'])
        self.assertEqual(self.backend.writes, [0,173])

    def test_missing_or_failed_hardware_is_unavailable_and_recovers_awake(self):
        self.backend.failed = True
        self.assertEqual(self.display.request(False), {'available':False,'awake':True})
        self.backend.failed = False
        self.display.tick()
        self.assertEqual(self.display.status(), {'available':True,'awake':True})

    def test_only_boolean_request_is_allowed(self):
        for value in (0, 1, None, 'false', {}, []):
            with self.assertRaises(ValueError):
                self.display.request(value)
        self.assertEqual(self.backend.writes, [])


class RouteTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.backend = FakeBacklight()
        self.display = TouchDisplay(self.backend)
        self.display.start()
        self.app = App(self.temporary.name, {'agent':'http://127.0.0.1:1','key':'00'*32},
                       rpc=Mock(), touch_display=self.display)
        self.addCleanup(self.app.store.db.close)
        self.app.policy.activity = Mock()
        self.handler = handler_for(self.app)
        self.server = ThreadingHTTPServer(('127.0.0.1',0),self.handler)
        threading.Thread(target=self.server.serve_forever,daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.url = 'http://127.0.0.1:'+str(self.server.server_port)

    def request(self, body=None, **headers):
        defaults = {'Content-Type':'application/json','X-Arcade-Control':'1'}
        defaults.update(headers)
        request = urllib.request.Request(self.url+'/api/panel/display',
            data=None if body is None else json.dumps(body).encode(), headers=defaults)
        try:
            with urllib.request.urlopen(request,timeout=3) as response:
                return response.status,json.load(response)
        except urllib.error.HTTPError as response:
            return response.code,json.load(response)

    def test_local_sleep_status_and_wake_never_reset_policy_activity(self):
        self.assertEqual(self.request({'awake':False}), (200,{'ok':True,'available':True,'awake':False}))
        self.assertEqual(self.request(), (200,{'ok':True,'available':True,'awake':False}))
        self.assertEqual(self.request({'awake':True})[0],200)
        self.app.policy.activity.assert_not_called()
        self.app.rpc.call.assert_not_called()

    def test_even_authenticated_lan_admin_cannot_change_physical_display(self):
        token, csrf = self.app.login()
        headers = {'Cookie':'arcade_admin='+token,'X-CSRF-Token':csrf}
        with patch.object(self.handler,'local',return_value=False):
            self.assertEqual(self.request({'awake':False},**headers)[0],403)
            self.assertEqual(self.request(**headers)[0],403)
        self.assertEqual(self.backend.writes,[])

    def test_foreign_origin_and_missing_custom_header_cannot_blank(self):
        self.assertEqual(self.request({'awake':False},Origin='http://elsewhere.invalid')[0],403)
        self.assertEqual(self.request({'awake':False},**{'X-Arcade-Control':''})[0],403)
        self.assertEqual(self.backend.writes,[])

    def test_paths_brightness_and_nonboolean_input_are_rejected(self):
        for body in ({'awake':0},{'awake':'false'},{'awake':False,'path':'/tmp/file'},
                     {'awake':False,'brightness':0},{}):
            self.assertEqual(self.request(body)[0],400)
        self.assertEqual(self.backend.writes,[])


if __name__ == '__main__':
    unittest.main()
