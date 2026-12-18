import copy
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
import urllib.error
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arcaccess.common import game_id
from arcaccess.policy import Policy
from arcaccess.server import App, handler_for
from arcaccess.store import Store


def profile_edit(store, identity, **changes):
    data = store.profile(identity)
    data.pop('pin')
    return {**data, **changes}


class StoreFixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'access.sqlite3'
        self.store = Store(self.path)
        self.addCleanup(self.store.db.close)
        self.store.save_profile({'id': 'admin', 'name': 'Admin', 'all_games': True,
                                'pin': '123456', 'login_destination': 'systems'})
        self.store.save_profile({'id': 'kid', 'name': 'Kid', 'pin': '654321'})

    def destination(self, identity, destination):
        self.store.save_profile(profile_edit(self.store, identity, login_destination=destination))


class DestinationMigrationTests(unittest.TestCase):
    def test_failed_migration_rolls_back_column_and_retries_legacy_value(self):
        class InterruptedMigration(sqlite3.Connection):
            def execute(self, sql, parameters=()):
                if sql == 'UPDATE profiles SET login_destination=?':
                    raise sqlite3.OperationalError('Injected interruption before migrating profile values')
                return super().execute(sql, parameters)

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'old.sqlite3'
            db = sqlite3.connect(path)
            db.executescript("""
                CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE profiles (id TEXT PRIMARY KEY, name TEXT NOT NULL,
                    all_games INTEGER NOT NULL DEFAULT 0, enabled INTEGER NOT NULL DEFAULT 1,
                    pin TEXT NOT NULL DEFAULT '');
                INSERT INTO profiles VALUES ('admin','Admin',1,1,'');
                INSERT INTO profiles VALUES ('kid','Kid',0,1,'');
                INSERT INTO settings VALUES ('login_destination','"systems"');
            """)
            db.close()
            connect, opened = sqlite3.connect, []

            def interrupted_connect(*args, **kwargs):
                connection = connect(*args, factory=InterruptedMigration, **kwargs)
                opened.append(connection)
                return connection

            try:
                with patch('arcaccess.store.sqlite3.connect', side_effect=interrupted_connect):
                    with self.assertRaisesRegex(sqlite3.OperationalError, 'Injected interruption'):
                        Store(path)
                self.assertFalse(opened[0].in_transaction)
                self.assertNotIn('login_destination', {row['name'] for row in opened[0].execute('PRAGMA table_info(profiles)')})
                self.assertEqual(opened[0].execute("SELECT value FROM settings WHERE key='login_destination'").fetchone()[0], '"systems"')
            finally:
                for connection in opened:
                    connection.close()
            recovered = Store(path)
            try:
                self.assertEqual({p['login_destination'] for p in recovered.profiles()}, {'systems'})
            finally:
                recovered.db.close()

    def test_existing_profiles_migrate_global_once_and_new_profiles_default_all_games(self):
        for previous in (None, 'all_games', 'systems'):
            with self.subTest(previous=previous), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / 'old.sqlite3'
                db = sqlite3.connect(path)
                db.executescript("""
                    CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                    CREATE TABLE profiles (id TEXT PRIMARY KEY, name TEXT NOT NULL,
                        all_games INTEGER NOT NULL DEFAULT 0, enabled INTEGER NOT NULL DEFAULT 1,
                        pin TEXT NOT NULL DEFAULT '');
                    INSERT INTO profiles VALUES ('admin','Admin',1,1,'');
                    INSERT INTO profiles VALUES ('kid','Kid',0,1,'');
                """)
                if previous is not None:
                    db.execute('INSERT INTO settings VALUES (?,?)', ('login_destination', json.dumps(previous)))
                db.commit()
                db.close()
                store = Store(path)
                try:
                    self.assertEqual({p['login_destination'] for p in store.profiles()}, {previous or 'all_games'})
                    self.assertTrue(store.profile('admin')['all_games'])
                    self.assertFalse(store.profile('kid')['all_games'])
                    fresh = store.save_profile({'name': 'New player'})
                    self.assertEqual(store.profile(fresh)['login_destination'], 'all_games')
                    self.assertEqual(store.get('login_destination'), previous)
                    store.save_profile(profile_edit(store, 'kid', login_destination='systems'))
                finally:
                    store.db.close()
                reopened = Store(path)
                try:
                    self.assertEqual(reopened.profile('kid')['login_destination'], 'systems')
                    self.assertEqual(len(reopened.profiles()), 3)
                finally:
                    reopened.db.close()


