"""The signed menu destination changes presentation, never game permissions."""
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


class MenuDestinationTests(unittest.TestCase):
    def setUp(self):
        self.views = Mock()
        self.views.games = {'first': {'system': 'snes'}, 'second': {'system': 'steam'}}
        self.views.preflight.return_value = {'ready': True, 'errors': []}
        self.agent = Agent({'enabled': True}, views=self.views, clock=lambda: 1000,
                           input_guard=ReadyInputGuard())
        self.body = {'enabled': True, 'allowed': ['first'], 'admin': False,
                     'epoch': 'a'*32, 'revision': 1}

    def sync(self, **changes):
        return self.agent.sync({**self.body, **changes})

    def step(self):
        allowed_systems = {self.views.games[gid]['system'] for gid in self.agent.desired['allowed']}
        systems = [{'name': name} for name in allowed_systems] + [{'name': 'all', 'collection': True}, {'name': 'arcade_access'}]
        response = BytesIO(json.dumps(systems).encode())
        with patch.object(self.agent, 'poll_game'), patch('arcaccess.agent.urllib.request.urlopen', return_value=response), \
                patch('arcaccess.agent.time.sleep', side_effect=EndIteration):
            with self.assertRaises(EndIteration):
                self.agent.worker()

    def test_omitted_field_keeps_all_games_compatibility(self):
        self.sync()
        self.assertEqual(self.agent.desired['login_destination'], 'all_games')
        self.step()
        self.views.transition.assert_called_once_with(['first'], False, True, login_destination='all_games', favorite_profile=None)
        self.assertEqual(self.agent.applied, ['a'*32, 1])
        self.assertTrue(self.agent.permission('first'))
        self.assertFalse(self.agent.permission('second'))

    def test_invalid_destination_is_rejected_before_policy_or_lease_changes(self):
        self.sync()
        previous, lease = self.agent.desired, self.agent.lease
        for value in ('other', '', None, True, [], {}):
            with self.subTest(value_type=type(value).__name__), self.assertRaisesRegex(ValueError, 'destination'):
                self.sync(login_destination=value, revision=2)
            self.assertIs(self.agent.desired, previous)
            self.assertEqual(self.agent.lease, lease)
        self.views.transition.assert_not_called()

    def test_systems_mode_reloads_same_allowed_games_then_preserves_guards(self):
        self.sync()
        self.step()
        self.sync(login_destination='systems', revision=2)
        self.step()
        self.assertEqual(self.views.transition.call_count, 2)
        self.views.transition.assert_called_with(['first'], False, True, login_destination='systems', favorite_profile=None)
        self.assertEqual(self.agent.applied, ['a'*32, 2])
        self.assertTrue(self.agent.permission('first'))
        self.assertFalse(self.agent.permission('second'))

    def test_locked_destination_change_does_not_reload(self):
        self.sync(allowed=[])
        self.step()
        self.views.transition.reset_mock()
        self.sync(allowed=[], login_destination='systems', revision=2)
        self.step()
        self.views.transition.assert_not_called()
        self.assertEqual(self.agent.applied, ['a'*32, 2])
        self.assertFalse(self.agent.permission('first'))

    def test_disabled_destination_change_does_not_reload(self):
        self.agent.config['enabled'] = False
        self.agent.view_enabled = False
        self.sync(enabled=False, allowed=[])
        self.step()
        self.sync(enabled=False, allowed=[], login_destination='systems', revision=2)
        self.step()
        self.views.transition.assert_not_called()
        self.assertEqual(self.agent.applied, ['a'*32, 2])

    def test_changed_destination_waits_for_running_or_starting_game(self):
        self.sync()
        self.step()
        self.views.transition.reset_mock()
        self.sync(login_destination='systems', revision=2)
        self.agent.playing = {'game': 'first', 'session': 'running'}
        self.step()
        self.views.transition.assert_not_called()
        self.assertEqual(self.agent.applied, ['a'*32, 1])
        self.agent.playing = None
        self.agent.registered = {'game': 'first', 'pid': 1}
        self.step()
        self.views.transition.assert_not_called()
        self.agent.registered = None
        self.step()
        self.views.transition.assert_called_once_with(['first'], False, True, login_destination='systems', favorite_profile=None)
        self.assertEqual(self.agent.applied, ['a'*32, 2])


if __name__ == '__main__':
    unittest.main()
