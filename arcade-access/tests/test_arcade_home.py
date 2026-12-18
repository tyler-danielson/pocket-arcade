"""Keep one arcade floor visible across ES restarts without covering games."""
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from arcaccess.arcade_home import ArcadeHome


class ArcadeHomeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        (self.directory / 'enabled').touch()
        self.agent = SimpleNamespace(playing=None, registered=None, transitioning=False)
        self.view = SimpleNamespace(directory=self.directory, clock=lambda: 20, updated=19)
        self.home = ArcadeHome(self.agent, self.view)
        self.home.process = Mock(pid=42)
        self.home.process.poll.return_value = None
        self.home.window = '100'
        self.active, self.above, self.mapped = '100', False, True
        self.calls = []
        self.home.xdo = Mock(side_effect=self.xdo)

    def xdo(self, *args, **kwargs):
        self.calls.append(args)
        if args[0] == 'getactivewindow':
            return self.active
        if args[0] == 'windowstate':
            self.above = args[1] == '--add'
        if args[0] == 'windowactivate':
            self.active = args[1]
        if args[0] == 'windowminimize':
            self.mapped = False
            self.active = 'game'
        if args[0] == 'windowmap':
            self.mapped = True
        if args[0] == 'search':
            return '100'
        return ''

    def test_profile_restart_preserves_browser_and_reclaims_focus_during_transition(self):
        self.agent.transitioning = True
        self.home.step()
        self.assertTrue(self.above)
        # ES creates a replacement window before its catalog API is ready.
        self.active = 'es-splash'
        self.home.step()
        self.assertEqual(self.active, '100')
        self.assertTrue(self.home.frontmost)
        self.assertTrue(self.mapped)
        self.home.process.poll.assert_called()
        self.assertNotIn(('windowminimize', '100'), self.calls)

    def test_starting_and_running_games_remove_layer_even_after_focus_was_lost(self):
        for state in ('registered', 'playing'):
            with self.subTest(state=state):
                self.home.step()
                setattr(self.agent, state, {'game': 'a'})
                self.active, self.home.frontmost = 'game', False
                self.home.step()
                self.assertFalse(self.above)
                self.assertFalse(self.mapped)
                self.assertFalse(self.home.browsing())
                self.assertEqual(self.active, 'game')
                self.calls.clear()
                self.home.step()
                self.assertEqual(self.calls, [], 'Do not disturb a running game')
                setattr(self.agent, state, None)
                self.home.step()
                self.assertTrue(self.above)
                self.assertTrue(self.mapped)
                self.assertEqual(self.active, '100')

    def test_disabling_home_releases_its_window(self):
        self.home.step()
        (self.directory / 'enabled').unlink()
        self.home.step()
        self.assertFalse(self.above)
        self.assertFalse(self.mapped)
        self.assertFalse(self.home.browsing())

    def test_focus_and_fresh_browser_telemetry_are_both_required_for_browsing(self):
        self.home.step()
        self.assertTrue(self.home.browsing())
        self.view.updated = 16
        self.assertFalse(self.home.browsing())
        self.view.updated = 19
        self.home.xdo = Mock(return_value='some-other-window')
        self.home.step()
        self.assertFalse(self.home.browsing())

    def test_window_error_clears_browsing_and_rediscovers_browser(self):
        self.home.xdo.side_effect = subprocess.CalledProcessError(1, 'xdotool')
        self.home.step()
        self.assertFalse(self.home.browsing())
        self.assertIsNone(self.home.window)
        self.home.xdo.side_effect = self.xdo
        self.home.step()
        self.assertTrue(self.home.browsing())
        self.assertEqual(self.home.window, '100')

    def test_closed_browser_is_not_relaunched_over_a_transition_or_game(self):
        self.home.process.poll.return_value = 1
        for state in ('transitioning', 'registered', 'playing'):
            with self.subTest(state=state), patch('arcaccess.arcade_home.subprocess.Popen') as launch:
                setattr(self.agent, state, True)
                self.home.step()
                launch.assert_not_called()
                self.assertFalse(self.home.browsing())
                self.assertIsNone(self.home.window)
                setattr(self.agent, state, False)

    def test_stop_releases_the_layer_before_terminating_browser(self):
        self.home.step()
        with patch('arcaccess.arcade_home.os.killpg', create=True) as kill:
            self.home.stop()
        self.assertFalse(self.above)
        self.assertFalse(self.mapped)
        self.assertFalse(self.home.browsing())
        kill.assert_called_once()
        self.calls.clear()
        self.home.step()
        self.assertEqual(self.calls, [])

    def test_idle_menu_does_not_repeatedly_change_window_properties(self):
        self.home.step()
        self.calls.clear()
        self.home.step()
        self.assertEqual(self.calls, [('getactivewindow',)])

    def test_hidden_chromium_helper_is_not_mapped_before_real_kiosk_appears(self):
        self.home.window = None
        visible = False

        def launching(*args, **kwargs):
            if args[0] == 'search':
                return ('100' if visible else '') if '--onlyvisible' in args else 'hidden-helper'
            return self.xdo(*args, **kwargs)

        self.home.xdo.side_effect = launching
        self.home.step()
        self.assertIsNone(self.home.window)
        self.assertFalse(self.home.browsing())
        self.assertFalse(self.calls, 'Do not map or activate the hidden helper')
        visible = True
        self.home.step()
        self.assertEqual(self.home.window, '100')
        self.assertTrue(self.home.browsing())


if __name__ == '__main__':
    unittest.main()