class DestinationPersistenceTests(StoreFixture):
    def test_new_profiles_default_and_omitted_field_preserves_existing_choice(self):
        self.assertEqual(self.store.profile('kid')['login_destination'], 'all_games')
        self.destination('kid', 'systems')
        update = profile_edit(self.store, 'kid', name='Renamed kid')
        del update['login_destination']
        self.store.save_profile(update)
        self.assertEqual(self.store.profile('kid')['login_destination'], 'systems')
        self.assertEqual(self.store.profile('kid')['name'], 'Renamed kid')
        fresh = self.store.save_profile({'name': 'New player'})
        self.assertEqual(self.store.profile(fresh)['login_destination'], 'all_games')

    def test_invalid_profile_destination_does_not_change_profile_or_permissions(self):
        before = tuple(self.store.db.iterdump())
        for invalid in (None, True, 1, [], {}, '', 'All Games', 'all', 'SYSTEMS'):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    self.store.save_profile(profile_edit(self.store, 'kid', name='Must not save',
                                                         all_games=True, login_destination=invalid))
                self.assertEqual(tuple(self.store.db.iterdump()), before)

    def test_backup_roundtrip_keeps_independent_destinations(self):
        backup = self.store.backup()
        self.assertNotIn('login_destination', backup)
        self.destination('admin', 'all_games')
        self.destination('kid', 'systems')
        self.store.restore(backup)
        self.assertEqual(self.store.profile('admin')['login_destination'], 'systems')
        self.assertEqual(self.store.profile('kid')['login_destination'], 'all_games')
        self.assertEqual(self.store.profiles(private=True), backup['profiles'])

    def test_legacy_backup_uses_top_level_choice_or_all_games_default(self):
        original = self.store.backup()
        for previous in (None, 'all_games', 'systems'):
            with self.subTest(previous=previous):
                backup = copy.deepcopy(original)
                for profile in backup['profiles']:
                    del profile['login_destination']
                if previous is not None:
                    backup['login_destination'] = previous
                before = copy.deepcopy(backup)
                self.store.restore(backup)
                self.assertEqual({p['login_destination'] for p in self.store.profiles()}, {previous or 'all_games'})
                self.assertEqual(backup, before)

    def test_explicit_profile_choice_overrides_legacy_backup_fallback(self):
        backup = self.store.backup()
        backup['login_destination'] = 'all_games'
        del next(p for p in backup['profiles'] if p['id'] == 'kid')['login_destination']
        self.store.restore(backup)
        self.assertEqual(self.store.profile('admin')['login_destination'], 'systems')
        self.assertEqual(self.store.profile('kid')['login_destination'], 'all_games')

    def test_invalid_restore_does_not_touch_any_state(self):
        self.store.set('recovery_verified', True)
        backup = self.store.backup()
        before = tuple(self.store.db.iterdump())
        for target in ('profile', 'legacy'):
            for invalid in (None, True, 1, [], {}, '', 'All Games', 'all', 'SYSTEMS'):
                with self.subTest(target=target, invalid=invalid):
                    bad = copy.deepcopy(backup)
                    if target == 'profile':
                        bad['profiles'][-1]['login_destination'] = invalid
                    else:
                        bad['login_destination'] = invalid
                    bad['idle_seconds'] = 60
                    bad['profiles'][0]['name'] = 'Must not replace Admin'
                    with self.assertRaises(ValueError):
                        self.store.restore(bad)
                    self.assertEqual(tuple(self.store.db.iterdump()), before)


