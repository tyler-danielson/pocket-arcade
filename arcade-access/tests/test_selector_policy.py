"""Pocket Arcade changes access without rebuilding the native game catalog."""
from io import BytesIO
import json
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from arcaccess.agent import Agent
from input_guard_fixture import ReadyInputGuard


class EndIteration(BaseException):
    pass


class SelectorPolicyTests(unittest.TestCase):
    def setUp(self):
        self.now = 100
        self.first, self.second = 'a' * 32, 'b' * 32
        self.views = Mock(root=Path('/userdata/system/arcade-access'))
        self.views.games = {
            self.first: {'id': self.first, 'name': 'First', 'system': 'nes', 'path': '/userdata/roms/nes/first.nes'},
            self.second: {'id': self.second, 'name': 'Second', 'system': 'snes', 'path': '/userdata/roms/snes/second.sfc'}}
        self.views.preflight.return_value = {'ready': True, 'errors': []}
        self.agent = Agent({'enabled': True}, self.views, clock=lambda: self.now, input_guard=ReadyInputGuard())
        self.agent.home = Mock()
        self.agent.home.enabled.return_value = True
        self.agent.home.browsing.return_value = True
        self.revision = 0

    def sync(self, profile='kid', allowed=None, admin=False, **extra):
        self.revision += 1
        body = {'enabled': True, 'epoch': 'e' * 32, 'revision': self.revision,
                'allowed': [self.first] if allowed is None else allowed, 'admin': admin,
                'login_destination': 'systems' if admin else 'all_games',
                'context': {'kind': 'profile', 'target': profile, 'name': profile} if profile else None}
        self.agent.sync({**body, **extra})

    def step(self, systems=None):
        systems = systems if systems is not None else [{'name': name} for name in
            {g['system'] for g in self.views.games.values()} | {'arcade_access'}]
        with patch.object(self.agent, 'poll_game'), \
                patch('arcaccess.agent.urllib.request.urlopen', return_value=BytesIO(json.dumps(systems).encode())), \
                patch('arcaccess.agent.time.sleep', side_effect=EndIteration):
            with self.assertRaises(EndIteration):
                self.agent.worker()

    def test_admin_kid_lock_and_unlock_reuse_one_guarded_ownerless_catalog(self):
        self.sync('admin', list(self.views.games), True)
        self.step()
        self.views.transition.assert_called_once_with(list(self.views.games), False, True,
                                                     login_destination='all_games', favorite_profile=None)
        self.assertTrue(self.agent.permission(self.second))
        self.sync('kid')
        self.assertFalse(self.agent.permission(self.first), 'New policy waits until applied')
        self.step()
        self.assertTrue(self.agent.permission(self.first))
        self.assertFalse(self.agent.permission(self.second))
        self.sync(None, [])
        self.step()
        self.assertFalse(self.agent.permission(self.first))
        self.sync('admin', list(self.views.games), True)
        self.step()
        self.assertTrue(self.agent.permission(self.second))
        self.assertEqual(self.views.transition.call_count, 1)
        self.assertEqual([call.args[0] for call in self.views.retroarch_restrictions.call_args_list],
                         [False, True, False], 'Only changes in Admin controls rewrite emulator restrictions')
        self.assertTrue(self.agent.selector_catalog)

    def test_same_permissions_different_favorite_owner_do_not_restart_selector(self):
        self.sync('alice'); self.step()
        self.sync('bob'); self.step()
        self.assertEqual(self.views.transition.call_count, 1)
        self.assertEqual(self.agent.desired['favorite_profile'], 'bob')
        self.assertIsNone(self.views.transition.call_args.kwargs['favorite_profile'])

    def test_shared_launch_path_still_checks_the_current_players_permission(self):
        self.sync(); self.step()
        with patch('arcaccess.agent.urllib.request.urlopen', return_value=BytesIO(b'')) as request:
            self.agent.launch({'game': self.first})
            self.assertEqual(request.call_args.args[0].data.decode(),
                             str(self.views.root / 'active' / 'nes' / (self.first + '.nes')))
        with patch('arcaccess.agent.urllib.request.urlopen') as request:
            with self.assertRaisesRegex(ValueError, 'Unlock'):
                self.agent.launch({'game': self.second})
            request.assert_not_called()
        with patch('arcaccess.agent.pid_start') as pid:
            with self.assertRaises(ValueError):
                self.agent.authorize({'system': 'snes', 'path': self.views.games[self.second]['path'], 'pid': 123})
            pid.assert_not_called()

    def test_expiry_and_consumed_game_card_deny_launch_without_rebuilding(self):
        self.sync(context={'kind': 'game', 'target': self.first}, grant='single-use')
        self.step()
        self.assertTrue(self.agent.permission(self.first))
        self.agent.consumed_grant = 'single-use'
        self.step()
        self.assertFalse(self.agent.permission(self.first))
        self.sync('kid'); self.step()
        self.now += 10
        self.step()
        self.assertFalse(self.agent.permission(self.first))
        self.assertEqual(self.views.transition.call_count, 1)

    def test_disabling_selector_restores_profile_menu_and_favorite_paths(self):
        self.sync(); self.step()
        self.agent.home.enabled.return_value = False
        self.step(systems=[{'name': 'nes'}, {'name': 'arcade_access'}])
        self.assertEqual(self.views.transition.call_count, 2)
        self.views.transition.assert_called_with([self.first], False, True,
                                                 login_destination='all_games', favorite_profile='kid')
        self.assertFalse(self.agent.selector_catalog)

    def test_catalog_growth_reloads_once_without_granting_new_games(self):
        self.sync(); self.step()
        third = 'c' * 32
        self.views.games = {**self.views.games, third: {**self.views.games[self.first], 'id': third}}
        self.step()
        self.assertEqual(self.views.transition.call_count, 2)
        self.assertEqual(set(self.views.transition.call_args.args[0]), set(self.views.games))
        self.assertFalse(self.agent.permission(third))

    def test_restriction_failure_does_not_apply_the_new_profile(self):
        self.sync('admin', list(self.views.games), True); self.step()
        self.views.retroarch_restrictions.side_effect = OSError('Config unavailable')
        self.sync(); self.step()
        self.assertIsNone(self.agent.applied)
        self.assertFalse(self.agent.permission(self.first))
        self.assertEqual(self.agent.error, 'Config unavailable')
        self.assertEqual(self.views.transition.call_count, 1)

    def test_unknown_native_system_prevents_catalog_becoming_ready(self):
        self.sync()
        self.step(systems=[{'name': 'unguarded'}])
        self.assertIsNone(self.agent.applied)
        self.assertFalse(self.agent.permission(self.first))
        self.assertIn('Unexpected systems', self.agent.error)

    def test_game_in_progress_defers_native_menu_and_restriction_changes(self):
        self.sync('admin', list(self.views.games), True); self.step()
        self.agent.playing = {'game': self.first}
        self.sync(); self.step()
        self.assertEqual(self.views.transition.call_count, 1)
        self.assertEqual(self.views.retroarch_restrictions.call_count, 1)
        self.agent.playing = None
        self.step()
        self.views.retroarch_restrictions.assert_called_with(True)
        self.assertEqual(self.views.transition.call_count, 1)


if __name__ == '__main__':
    unittest.main()
