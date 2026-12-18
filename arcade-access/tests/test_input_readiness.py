"""Only a fixed, current neutral-input prompt reaches the public touchscreen."""
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arcaccess.policy import Policy


class InputReadinessTests(unittest.TestCase):
    def setUp(self):
        self.now = 100
        self.settings = {'admin_password': 'configured', 'enforcement': True, 'idle_seconds': 300}
        self.store = Mock()
        self.store.get.side_effect = self.settings.get
        self.store.profiles.return_value = []
        self.policy = Policy(self.store, lambda: self.now)

    def report(self, state='releasing', **values):
        self.policy.report({'input_guard': {'state': state, 'error': 'PRIVATE ERROR DETAIL'},
                            'error': 'PRIVATE ERROR DETAIL', 'playing': None,
                            'applied': None, 'input_idle': 0, **values})

    def test_pending_neutral_check_exposes_only_fixed_message(self):
        self.report()
        state = self.policy.state()
        self.assertTrue(state['updating'])
        self.assertEqual(state['input_message'], 'Release the sticks and buttons to continue.')
        self.assertNotIn('input_guard', state)
        self.assertNotIn('error', state)
        self.assertNotIn('PRIVATE ERROR DETAIL', str(state))

    def test_message_clears_as_soon_as_policy_is_acknowledged(self):
        self.report(applied=[self.policy.epoch, self.policy.revision])
        self.assertFalse(self.policy.state()['updating'])
        self.assertEqual(self.policy.state()['input_message'], '')
        self.report(state='released')
        self.assertEqual(self.policy.state()['input_message'], '')

    def test_other_guard_states_never_publish_raw_errors(self):
        for state in ['starting', 'blocked', 'released', 'error', None]:
            with self.subTest(state=state):
                self.report(state)
                self.assertEqual(self.policy.state()['input_message'], '')
        for guard in [None, 'PRIVATE ERROR DETAIL', {}, []]:
            self.report(input_guard=guard)
            self.assertEqual(self.policy.state()['input_message'], '')

    def test_disabled_offline_or_stale_status_clears_prompt(self):
        self.report()
        self.settings['enforcement'] = False
        self.assertEqual(self.policy.state()['input_message'], '')
        self.settings['enforcement'] = True
        self.now += 5.1
        self.assertEqual(self.policy.state()['input_message'], '')
        self.report()
        self.policy.report(None)
        self.assertEqual(self.policy.state()['input_message'], '')


if __name__ == '__main__':
    unittest.main()
