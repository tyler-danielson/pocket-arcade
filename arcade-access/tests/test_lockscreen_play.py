"""Decoration cannot survive an unlock or impede the input guard."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arcaccess.agent import Agent
from arcaccess.lockscreen_play import LockscreenPlay


class PlayStateTests(unittest.TestCase):
    def setUp(self):
        self.now = 100
        self.guard = Mock()
        self.guard.snapshot.return_value = {'ready': True, 'state': 'blocked'}
        self.guard.play_snapshot.return_value = {'x': 1., 'y': 0., 'pulse': 4}
        self.agent = Agent({'enabled': True}, views=Mock(), clock=lambda: self.now, input_guard=self.guard)
        self.agent.desired = {'epoch': 'e', 'revision': 1, 'enabled': True, 'allowed': []}
        self.agent.applied, self.agent.lease = ['e', 1], 109
        self.agent.last_signature = (True, (), False, 'all_games', None)

    def test_only_applied_locked_view_exposes_intercepted_input(self):
        self.assertEqual(self.agent.lockscreen_play_state(), {'visible': True, 'x': 1., 'y': 0., 'pulse': 4})
        self.agent.last_signature = (True, ('game',), False, 'all_games', 'kid')
        self.assertFalse(self.agent.lockscreen_play_state()['visible'])

    def test_game_transition_unlock_stale_and_failed_guard_hide_decoration(self):
        for field, value in [('playing', {'game': 'g'}), ('registered', {'pid': 123}),
                             ('transitioning', True), ('applied', None), ('lease', 99), ('view_enabled', False)]:
            with self.subTest(field=field):
                original = getattr(self.agent, field)
                setattr(self.agent, field, value)
                self.assertEqual(self.agent.lockscreen_play_state(), {'visible': False, 'x': 0., 'y': 0., 'pulse': 0})
                setattr(self.agent, field, original)
        self.agent.desired['allowed'] = ['game']
        self.assertFalse(self.agent.lockscreen_play_state()['visible'])
        self.agent.desired['allowed'] = []
        self.guard.snapshot.return_value['ready'] = False
        self.assertFalse(self.agent.lockscreen_play_state()['visible'])

    def test_overlay_is_hidden_before_any_release_or_transition_grab(self):
        order = []
        self.agent.lockscreen_play = Mock()
        self.agent.lockscreen_play.hide.side_effect = lambda: order.append('hide')
        self.guard.step.side_effect = lambda mode: order.append(mode)
        self.agent.desired['allowed'] = ['game']
        self.agent.step_input_guard()
        self.assertEqual(order, ['hide', 'release'])
        order.clear()
        self.agent.transitioning = True
        self.agent.step_input_guard(force_block=True)
        self.assertEqual(order, ['hide', 'block'])


class ProcessTests(unittest.TestCase):
    def setUp(self):
        self.state = {'visible': True, 'x': 1., 'y': 0., 'pulse': 1}
        self.process = Mock()
        self.process.poll.return_value = None
        self.process.stdin.fileno.return_value = 42
        self.spawn = Mock(return_value=self.process)
        self.play = LockscreenPlay(lambda: self.state, spawn=self.spawn)

    def test_hidden_state_never_starts_renderer(self):
        self.state['visible'] = False
        self.play.step()
        self.spawn.assert_not_called()

    def test_nonblocking_pipe_and_hide_close_and_kill_without_wait(self):
        with patch('arcaccess.lockscreen_play.os.set_blocking') as blocking, \
                patch('arcaccess.lockscreen_play.os.write', side_effect=lambda fd, raw: len(raw)) as write:
            self.play.step()
        blocking.assert_called_once_with(42, False)
        self.assertEqual(json.loads(write.call_args.args[1]), self.state)
        self.play.hide()
        self.process.stdin.close.assert_called_once()
        self.process.kill.assert_called_once()
        self.process.wait.assert_not_called()

    def test_unlock_cancels_a_renderer_spawn_that_was_already_in_progress(self):
        def spawn(*args, **kwargs):
            self.play.hide()
            return self.process
        self.play.spawn = spawn
        with patch('arcaccess.lockscreen_play.os.set_blocking'), patch('arcaccess.lockscreen_play.os.write') as write:
            self.play.step()
        self.assertIsNone(self.play.process)
        self.process.kill.assert_called_once()
        write.assert_not_called()

    def test_backpressure_shuts_decoration_down_without_waiting_or_looping(self):
        def stopped(_):
            self.play.stopped.set()
        self.play.stopped.wait = stopped
        with patch('arcaccess.lockscreen_play.os.set_blocking'), \
                patch('arcaccess.lockscreen_play.os.write', side_effect=BlockingIOError('full')):
            self.play.worker()
        self.process.kill.assert_called_once()
        self.assertIsNone(self.play.process)
        self.process.wait.assert_not_called()

    def test_dead_renderer_retries_later_without_affecting_source(self):
        self.play.process = self.process
        self.process.poll.return_value = 1
        self.play.step()
        self.play.step()
        self.spawn.assert_not_called()
        self.assertIsNone(self.play.process)


if __name__ == '__main__':
    unittest.main()