class DestinationPolicyTests(StoreFixture):
    def setUp(self):
        super().setUp()
        self.store.set('enforcement', True)
        self.policy = Policy(self.store)
        self.policy.report({'playing': None, 'input_idle': 0})

    def choose_profile(self, pin='654321', profile='kid'):
        choice = self.policy.begin_pin_selection(pin)
        self.policy.select_choice(choice['token'], 'profile', profile)

    def test_admin_pin_uses_chosen_profile_destination(self):
        self.choose_profile('123456', 'kid')
        self.assertEqual(self.policy.sync()['login_destination'], 'all_games')
        self.policy.request(None)
        self.choose_profile('123456', 'admin')
        self.assertEqual(self.policy.sync()['login_destination'], 'systems')

    def test_edit_preserves_active_destination_and_grant_until_next_unlock(self):
        self.choose_profile()
        active = self.policy.sync()
        self.destination('kid', 'systems')
        self.policy.refresh_policy()
        self.assertEqual(self.policy.sync()['login_destination'], 'all_games')
        self.assertEqual(self.policy.grant, active['grant'])
        self.assertEqual(self.policy.context, active['context'])
        self.policy.request(None)
        self.choose_profile()
        self.assertEqual(self.policy.sync()['login_destination'], 'systems')
        self.assertNotEqual(self.policy.grant, active['grant'])

    def test_choice_captures_latest_target_profile_preference(self):
        choice = self.policy.begin_pin_selection('123456')
        self.destination('kid', 'systems')
        self.policy.select_choice(choice['token'], 'profile', 'kid')
        self.assertEqual(self.policy.sync()['login_destination'], 'systems')
        self.destination('kid', 'all_games')
        self.policy.refresh_policy()
        self.assertEqual(self.policy.sync()['login_destination'], 'systems')

    def test_permission_edit_takes_effect_without_changing_captured_destination(self):
        first, second = game_id('snes', 'first.zip'), game_id('steam', 'second.steam')
        self.store.update_catalog([{'id': first, 'name': 'First', 'system': 'snes'},
                                   {'id': second, 'name': 'Second', 'system': 'steam'}])
        self.store.save_profile(profile_edit(self.store, 'kid', games=[first]))
        self.choose_profile()
        grant = self.policy.grant
        self.store.save_profile(profile_edit(self.store, 'kid', games=[second], login_destination='systems'))
        self.policy.refresh_policy()
        self.assertEqual(self.policy.allowed(), [second])
        self.assertEqual(self.policy.login_destination, 'all_games')
        self.assertEqual(self.policy.grant, grant)

    def test_profile_card_uses_profile_and_repeat_scan_keeps_grant(self):
        self.store.save_card({'label': 'Kid', 'kind': 'profile', 'target': 'kid'}, '01020304')
        self.policy.scan('01020304')
        active = self.policy.sync()
        self.destination('kid', 'systems')
        self.policy.scan('01020304')
        self.assertEqual(self.policy.sync(), active)
        self.policy.request(None)
        self.policy.scan('01020304')
        self.assertEqual(self.policy.sync()['login_destination'], 'systems')

    def test_running_game_waits_for_confirmed_switch_then_uses_target_profile(self):
        self.choose_profile()
        self.policy.report({'playing': {'session': 'game-session', 'identity': 'launch-1',
                                        'name': 'Test game'}, 'input_idle': 0})
        self.policy.unlock_pin('admin', '123456')
        self.policy.confirmation(self.policy.pending['token'])
        self.assertEqual(self.policy.sync()['login_destination'], 'all_games')
        self.policy.report({'playing': None, 'input_idle': 0})
        self.assertEqual(self.policy.context['target'], 'admin')
        self.assertEqual(self.policy.sync()['login_destination'], 'systems')

    def test_direct_game_still_launches_single_game_and_locks_on_exit(self):
        identity = game_id('steam', 'test.steam')
        self.store.update_catalog([{'id': identity, 'name': 'Test', 'system': 'steam'}])
        choice = self.policy.begin_pin_selection('123456')
        self.policy.select_choice(choice['token'], 'game', identity)
        self.assertEqual(self.policy.allowed(), [identity])
        self.assertEqual(self.policy.launch['game'], identity)
        self.policy.agent['applied'] = [self.policy.epoch, self.policy.revision]
        self.assertEqual(self.policy.next_launch(), identity)
        self.assertIsNone(self.policy.next_launch())
        self.policy.report({'playing': {'session': 'game-1', 'name': 'Test', 'game': identity}, 'input_idle': 0})
        self.policy.report({'playing': None, 'input_idle': 0})
        self.assertIsNone(self.policy.context)
        self.assertEqual(self.policy.allowed(), [])


class DestinationWebTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.app = App(self.temp.name, {'agent': 'http://127.0.0.1:1', 'key': 'aa'*32,
                                      'companion': 'http://127.0.0.1:1'})
        self.addCleanup(self.app.store.db.close)
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), handler_for(self.app))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.url = f'http://127.0.0.1:{self.server.server_port}'
        token, self.csrf = self.app.login()
        self.cookie = 'arcade_admin=' + token

    def request(self, path, data=None, headers=None):
        request_headers = {'Content-Type': 'application/json', 'X-Arcade-Control': '1',
                           'Cookie': self.cookie, 'X-CSRF-Token': self.csrf, **(headers or {})}
        request = urllib.request.Request(self.url + path, headers=request_headers,
                                         data=json.dumps(data).encode() if data is not None else None)
        try:
            response = urllib.request.urlopen(request, timeout=5)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            return response.status, json.loads(response.read())

    def test_profile_snapshot_and_save_and_legacy_timeout_client(self):
        status, body = self.request('/api/admin')
        self.assertEqual(status, 200)
        self.assertNotIn('login_destination', body['settings'])
        self.assertEqual({p['login_destination'] for p in body['profiles']}, {'all_games'})
        update = profile_edit(self.app.store, 'admin', login_destination='systems')
        self.assertEqual(self.request('/api/admin/profiles', update)[0], 200)
        self.assertEqual(self.request('/api/admin/settings', {'idle_seconds': 60})[0], 200)
        status, body = self.request('/api/admin')
        self.assertEqual(body['settings']['idle_seconds'], 60)
        self.assertEqual(next(p for p in body['profiles'] if p['id'] == 'admin')['login_destination'], 'systems')
        self.assertEqual(next(p for p in body['profiles'] if p['id'] == 'kid')['login_destination'], 'all_games')
        del update['login_destination']
        self.assertEqual(self.request('/api/admin/profiles', update)[0], 200)
        self.assertEqual(self.app.store.profile('admin')['login_destination'], 'systems')

    def test_invalid_profile_and_retired_global_setting_cannot_modify_state(self):
        before = tuple(self.app.store.db.iterdump())
        for invalid in (None, True, 1, [], {}, '', 'all', 'Systems'):
            with self.subTest(invalid=invalid):
                data = profile_edit(self.app.store, 'kid', name='Must not save', login_destination=invalid)
                self.assertEqual(self.request('/api/admin/profiles', data)[0], 400)
                self.assertEqual(tuple(self.app.store.db.iterdump()), before)
        for data in ({'login_destination': 'systems'}, {'idle_seconds': 60, 'login_destination': 'systems'}):
            self.assertEqual(self.request('/api/admin/settings', data)[0], 400)
            self.assertEqual(tuple(self.app.store.db.iterdump()), before)

    def test_profile_destination_requires_admin_session_csrf_and_request_guards(self):
        before = tuple(self.app.store.db.iterdump())
        self.assertEqual(self.request('/api/admin', headers={'Cookie': ''})[0], 401)
        data = profile_edit(self.app.store, 'kid', login_destination='systems')
        for headers in ({'Cookie': ''}, {'Cookie': 'arcade_admin=forged'},
                        {'X-CSRF-Token': ''}, {'X-CSRF-Token': 'forged'},
                        {'X-Arcade-Control': ''}, {'Origin': 'http://other.example'}):
            with self.subTest(headers=headers):
                self.assertEqual(self.request('/api/admin/profiles', data, headers)[0], 403)
                self.assertEqual(tuple(self.app.store.db.iterdump()), before)

    def test_saving_profile_during_game_keeps_captured_destination(self):
        store, policy = self.app.store, self.app.policy
        identity = game_id('steam', 'test.steam')
        store.update_catalog([{'id': identity, 'name': 'Test', 'system': 'steam'}])
        store.save_profile({'id': 'kid', 'name': 'Kid', 'pin': '654321', 'games': [identity]})
        store.set('enforcement', True)
        policy.report({'playing': None, 'input_idle': 0})
        choice = policy.begin_pin_selection('654321')
        policy.select_choice(choice['token'], 'profile', 'kid')
        policy.report({'playing': {'session': 'game-1', 'name': 'Test', 'game': identity}, 'input_idle': 0})
        before = policy.sync()
        data = profile_edit(store, 'kid', login_destination='systems')
        self.assertEqual(self.request('/api/admin/profiles', data)[0], 200)
        for field in ('context', 'grant', 'allowed', 'login_destination'):
            self.assertEqual(policy.sync()[field], before[field])
        self.assertEqual(policy.playing['session'], 'game-1')
        self.assertEqual(store.profile('kid')['login_destination'], 'systems')
        policy.report({'playing': None, 'input_idle': 0})
        policy.request(None)
        choice = policy.begin_pin_selection('654321')
        policy.select_choice(choice['token'], 'profile', 'kid')
        self.assertEqual(policy.sync()['login_destination'], 'systems')


if __name__ == '__main__':
    unittest.main()
