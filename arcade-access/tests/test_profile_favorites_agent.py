"""Favorite ownership follows the signed player context and applied menu view."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arcaccess.agent import Agent
from input_guard_fixture import ReadyInputGuard


class EndIteration(BaseException):
    pass


class ProfileFavoritesAgentTests(unittest.TestCase):
    def setUp(self):
        self.first, self.second = 'a' * 32, 'b' * 32
        self.now = 1000
        self.views = Mock()
        self.views.root = Path('/userdata/system/arcade-access')
        self.views.games = {
            self.first: {'id': self.first, 'name': 'First game', 'system': 'nes', 'path': '/userdata/roms/nes/first.nes'},
            self.second: {'id': self.second, 'name': 'Second game', 'system': 'snes', 'path': '/userdata/roms/snes/second.sfc'},
        }
        self.views.preflight.return_value = {'ready': True, 'errors': []}
        self.agent = Agent({'enabled': True}, views=self.views, clock=lambda: self.now,
                           input_guard=ReadyInputGuard())
        self.body = {'enabled': True, 'allowed': [self.first], 'admin': False,
                     'epoch': 'e' * 32, 'revision': 1}

    @staticmethod
    def profile(identity, **extra):
        return {'kind': 'profile', 'target': identity, 'name': identity, 'card': None, **extra}

    def sync(self, **changes):
        return self.agent.sync({**self.body, **changes})

    def step(self):
        allowed = [] if self.agent.config.get('enabled') and self.now >= self.agent.lease else self.agent.desired['allowed']
        systems = [{'name': name} for name in {self.views.games[gid]['system'] for gid in allowed}]
        systems.extend([{'name': 'all', 'collection': True}, {'name': 'favorites', 'collection': True}, {'name': 'arcade_access'}])
        with patch.object(self.agent, 'poll_game'), \
                patch('arcaccess.agent.urllib.request.urlopen', return_value=BytesIO(json.dumps(systems).encode())), \
                patch('arcaccess.agent.time.sleep', side_effect=EndIteration):
            with self.assertRaises(EndIteration):
                self.agent.worker()

    def test_owner_is_derived_from_context_and_caller_hint_is_ignored(self):
        self.sync(context=self.profile('alice'), favorite_profile='bob')
        self.assertEqual(self.agent.desired['favorite_profile'], 'alice')
        self.step()
        self.views.transition.assert_called_once_with([self.first], False, True,
                                                     login_destination='all_games', favorite_profile='alice')
        self.sync(context=None, favorite_profile='../../injected', revision=2)
        self.assertIsNone(self.agent.desired['favorite_profile'])

    def test_invalid_context_is_rejected_before_config_policy_or_lease_changes(self):
        self.sync(context=self.profile('alice'))
        previous, lease, config = self.agent.desired, self.agent.lease, dict(self.agent.config)
        invalid = ['alice', [], {}, {'kind': 'unknown'}, self.profile('../alice'),
                   self.profile(''), self.profile(None), self.profile('x' * 49)]
        with patch('arcaccess.agent.atomic_json') as write:
            for context in invalid:
                with self.subTest(context=context), self.assertRaises(ValueError):
                    self.sync(context=context, enabled=False, revision=2)
                self.assertIs(self.agent.desired, previous)
                self.assertEqual(self.agent.lease, lease)
                self.assertEqual(self.agent.config, config)
            write.assert_not_called()
        self.views.transition.assert_not_called()

    def test_identical_access_for_different_players_reloads_but_same_player_does_not(self):
        self.sync(context=self.profile('alice'))
        self.step()
        self.sync(context=self.profile('alice', card='another-card'), revision=2)
        self.step()
        self.assertEqual(self.views.transition.call_count, 1)
        self.assertEqual(self.agent.applied, ['e' * 32, 2])
        self.sync(context=self.profile('bob'), revision=3)
        self.assertFalse(self.agent.permission(self.first))
        self.step()
        self.assertEqual(self.views.transition.call_count, 2)
        self.assertEqual(self.views.transition.call_args.kwargs['favorite_profile'], 'bob')
        self.assertEqual(self.agent.applied, ['e' * 32, 3])
        self.assertTrue(self.agent.permission(self.first))
        self.assertFalse(self.agent.permission(self.second))

    def test_home_is_protected_before_menu_restart_while_launches_stay_blocked(self):
        self.sync(context=self.profile('alice'))
        self.step()
        self.agent.home = Mock()
        self.agent.home.enabled.return_value = False
        self.sync(context=self.profile('bob'), revision=2)
        events = []

        def cover():
            self.assertTrue(self.agent.transitioning)
            self.assertIsNone(self.agent.applied)
            self.assertEqual(self.agent.input_guard.snapshot()['state'], 'blocked')
            self.assertFalse(self.agent.permission(self.first))
            events.append('cover')

        self.agent.home.step.side_effect = cover
        self.views.transition.side_effect = lambda *args, **kwargs: events.append('restart')
        self.step()
        self.assertEqual(events, ['cover', 'restart'])
        self.assertFalse(self.agent.transitioning)
        self.assertTrue(self.agent.permission(self.first))

    def test_player_switch_waits_for_running_or_starting_game(self):
        self.sync(context=self.profile('alice'))
        self.step()
        self.views.transition.reset_mock()
        self.sync(context=self.profile('bob'), revision=2)
        self.agent.playing = {'game': self.first, 'session': 'running'}
        self.step()
        self.views.transition.assert_not_called()
        self.assertEqual(self.agent.applied, ['e' * 32, 1])
        self.agent.playing = None
        self.agent.registered = {'game': self.first, 'pid': 42}
        self.step()
        self.views.transition.assert_not_called()
        self.agent.registered = None
        self.step()
        self.views.transition.assert_called_once_with([self.first], False, True,
                                                     login_destination='all_games', favorite_profile='bob')
        self.assertEqual(self.agent.applied, ['e' * 32, 2])

    def test_locked_and_disabled_policies_have_no_favorite_owner(self):
        self.sync(context=self.profile('alice'), allowed=[])
        self.assertIsNone(self.agent.desired['favorite_profile'])
        self.step()
        self.views.transition.reset_mock()
        self.sync(context=self.profile('bob'), allowed=[], revision=2)
        self.step()
        self.views.transition.assert_not_called()
        self.agent.config['enabled'] = False
        self.agent.view_enabled = False
        self.sync(enabled=False, context=self.profile('alice'), revision=3)
        self.assertIsNone(self.agent.desired['favorite_profile'])
        self.step()
        self.sync(enabled=False, context=self.profile('bob'), revision=4)
        self.step()
        self.views.transition.assert_not_called()
        self.assertFalse(self.agent.permission(self.first))

    def test_expired_lease_installs_ownerless_locked_view(self):
        self.sync(context=self.profile('alice'))
        self.step()
        self.views.transition.reset_mock()
        self.now += 10
        self.step()
        self.views.transition.assert_called_once_with([], False, True,
                                                     login_destination='all_games', favorite_profile=None)
        self.assertFalse(self.agent.permission(self.first))

    def test_game_actor_does_not_own_favorites_or_trigger_player_reloads(self):
        self.sync(context={'kind': 'game', 'target': self.first, 'profile': 'alice'}, grant='one-game')
        self.assertIsNone(self.agent.desired['favorite_profile'])
        self.step()
        self.sync(context={'kind': 'game', 'target': self.first, 'profile': 'bob'}, grant='next-game', revision=2)
        self.step()
        self.assertEqual(self.views.transition.call_count, 1)
        self.assertIsNone(self.views.transition.call_args.kwargs['favorite_profile'])
        self.assertTrue(self.agent.permission(self.first))

    def test_launch_uses_profile_filename_only_after_the_matching_view_is_applied(self):
        self.sync(context=self.profile('alice'))
        self.step()
        suffix = hashlib.sha256(b'alice').hexdigest()[:16]
        expected = self.views.root / 'active' / 'nes' / f'{self.first}-{suffix}.nes'
        with patch('arcaccess.agent.urllib.request.urlopen', return_value=BytesIO(b'')) as request:
            self.agent.launch({'game': self.first})
            self.assertEqual(request.call_args.args[0].data.decode(), str(expected))
        self.sync(context=self.profile('bob'), revision=2)
        with patch('arcaccess.agent.urllib.request.urlopen') as request:
            with self.assertRaisesRegex(ValueError, 'Unlock'):
                self.agent.launch({'game': self.first})
            request.assert_not_called()
        self.step()
        suffix = hashlib.sha256(b'bob').hexdigest()[:16]
        expected = self.views.root / 'active' / 'nes' / f'{self.first}-{suffix}.nes'
        with patch('arcaccess.agent.urllib.request.urlopen', return_value=BytesIO(b'')) as request:
            self.agent.launch({'game': self.first})
            self.assertEqual(request.call_args.args[0].data.decode(), str(expected))

    def test_direct_game_launch_keeps_legacy_filename_even_with_profile_actor(self):
        self.sync(context={'kind': 'game', 'target': self.first, 'profile': 'alice'}, grant='one-game')
        self.step()
        expected = self.views.root / 'active' / 'nes' / f'{self.first}.nes'
        with patch('arcaccess.agent.urllib.request.urlopen', return_value=BytesIO(b'')) as request:
            self.agent.launch({'game': self.first})
            self.assertEqual(request.call_args.args[0].data.decode(), str(expected))

    def test_failed_favorites_transition_never_grants_new_player_launch_permission(self):
        self.sync(context=self.profile('alice'))
        self.step()
        self.sync(context=self.profile('bob'), revision=2)
        self.views.transition.side_effect = ValueError('Could not preserve outgoing favorites')
        self.step()
        self.assertIsNone(self.agent.applied)
        self.assertFalse(self.agent.permission(self.first))
        self.assertEqual(self.agent.error, 'Could not preserve outgoing favorites')
        self.assertFalse(self.agent.transitioning)


if __name__ == '__main__':
    unittest.main()
