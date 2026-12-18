"""Decoration reads only guarded inputs and cannot weaken the controller lock."""
import errno
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arcaccess.input_guard import InputGuard, LinuxInput, read_ioctl


class Backend:
    def __init__(self):
        self.inventory = {'one': {'generation': 1}, 'two': {'generation': 1}}
        self.opened = {}
        self.next_handle = 0
        self.values = {}
        self.sampled = []
        self.failure = False

    def targets(self):
        return dict(self.inventory)

    def grab(self, target):
        self.next_handle += 1
        self.opened[self.next_handle] = target
        self.values[self.next_handle] = {'x': 0.0, 'y': 0.0, 'buttons': frozenset()}
        return self.next_handle

    def alive(self, handle, target):
        return handle in self.opened

    def drain(self, handle):
        pass

    def play(self, handle):
        assert handle in self.opened, 'Sampling a device that is not grabbed'
        self.sampled.append(handle)
        if self.failure:
            raise OSError('Optional sample unavailable')
        return self.values[handle]

    def neutral(self, handle):
        value = self.values[handle]
        return not (value['x'] or value['y'] or value['buttons'])

    def release(self, handle):
        del self.opened[handle]


class PlayInputTests(unittest.TestCase):
    def setUp(self):
        self.now = 100
        self.backend = Backend()
        self.guard = InputGuard(self.backend, lambda: self.now)
        self.guard.step('block')

    def test_two_players_share_axes_and_opposite_directions_cancel(self):
        self.backend.values[1].update(x=1.0, y=.6)
        self.backend.values[2].update(x=-1.0, y=.6)
        self.guard.step('block')
        self.assertEqual(self.guard.play_snapshot(), {'x': 0.0, 'y': 1.0, 'pulse': 0})
        self.assertEqual(set(self.backend.sampled), {1, 2})

    def test_buttons_count_new_presses_not_held_samples(self):
        self.backend.values[1]['buttons'] = frozenset({288})
        self.guard.step('block')
        self.guard.step('block')
        self.assertEqual(self.guard.play_snapshot()['pulse'], 1)
        self.backend.values[1]['buttons'] = frozenset({288, 289})
        self.guard.step('block')
        self.assertEqual(self.guard.play_snapshot()['pulse'], 2)
        self.backend.values[1]['buttons'] = frozenset()
        self.guard.step('block')
        self.backend.values[1]['buttons'] = frozenset({288})
        self.guard.step('block')
        self.assertEqual(self.guard.play_snapshot()['pulse'], 3)

    def test_reconnected_held_button_is_baseline_and_removed_direction_clears(self):
        self.backend.values[1].update(x=1.0, buttons=frozenset({288}))
        self.guard.step('block')
        self.backend.inventory.pop('one')
        self.guard.step('block')
        self.assertEqual(self.guard.play_snapshot()['x'], 0.0)
        self.backend.inventory['one'] = {'generation': 2}
        original = self.backend.grab
        def held_grab(target):
            handle = original(target)
            self.backend.values[handle]['buttons'] = frozenset({288})
            return handle
        with patch.object(self.backend, 'grab', side_effect=held_grab):
            self.guard.step('block')
        self.assertEqual(self.guard.play_snapshot()['pulse'], 1)
        self.assertNotIn(1, self.guard.play_buttons)

    def test_release_and_game_bypass_stop_sampling_and_neutralize(self):
        self.backend.values[1].update(x=1.0)
        self.guard.step('block')
        count = len(self.backend.sampled)
        self.guard.step('release')
        self.assertEqual(self.guard.play_snapshot()['x'], 0.0)
        self.assertEqual(len(self.backend.sampled), count)
        self.guard.step('bypass')
        self.assertEqual(self.guard.play_snapshot()['x'], 0.0)
        self.assertEqual(self.backend.opened, {})

    def test_stale_or_stopped_sample_cannot_move_snake(self):
        self.backend.values[1].update(x=1.0)
        self.guard.step('block')
        self.now += .3
        self.assertEqual(self.guard.play_snapshot()['x'], 0.0)
        self.guard.step('block')
        self.guard.stop()
        self.assertEqual(self.guard.play_snapshot()['x'], 0.0)

    def test_optional_read_failure_retains_grabs_and_readiness(self):
        self.backend.values[1].update(x=1.0)
        self.guard.step('block')
        self.backend.failure = True
        result = self.guard.step('block')
        self.assertTrue(result['ready'])
        self.assertEqual(result['grabbed'], 2)
        self.assertEqual(self.guard.play_snapshot()['x'], 0.0)
        self.backend.failure = False
        self.guard.step('block')
        self.assertEqual(self.guard.play_snapshot()['x'], 1.0)

    def test_guard_failure_clears_play_while_preserving_owned_devices(self):
        self.backend.values[1].update(y=1.0)
        self.guard.step('block')
        with patch.object(self.backend, 'targets', side_effect=OSError('missing selection')):
            self.guard.step('block')
        self.assertEqual(self.guard.play_snapshot()['y'], 0.0)
        self.assertEqual(len(self.backend.opened), 2)


class LinuxPlayTests(unittest.TestCase):
    def setUp(self):
        self.axes = {0: (127, 0, 255), 1: (127, 0, 255), 16: (0, -1, 1), 17: (0, -1, 1)}
        self.keys = set()
        self.queries = []

    def ioctl(self, handle, request, buffer):
        self.assertEqual(handle, 42)
        self.queries.append(request)
        if request == read_ioctl(0x18, 96):
            for key in self.keys:
                buffer[key // 8] |= 1 << (key % 8)
            return
        code = (request & 255) - 0x40
        if code not in self.axes:
            raise OSError(errno.EINVAL, 'No axis')
        buffer[:] = struct.pack('iiiiii', *self.axes[code], 0, 0, 0)

    def sample(self):
        with patch('arcaccess.input_guard.fcntl') as api:
            api.ioctl.side_effect = self.ioctl
            return LinuxInput().play(42)

    def test_centered_stick_is_dead_and_hat_wins_without_double_movement(self):
        self.assertEqual(self.sample()['x'], 0.0)
        self.axes[16] = (1, -1, 1)
        self.axes[0] = (255, 0, 255)
        value = self.sample()
        self.assertEqual(value['x'], 1.0)
        self.assertEqual(value['y'], 0.0)
        self.assertEqual(set(self.queries), {read_ioctl(0x18, 96), *[read_ioctl(0x40+c, 24) for c in (0,1,16,17)]})

    def test_signed_axis_minimum_and_absent_hats_are_supported(self):
        self.axes = {0: (-32768, -32768, 32767), 1: (32767, -32768, 32767)}
        self.assertEqual(self.sample(), {'x': -1.0, 'y': 1.0, 'buttons': frozenset()})

    def test_only_gamepad_button_codes_are_exposed_in_internal_sample(self):
        self.keys = {30, 272, 288, 299, 304}
        self.assertEqual(self.sample()['buttons'], frozenset({288, 299, 304}))

    def test_invalid_axis_range_is_neutral(self):
        self.axes[0] = (100, 0, 0)
        self.assertEqual(self.sample()['x'], 0.0)


if __name__ == '__main__':
    unittest.main()
