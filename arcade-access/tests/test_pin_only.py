import base64
import copy
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
import urllib.error
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arcaccess.common import game_id
from arcaccess.server import App, handler_for


class CoverRPC:
    def __init__(self):
        self.calls = []
        self.image = b'\xff\xd8\xff\xdbtest-cover\xff\xd9'

    def call(self, path, data=None, **kwargs):
        self.calls.append((path, data))
        if path != '/cover':
            raise AssertionError('Unexpected RPC: ' + path)
        return {'image': base64.b64encode(self.image).decode()}


class PinOnlyWebTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.rpc = CoverRPC()
        self.app = App(self.temp.name, {'agent': 'http://127.0.0.1:1', 'key': 'aa'*32,
                                      'companion': 'http://127.0.0.1:1'}, rpc=self.rpc)
        self.addCleanup(self.app.store.db.close)
        self.handler = handler_for(self.app)
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), self.handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.url = f'http://127.0.0.1:{self.server.server_port}'
        self.cookie = self.csrf = ''
        status, body, headers = self.request('/api/setup', {
            'code': self.app.pair_code, 'password': 'test password 123', 'pin': '123456'})
        self.assertEqual(status, 200)
        self.cookie = headers['Set-Cookie'].split(';')[0]
        self.csrf = body['csrf']
        self.games = []
        for name in ('Allowed', 'Restricted', 'No cover'):
            identity = game_id('snes', name + '.zip')
            self.games.append({'id': identity, 'name': name, 'system': 'snes',
                               'system_name': 'Super Nintendo', 'relative': name + '.zip',
                               'cover_url': '/api/admin/cover/' + identity if name != 'No cover' else ''})
        self.app.store.update_catalog(self.games)
        self.app.store.save_profile({'id': 'kid', 'name': 'Kid', 'pin': '654321',
                                     'games': [self.games[0]['id'], self.games[2]['id']]})
        self.app.store.set('recovery_verified', True)
        self.app.policy.report({'playing': None, 'input_idle': 0, 'preflight': {'ready': True}})

    def request(self, path, data=None, headers=None):
        request_headers = {'Content-Type': 'application/json', 'X-Arcade-Control': '1',
                           'Cookie': self.cookie, 'X-CSRF-Token': self.csrf, **(headers or {})}
        req = urllib.request.Request(self.url + path, headers=request_headers,
                                     data=json.dumps(data).encode() if data is not None else None)
        try:
            response = urllib.request.urlopen(req, timeout=5)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            raw = response.read()
            body = json.loads(raw) if response.headers.get('Content-Type') == 'application/json' else raw
            return response.status, body, response.headers

    def enable(self):
        status, body, _ = self.request('/api/admin/enforcement', {'enabled': True})
        self.assertEqual(status, 200, body)

    def choose(self, pin='654321', **extra):
        self.enable()
        status, body, _ = self.request('/api/panel/pin', {'pin': pin, **extra})
        self.assertEqual(status, 200, body)
        return self.request('/api/panel')[1]['selection']

    def assert_locked(self):
        self.assertIsNone(self.app.policy.context)
        self.assertEqual(self.app.policy.allowed(), [])
        self.assertIsNone(self.app.policy.launch)

    def assert_enable_denied(self, phrase):
        status, body, _ = self.request('/api/admin/enforcement', {'enabled': True,
                                      'preflight': {'ready': True}, 'reader': {'ready': True}})
        self.assertEqual(status, 400, body)
        self.assertIn(phrase, body['message'])
        self.assertFalse(self.app.store.get('enforcement'))

    def test_enable_with_pin_and_no_reader_or_cards(self):
        reader = copy.deepcopy(self.app.policy.reader)
        self.assertFalse(reader['ready'])
        self.assertFalse(reader['sample_verified'])
        self.assertEqual(self.app.store.cards(), [])
        self.enable()
        self.assertTrue(self.app.store.get('enforcement'))
        self.assertEqual(self.app.policy.reader, reader)
        self.assertEqual(self.app.store.cards(), [])
        self.assert_locked()

    def test_recovery_verification_remains_required(self):
        self.app.store.set('recovery_verified', False)
        self.assert_enable_denied('recovery Admin PIN')

    def test_enabled_admin_with_real_pin_and_all_games_remains_required(self):
        original = self.app.store.profile('admin')
        for enabled, all_games, pin in ((0, 1, original['pin']), (1, 0, original['pin']),
                                        (1, 1, ''), (1, 1, 'invalid')):
            with self.subTest(enabled=enabled, all_games=all_games, pin_present=bool(pin)):
                with self.app.store.lock, self.app.store.db:
                    self.app.store.db.execute('UPDATE profiles SET enabled=?,all_games=?,pin=? WHERE id=?',
                                              (enabled, all_games, pin, 'admin'))
                self.assert_enable_denied('Admin profile')

    def test_web_password_remains_required(self):
        for value in ('', None, 'invalid'):
            with self.subTest(value=value):
                self.app.store.set('admin_password', value)
                self.assert_enable_denied('web password')

    def test_agent_preflight_cannot_be_supplied_by_browser(self):
        for value in (None, {}, {'ready': False}, {'ready': 'true'}):
            with self.subTest(value=value):
                self.app.policy.agent = {} if value is None else {'preflight': value}
                self.assert_enable_denied('arcade checks')

    def test_offline_and_game_transitions_still_block_enablement(self):
        self.app.policy.connected = False
        self.assert_enable_denied('Reconnect')
        self.app.policy.connected = True
        for attribute in ('playing', 'closing', 'launch'):
            with self.subTest(attribute=attribute):
                setattr(self.app.policy, attribute, {'game': 'active'})
                self.assert_enable_denied('arcade menu')
                setattr(self.app.policy, attribute, None)
        self.app.policy.agent['transitioning'] = True
        self.assert_enable_denied('finish updating')

    def test_pin_opens_restricted_chooser_without_unlocking(self):
        selection = self.choose(profile='admin')
        self.assert_locked()
        self.assertEqual(selection['profile_name'], 'Kid')
        self.assertEqual([p['id'] for p in selection['profiles']], ['kid'])
        self.assertEqual({g['id'] for g in selection['games']},
                         {self.games[0]['id'], self.games[2]['id']})
        self.assertFalse(selection['is_admin'])
        self.assertNotIn('pin', selection)
        self.assertEqual(self.app.policy.sync()['allowed'], [])
        self.assertIsNone(self.app.policy.grant)

    def test_select_profile_unlocks_only_its_games_and_consumes_token(self):
        selection = self.choose()
        data = {'token': selection['token'], 'kind': 'profile', 'target': 'kid'}
        self.assertEqual(self.request('/api/panel/select', data)[0], 200)
        self.assertEqual(self.app.policy.context['target'], 'kid')
        self.assertEqual(set(self.app.policy.allowed()), {self.games[0]['id'], self.games[2]['id']})
        self.assertEqual(self.request('/api/panel/select', data)[0], 400)

    def test_select_game_creates_exact_game_grant(self):
        selection = self.choose()
        identity = self.games[0]['id']
        self.assertEqual(self.request('/api/panel/select', {
            'token': selection['token'], 'kind': 'game', 'target': identity})[0], 200)
        self.assertEqual(self.app.policy.allowed(), [identity])
        self.assertEqual(self.app.policy.context['profile'], 'kid')
        self.assertEqual(self.app.policy.launch['game'], identity)

    def test_restricted_choices_and_forged_tokens_are_rejected(self):
        selection = self.choose()
        cases = [('forged', 'profile', 'kid'), (selection['token'], 'profile', 'admin'),
                 (selection['token'], 'game', self.games[1]['id']),
                 (selection['token'], 'game', '../../etc/passwd')]
        for token, kind, target in cases:
            with self.subTest(kind=kind, target=target):
                self.assertEqual(self.request('/api/panel/select', {
                    'token': token, 'kind': kind, 'target': target})[0], 400)
                self.assert_locked()

    def test_admin_pin_can_choose_restricted_profile(self):
        selection = self.choose('123456')
        self.assertTrue(selection['is_admin'])
        self.assertEqual(self.request('/api/panel/select', {
            'token': selection['token'], 'kind': 'profile', 'target': 'kid'})[0], 200)
        self.assertNotIn(self.games[1]['id'], self.app.policy.allowed())

    def test_invalid_and_ambiguous_pin_do_not_open_chooser(self):
        self.enable()
        self.assertEqual(self.request('/api/panel/pin', {'profile': 'admin', 'pin': '000000'})[0], 400)
        self.assertIsNone(self.app.policy.selection)
        self.app.store.save_profile({'name': 'Other kid', 'pin': '654321', 'games': []})
        status, body, _ = self.request('/api/panel/pin', {'profile': 'kid', 'pin': '654321'})
        self.assertEqual(status, 400)
        self.assertIn('multiple profiles', body['message'])
        self.assertIsNone(self.app.policy.selection)
        self.assert_locked()

    def test_cancel_requires_token_and_keeps_arcade_locked(self):
        selection = self.choose()
        self.assertEqual(self.request('/api/panel/selection-cancel', {'token': 'forged'})[0], 400)
        self.assertEqual(self.request('/api/panel/selection-cancel', {'token': selection['token']})[0], 200)
        self.assertIsNone(self.app.policy.selection)
        self.assert_locked()

    def test_panel_cover_requires_active_authorized_selection(self):
        allowed = '/api/panel/cover/' + self.games[0]['id']
        self.assertEqual(self.request(allowed)[0], 403)
        self.assertEqual(self.rpc.calls, [])
        selection = self.choose()
        self.assertEqual(self.request('/api/panel/cover/' + self.games[1]['id'])[0], 403)
        self.assertEqual(self.request('/api/panel/cover/../../etc/passwd')[0], 403)
        self.assertEqual(self.rpc.calls, [])
        status, raw, headers = self.request(allowed)
        self.assertEqual((status, raw, headers['Content-Type']), (200, self.rpc.image, 'image/jpeg'))
        self.assertEqual(self.request(allowed)[0], 200)
        self.assertEqual(len(self.rpc.calls), 1)
        self.assertEqual(self.request('/api/panel/cover/' + self.games[2]['id'])[0], 404)
        self.request('/api/panel/selection-cancel', {'token': selection['token']})
        self.assertEqual(self.request(allowed)[0], 403)
        self.assertEqual(len(self.rpc.calls), 1)

    def test_panel_cover_requires_local_panel_or_signed_in_admin(self):
        self.choose()
        path = '/api/panel/cover/' + self.games[0]['id']
        with patch.object(self.handler, 'local', return_value=False):
            self.assertEqual(self.request(path, headers={'Cookie': ''})[0], 403)
            self.assertEqual(self.rpc.calls, [])
            self.assertEqual(self.request(path)[0], 200)

    def test_selection_routes_retain_origin_header_and_remote_csrf_checks(self):
        selection = self.choose()
        routes = [('/api/panel/pin', {'pin': '654321'}),
                  ('/api/panel/select', {'token': selection['token'], 'kind': 'profile', 'target': 'kid'}),
                  ('/api/panel/selection-cancel', {'token': selection['token']})]
        for path, data in routes:
            with self.subTest(path=path):
                self.assertEqual(self.request(path, data, {'Origin': 'http://untrusted.example'})[0], 403)
                self.assertEqual(self.request(path, data, {'X-Arcade-Control': ''})[0], 403)
                with patch.object(self.handler, 'local', return_value=False):
                    self.assertEqual(self.request(path, data, {'Cookie': ''})[0], 403)
                    self.assertEqual(self.request(path, data, {'X-CSRF-Token': ''})[0], 403)
                self.assert_locked()


if __name__ == '__main__':
    unittest.main()
