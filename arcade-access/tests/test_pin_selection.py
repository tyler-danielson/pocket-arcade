"""A PIN authenticates a short-lived chooser, not an unlocked arcade."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arcaccess.common import game_id
from arcaccess.policy import Policy
from arcaccess.store import Store


class PinSelectionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name)/'access.sqlite3')
        self.addCleanup(self.store.db.close)
        self.now = 1000
        self.policy = Policy(self.store, clock=lambda: self.now)
        self.games = [
            {'id': game_id('steam', name+'.steam'), 'system': 'steam', 'system_name': 'Steam',
             'name': name, 'cover_url': '/api/admin/cover/'+game_id('steam', name+'.steam')+'?v=test'}
            for name in ('King Boo', 'Broforce')]
        self.first, self.second = [g['id'] for g in self.games]
        self.store.update_catalog(self.games)
        self.store.save_profile({'id': 'admin', 'name': 'Admin', 'pin': '111111', 'all_games': True})
        self.store.save_profile({'id': 'kid', 'name': 'Kid', 'pin': '222222', 'games': [self.first]})
        self.store.set('enforcement', True)
        self.policy.report({'playing': None, 'input_idle': 0})

    def start(self, pin='222222'):
        return self.policy.begin_pin_selection(pin)['token']

    def edit_kid(self, **changes):
        self.store.save_profile({**self.store.profile('kid'), 'pin': '', **changes})

    def playing(self, game=None):
        return {'playing': {'game': game or self.first, 'name': 'King Boo',
                            'session': 'game-a', 'identity': 'process-a'}, 'input_idle': 0}

    def test_pin_opens_only_own_choices_without_unlocking_or_leaking_secrets(self):
        token = self.start()
        state = self.policy.state()
        selection = state['selection']
        self.assertEqual(selection['token'], token)
        self.assertEqual(selection['profile_name'], 'Kid')
        self.assertFalse(selection['is_admin'])
        self.assertEqual(selection['profiles'], [{'id': 'kid', 'name': 'Kid', 'game_count': 1}])
        self.assertEqual([g['id'] for g in selection['games']], [self.first])
        self.assertEqual(selection['games'][0]['cover_url'], '/api/panel/cover/'+self.first+'?v=test')
        self.assertIsNone(state['context'])
        self.assertEqual(self.policy.sync()['allowed'], [])
        self.assertIsNone(self.policy.next_launch())
        self.assertNotIn('scrypt$', json.dumps(state))
        self.assertNotIn('222222', json.dumps(state))

    def test_wrong_malformed_and_disabled_profile_pins_reject(self):
        for pin in ('000000', '', '222222'*20, None):
            with self.subTest(pin_type=type(pin).__name__), self.assertRaisesRegex(ValueError, 'did not match'):
                self.policy.begin_pin_selection(pin)
            self.assertIsNone(self.policy.state()['selection'])
            self.assertEqual(self.policy.allowed(), [])
        self.edit_kid(enabled=False)
        with self.assertRaisesRegex(ValueError, 'did not match'):
            self.policy.begin_pin_selection('222222')

    def test_ambiguous_pin_rejects_even_if_one_match_is_admin(self):
        self.edit_kid(pin='111111')
        with self.assertRaisesRegex(ValueError, 'multiple profiles'):
            self.start('111111')
        self.assertIsNone(self.policy.context)
        self.assertIsNone(self.policy.state()['selection'])

    def test_pin_rate_limit_is_global_and_shared_with_legacy_unlock(self):
        for _ in range(4):
            with self.assertRaises(ValueError):
                self.start('000000')
        with self.assertRaises(ValueError):
            self.policy.unlock_pin('admin', '000000')
        with self.assertRaisesRegex(ValueError, 'Too many'):
            self.start('111111')
        self.now += 61
        self.assertTrue(self.start('111111'))

    def test_restricted_pin_cannot_choose_admin_another_profile_or_excluded_game(self):
        token = self.start()
        other = self.store.save_profile({'name': 'Other', 'games': [self.first]})
        for kind, target in [('profile', 'admin'), ('profile', other), ('game', self.second)]:
            with self.subTest(kind=kind, target=target), self.assertRaises(ValueError):
                self.policy.select_choice(token, kind, target)
            self.assertIsNone(self.policy.context)
            self.assertEqual(self.policy.allowed(), [])
        self.policy.select_choice(token, 'profile', 'kid')
        self.assertEqual(self.policy.context['target'], 'kid')
        self.assertEqual(self.policy.allowed(), [self.first])

    def test_all_games_profile_still_cannot_choose_another_profile(self):
        self.edit_kid(all_games=True)
        token = self.start()
        self.assertFalse(self.policy.state()['selection']['is_admin'])
        self.assertEqual({g['id'] for g in self.policy.state()['selection']['games']}, {self.first, self.second})
        with self.assertRaises(ValueError):
            self.policy.select_choice(token, 'profile', 'admin')
        self.policy.select_choice(token, 'game', self.second)
        self.assertEqual(self.policy.allowed(), [self.second])

    def test_admin_can_choose_enabled_child_without_child_pin(self):
        guest = self.store.save_profile({'name': 'Guest without PIN', 'games': [self.second]})
        disabled = self.store.save_profile({'name': 'Disabled', 'enabled': False})
        token = self.start('111111')
        selection = self.policy.state()['selection']
        self.assertTrue(selection['is_admin'])
        self.assertIn(guest, [p['id'] for p in selection['profiles']])
        self.assertNotIn(disabled, [p['id'] for p in selection['profiles']])
        self.assertEqual({g['id'] for g in selection['games']}, {self.first, self.second})
        self.policy.select_choice(token, 'profile', guest)
        self.assertEqual(self.policy.context['target'], guest)
        self.assertEqual(self.policy.allowed(), [self.second])

    def test_game_selection_waits_for_agent_ack_launches_once_and_relocks(self):
        token = self.start()
        self.policy.select_choice(token, 'game', self.first)
        self.assertIsNone(self.policy.state()['selection'])
        self.assertEqual(self.policy.context['kind'], 'game')
        self.assertEqual(self.policy.context['profile'], 'kid')
        self.assertEqual(self.policy.allowed(), [self.first])
        self.assertIsNone(self.policy.next_launch())
        self.policy.agent['applied'] = [self.policy.epoch, self.policy.revision]
        self.assertEqual(self.policy.next_launch(), self.first)
        self.assertIsNone(self.policy.next_launch())
        self.policy.report(self.playing())
        self.now += 12
        self.policy.report({'playing': None, 'input_idle': 0})
        self.assertIsNone(self.policy.context)
        self.assertEqual(self.policy.allowed(), [])
        usage = [event for event in self.store.history() if event['event'] in ('game_started', 'game_ended')]
        self.assertEqual(len(usage), 2)
        self.assertTrue(all(event['data']['profile'] == 'kid' for event in usage))

    def test_consumed_canceled_and_expired_tokens_cannot_be_replayed(self):
        token = self.start()
        self.policy.cancel_selection(token)
        with self.assertRaises(ValueError):
            self.policy.select_choice(token, 'profile', 'kid')
        token = self.start()
        self.now += 120
        self.assertIsNone(self.policy.state()['selection'])
        with self.assertRaises(ValueError):
            self.policy.select_choice(token, 'profile', 'kid')
        token = self.start()
        self.policy.select_choice(token, 'profile', 'kid')
        with self.assertRaises(ValueError):
            self.policy.select_choice(token, 'game', self.first)

    def test_replaced_and_wrong_tokens_do_not_consume_current_selection(self):
        previous = self.start()
        token = self.start('111111')
        for wrong in (previous, 'bad-token', None, '\u263a'):
            with self.subTest(wrong_type=type(wrong).__name__), self.assertRaises(ValueError):
                self.policy.select_choice(wrong, 'profile', 'admin')
            self.assertEqual(self.policy.state()['selection']['token'], token)
        self.policy.select_choice(token, 'profile', 'admin')
        self.assertEqual(self.policy.context['target'], 'admin')

    def test_permission_refresh_disconnect_and_restart_clear_selection(self):
        token = self.start()
        self.policy.refresh_policy()
        with self.assertRaises(ValueError):
            self.policy.select_choice(token, 'profile', 'kid')
        token = self.start()
        self.policy.report(None)
        self.assertIsNone(self.policy.state()['selection'])
        self.policy.report({'playing': None, 'input_idle': 0})
        with self.assertRaises(ValueError):
            self.policy.select_choice(token, 'profile', 'kid')
        token = self.start()
        fresh = Policy(self.store, clock=lambda: self.now)
        fresh.report({'playing': None, 'input_idle': 0})
        self.assertIsNone(fresh.state()['selection'])
        with self.assertRaises(ValueError):
            fresh.select_choice(token, 'profile', 'kid')

    def test_card_unlock_replaces_pin_selection(self):
        self.store.save_card({'label': 'Admin card', 'kind': 'profile', 'target': 'admin'}, '01020304')
        token = self.start()
        self.policy.scan('01020304')
        self.assertEqual(self.policy.context['target'], 'admin')
        self.assertIsNone(self.policy.state()['selection'])
        with self.assertRaises(ValueError):
            self.policy.select_choice(token, 'profile', 'kid')

    def test_current_permissions_and_pin_are_checked_again_on_choice(self):
        token = self.start()
        self.edit_kid(games=[])
        self.assertFalse(self.policy.selection_game_allowed(self.first))
        with self.assertRaises(ValueError):
            self.policy.select_choice(token, 'game', self.first)
        self.edit_kid(pin='333333')
        with self.assertRaises(ValueError):
            self.policy.select_choice(token, 'profile', 'kid')
        self.assertIsNone(self.policy.state()['selection'])

    def test_disabled_authenticator_or_target_and_removed_game_are_denied(self):
        token = self.start()
        self.edit_kid(enabled=False)
        with self.assertRaises(ValueError):
            self.policy.select_choice(token, 'profile', 'kid')
        token = self.start('111111')
        with self.assertRaises(ValueError):
            self.policy.select_choice(token, 'profile', 'kid')
        self.store.update_catalog([])
        with self.assertRaises(ValueError):
            self.policy.select_choice(token, 'game', self.first)

    def test_pin_game_rechecks_actor_permissions_when_admin_revokes_access(self):
        token = self.start()
        self.policy.select_choice(token, 'game', self.first)
        self.policy.report(self.playing())
        self.edit_kid(games=[])
        self.assertEqual(self.policy.allowed(), [])
        self.policy.refresh_policy()
        self.assertIsNone(self.policy.context)
        self.assertIsNotNone(self.policy.playing)
        self.assertEqual(self.policy.allowed(), [])

    def test_disabling_actor_revokes_one_game_grant(self):
        token = self.start()
        self.policy.select_choice(token, 'game', self.first)
        self.edit_kid(enabled=False)
        self.policy.refresh_policy()
        self.assertIsNone(self.policy.context)
        self.assertIsNone(self.policy.next_launch())

    def test_covers_only_allow_current_selection_games(self):
        self.assertFalse(self.policy.selection_game_allowed(self.first))
        token = self.start()
        self.assertTrue(self.policy.selection_game_allowed(self.first))
        self.assertFalse(self.policy.selection_game_allowed(self.second))
        self.assertFalse(self.policy.selection_game_allowed('../private'))
        self.policy.cancel_selection(token)
        self.assertFalse(self.policy.selection_game_allowed(self.first))
        self.start()
        self.now += 120
        self.assertFalse(self.policy.selection_game_allowed(self.first))

    def test_chooser_requires_connected_enabled_locked_idle_state(self):
        self.store.set('enforcement', False)
        with self.assertRaisesRegex(ValueError, 'access control'):
            self.start()
        self.store.set('enforcement', True)
        self.policy.report(None)
        with self.assertRaisesRegex(ValueError, 'offline'):
            self.start()
        self.policy.report({'playing': None, 'input_idle': 0})
        token = self.start()
        self.policy.select_choice(token, 'profile', 'kid')
        with self.assertRaisesRegex(ValueError, 'Lock the arcade'):
            self.start()
        self.policy.request(None)
        self.policy.report(self.playing())
        with self.assertRaisesRegex(ValueError, 'Lock the arcade'):
            self.start()

    def test_game_appearing_during_chooser_invalidates_it(self):
        token = self.start()
        self.policy.report(self.playing())
        self.assertIsNone(self.policy.state()['selection'])
        with self.assertRaises(ValueError):
            self.policy.select_choice(token, 'profile', 'kid')


if __name__ == '__main__':
    unittest.main()
