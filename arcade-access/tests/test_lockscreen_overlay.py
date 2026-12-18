"""The visual toy cannot become an input path or outlive its lock heartbeat."""
import copy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arcaccess.lockscreen_overlay import Feed, Noodle, command


class OverlayFeedTests(unittest.TestCase):
    def message(self, **values):
        result = dict(visible=True, x=0, y=0, pulse=0)
        result.update(values)
        return json.dumps(result).encode()

    def test_visibility_requires_complete_current_heartbeat(self):
        feed = Feed()
        self.assertFalse(feed.visible(100))
        raw = self.message()
        feed.receive(raw[:12], 100)
        self.assertFalse(feed.visible(100))
        feed.receive(raw[12:] + b'\n', 100.1)
        self.assertTrue(feed.visible(100.5))
        self.assertFalse(feed.visible(100.81))
        feed.receive(b'{"visible":false,"x":0,"y":0,"pulse":0}\n', 101)
        self.assertFalse(feed.visible(101))

    def test_bad_and_unbounded_messages_cannot_enable_overlay(self):
        for value in [dict(visible=1, x=0, y=0, pulse=0),
                      dict(visible=True, x=True, y=0, pulse=0),
                      dict(visible=True, x=float('nan'), y=0, pulse=0),
                      dict(visible=True, x=0, y=0, pulse=-1),
                      dict(visible=True, x=0, y=0, pulse=True)]:
            with self.assertRaises(ValueError):
                command(json.dumps(value).encode())
        with self.assertRaises(ValueError):
            Feed().receive(b'x' * 513, 1)
        with self.assertRaises(ValueError):
            Feed().receive(b'x' * 4097, 1)

    def test_axes_are_bounded_and_newest_message_wins(self):
        feed = Feed()
        feed.receive(b'{"visible":true,"x":99,"y":-9,"pulse":3}\n'
                     b'{"visible":false,"x":0,"y":0,"pulse":4}\n', 10)
        self.assertFalse(feed.visible(10))
        self.assertEqual(feed.value['pulse'], 4)
        self.assertEqual(command(b'{"visible":true,"x":99,"y":-9,"pulse":3}')['x'], 1)


class NoodleTests(unittest.TestCase):
    def test_moves_only_with_joystick_and_stops_at_neutral(self):
        noodle = Noodle(1920, 1080)
        initial = copy.deepcopy(noodle.points)
        noodle.step(1, 0, 0, .04, 1)
        self.assertGreater(noodle.points[0][0], initial[0][0])
        self.assertEqual(noodle.points[0][1], initial[0][1])
        stopped = copy.deepcopy(noodle.points)
        noodle.step(0, 0, 0, .04, 2)
        self.assertEqual(noodle.points, stopped)
        self.assertEqual(len(noodle.points), 11)

    def test_diagonal_speed_and_stall_delta_are_bounded(self):
        straight, diagonal = Noodle(1920, 1080), Noodle(1920, 1080)
        straight.step(1, 0, 0, .1, 1)
        diagonal.step(1, 1, 0, 20, 1)
        dx, dy = diagonal.points[0][0] - 960, diagonal.points[0][1] - 1080 * .71
        self.assertAlmostEqual((dx * dx + dy * dy)**.5, straight.points[0][0] - 960)

    def test_long_held_directions_stay_below_instruction_and_in_bounds(self):
        noodle = Noodle(1920, 1080)
        for direction in ((1, 1), (-1, 0), (0, -1), (1, 0)):
            for _ in range(1000):
                noodle.step(*direction, 0, .1, 1)
        left, right, top, bottom = noodle.bounds
        for x, y in noodle.points:
            self.assertTrue(left - .001 <= x <= right + .001)
            self.assertTrue(top - .001 <= y <= bottom + .001)
        self.assertGreater(top - 18 * noodle.scale, 1080 * .47)

    def test_button_color_is_brief_and_rate_limited(self):
        noodle = Noodle(1920, 1080)
        noodle.step(0, 0, 10, .04, 1)
        normal = noodle.colors(1)
        noodle.step(0, 0, 11, .04, 2)
        self.assertNotEqual(noodle.colors(2), normal)
        first = noodle.palette
        noodle.step(0, 0, 12, .04, 2.1)
        self.assertEqual(noodle.palette, first)
        self.assertEqual(noodle.colors(2.3), normal)
        noodle.step(0, 0, 13, .04, 2.6)
        self.assertNotEqual(noodle.palette, first)


if __name__ == '__main__':
    unittest.main()
