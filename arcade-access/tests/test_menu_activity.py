"""The cabinet's floating encoder channels must not keep idle timers alive."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arcaccess.agent import menu_activity


class ActivityTests(unittest.TestCase):
    def test_unused_channels_never_wake_the_cabinet(self):
        for code in (2, 3, 5, 18):
            self.assertFalse(menu_activity(3, code, 134, 129))
            self.assertFalse(menu_activity(3, code, 123, 136))
            self.assertFalse(menu_activity(3, code, 127, None))

    def test_sticks_hats_and_buttons_wake_the_cabinet(self):
        for code in (0, 1):
            self.assertTrue(menu_activity(3, code, 0, None))
            self.assertTrue(menu_activity(3, code, 255, 127))
            self.assertFalse(menu_activity(3, code, 127, 129))
        for code in (16, 17):
            self.assertTrue(menu_activity(3, code, -1, 0))
            self.assertTrue(menu_activity(3, code, 1, None))
        self.assertTrue(menu_activity(1, 288, 1, None))
        self.assertFalse(menu_activity(1, 288, 0, None))
        self.assertFalse(menu_activity(0, 0, 0, None))
