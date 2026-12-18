"""Manual locking must wait for a fresh confirmation, including at the menu."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arcaccess.policy import Policy
from arcaccess.store import Store
import test_access


class ManualLockTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.store = Store(Path(self.directory.name)/'test.sqlite3')
        self.addCleanup(self.store.db.close)
        self.now = 1000
        self.policy = Policy(self.store, lambda: self.now)
        self.store.set('enforcement', True)
        self.policy.report({'playing': None, 'input_idle': 0})
        self.context = {'kind': 'profile', 'target': 'admin', 'name': 'Admin', 'card': None}
        self.policy.request(self.context)

    def request(self, playing=None):
        if playing:
            self.policy.report({'playing': playing, 'input_idle': 0})
        self.policy.request_lock()
        return self.policy.pending['token']

    def test_menu_requires_confirmation_and_cancel_keeps_access(self):
        token = self.request()
        self.assertEqual(self.policy.context, self.context)
        pending = self.policy.state()['pending']
        self.assertEqual(pending['action'], 'lock')
        self.assertFalse(pending['playing'])
        self.assertIsNone(pending['game_name'])
        self.policy.confirmation(token, cancel=True)
        self.assertEqual(self.policy.context, self.context)
        self.assertIsNone(self.policy.pending)

    def test_menu_confirm_locks_without_sending_game_exit(self):
        token = self.request()
        self.assertIsNone(self.policy.confirmation(token))
        self.assertIsNone(self.policy.context)
        self.assertIsNone(self.policy.closing)
        self.assertEqual(self.policy.allowed(), [])

    def test_running_game_keeps_access_until_confirmed_exit_finishes(self):
        token = self.request({'session': 'game-a', 'identity': 'process-a', 'name': 'King Boo'})
        self.assertEqual(self.policy.state()['pending']['game_name'], 'King Boo')
        self.assertEqual(self.policy.confirmation(token), 'game-a')
        self.assertEqual(self.policy.context, self.context)
        self.policy.report({'playing': None, 'input_idle': 0})
        self.assertIsNone(self.policy.context)

    def test_game_start_after_menu_prompt_invalidates_confirmation(self):
        token = self.request()
        self.policy.report({'playing': {'session': 'new', 'name': 'New game'}, 'input_idle': 0})
        with self.assertRaisesRegex(ValueError, 'game changed'):
            self.policy.confirmation(token)
        self.assertEqual(self.policy.context, self.context)
        self.assertIsNone(self.policy.closing)

    def test_reused_session_does_not_authorize_closing_new_process(self):
        token = self.request({'session': 'same', 'identity': 'old', 'name': 'Old'})
        self.policy.report({'playing': {'session': 'same', 'identity': 'new', 'name': 'New'}, 'input_idle': 0})
        with self.assertRaisesRegex(ValueError, 'game changed'):
            self.policy.confirmation(token)
        self.assertIsNone(self.policy.closing)

    def test_expired_or_replaced_prompt_never_locks(self):
        old = self.request()
        new = self.request()
        with self.assertRaises(ValueError):
            self.policy.confirmation(old)
        self.assertEqual(self.policy.context, self.context)
        token = self.request()
        self.now += 61
        with self.assertRaises(ValueError):
            self.policy.confirmation(token)
        self.assertEqual(self.policy.context, self.context)

    def test_disabled_offline_and_already_locked_are_not_false_success(self):
        self.store.set('enforcement', False)
        with self.assertRaisesRegex(ValueError, 'off'):
            self.policy.request_lock()
        self.store.set('enforcement', True)
        self.policy.report(None)
        with self.assertRaisesRegex(ValueError, 'offline'):
            self.policy.request_lock()
        self.policy.report({'playing': None, 'input_idle': 0})
        with self.assertRaisesRegex(ValueError, 'already locked'):
            self.policy.request_lock()


class ManualLockHTTPTests(unittest.TestCase):
    setUp = test_access.WebTests.setUp
    request = test_access.WebTests.request
    setup_admin = test_access.WebTests.setup_admin
    def test_menu_lock_route_requires_confirm_and_does_not_exit_a_game(self):
        self.setup_admin()
        self.app.store.set('enforcement', True)
        self.app.policy.report({'playing': None, 'input_idle': 0})
        self.app.policy.request({'kind':'profile','target':'admin','name':'Admin','card':None})
        self.app.rpc = Mock()
        status, _, _ = self.request('/api/panel/lock', {})
        self.assertEqual(status, 200)
        self.assertIsNotNone(self.app.policy.context)
        token = self.app.policy.pending['token']
        self.assertEqual(self.request('/api/panel/confirm', {'token':token})[0], 200)
        self.assertIsNone(self.app.policy.context)
        self.app.rpc.call.assert_not_called()


if __name__ == '__main__':
    unittest.main()
