from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'batocera'))
from game_exit import GameExit


class GameExitTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.proc = Path(temporary.name)
        self.game = {'system': 'steam', 'rom': 'King Boo.steam'}
        self.process('40', '1', ['python3', '/usr/bin/emulatorlauncher', '-system', 'steam',
                                '-rom', '/userdata/roms/steam/King Boo.steam'])
        self.process('50', '40', ['flatpak', 'run', 'com.valvesoftware.Steam'])
        self.process('60', '50', ['King Boo.x86_64'], namespace='7')
        self.replies = {
            ('getactivewindow',): '200',
            ('getwindowclassname', '200'): 'King Boo.x86_64',
            ('getwindowpid', '200'): '7',
            ('search', '--onlyvisible', '--pid', '7'): '200',
            ('getwindowgeometry', '--shell', '200'): 'WIDTH=1920\nHEIGHT=1080',
        }
        self.calls = []
        def run(args, **kwargs):
            self.calls.append(args)
            command = tuple(args[1:])
            if command == ('windowquit', '200'):
                return subprocess.CompletedProcess(args, 0, '')
            if command not in self.replies:
                raise subprocess.CalledProcessError(1, args)
            return subprocess.CompletedProcess(args, 0, self.replies[command])
        self.exit = GameExit(self.proc, run, parent=lambda window: None)

    def process(self, pid, parent, args, started='100', namespace=None):
        directory = self.proc / pid
        directory.mkdir(exist_ok=True)
        (directory / 'stat').write_text(pid + ' (game with spaces) ' +
            ' '.join(['S', parent] + ['0'] * 17 + [started]))
        (directory / 'cmdline').write_bytes(('\0'.join(args) + '\0').encode())
        (directory / 'status').write_text('NSpid:\t' + pid + ('\t' + namespace if namespace else '') + '\n')

    def test_flatpak_window_is_resolved_to_descendant_and_closed_by_id(self):
        target = self.exit.inspect(self.game)
        self.assertEqual(target, {'window': '200', 'pid': '60', 'started': '100',
                                  'launcher': '40', 'launcher_started': '100'})
        self.exit.close(self.game, target)
        self.assertEqual(self.calls[-1], ['xdotool', 'windowquit', '200'])
        self.assertFalse(any('key' in call for call in self.calls))

    def test_frontend_and_steam_loading_windows_are_never_closed(self):
        for window_class in ('emulationstation', 'Steam', 'steamwebhelper', ''):
            self.replies[('getwindowclassname', '200')] = window_class
            self.assertIsNone(self.exit.inspect(self.game))

    def test_unrelated_window_and_wrong_game_are_rejected(self):
        self.assertIsNone(self.exit.inspect({'system': 'steam', 'rom': 'Other.steam'}))
        self.process('60', '1', ['King Boo.x86_64'], namespace='7')
        self.assertIsNone(self.exit.inspect(self.game))

    def test_portal_parented_steam_game_requires_matching_app_id(self):
        rom = self.proc / 'King Boo.steam'
        rom.write_text('steam://rungameid/1778210\n')
        self.process('40', '1', ['python3', '/usr/bin/emulatorlauncher', '-system', 'steam', '-rom', str(rom)])
        self.process('60', '1', ['King Boo.x86_64'], namespace='7')
        environment = self.proc / '60' / 'environ'
        environment.write_bytes(b'FLATPAK_ID=com.valvesoftware.Steam\0SteamAppId=1778210\0')
        target = self.exit.inspect(self.game)
        self.assertEqual(target['pid'], '60')
        environment.write_bytes(b'FLATPAK_ID=com.valvesoftware.Steam\0SteamAppId=40800\0')
        self.assertIsNone(self.exit.inspect(self.game))
        with self.assertRaises(OSError): self.exit.close(self.game, target)
        self.assertFalse(any('windowquit' in call for call in self.calls))

    def test_reused_pid_after_confirmation_is_rejected(self):
        target = self.exit.inspect(self.game)
        self.process('60', '50', ['King Boo.x86_64'], namespace='7', started='200')
        with self.assertRaises(OSError): self.exit.close(self.game, target)
        self.assertFalse(any('windowquit' in call for call in self.calls))

    def test_disappearing_window_does_not_dispatch_an_exit(self):
        target = self.exit.inspect(self.game)
        del self.replies[('getactivewindow',)]
        with self.assertRaises(OSError): self.exit.close(self.game, target)
        self.assertFalse(any('windowquit' in call for call in self.calls))

    @patch('game_exit.shutil.which', return_value='/usr/bin/ffmpeg')
    def test_screenshot_targets_only_the_active_game_window(self, _):
        target = self.exit.inspect(self.game)
        self.assertEqual(self.exit.tools(self.game, target), {'screenshot': None})
        original = self.exit.run
        captured = []
        def run(args, **kwargs):
            if args[0] != 'ffmpeg':
                return original(args, **kwargs)
            captured.append(args)
        self.exit.run = run
        self.exit.tap(self.game, target, 'screenshot')
        self.assertEqual(captured[0][captured[0].index('-window_id') + 1], '200')
        self.assertTrue(captured[0][-1].startswith('/userdata/screenshots/game-'))
        self.replies[('getactivewindow',)] = '100'
        with self.assertRaises(OSError): self.exit.tap(self.game, target, 'screenshot')
        self.assertEqual(len(captured), 1)

    def test_eden_uses_only_recognized_shortcuts_on_a_matching_active_window(self):
        game = {'system': 'switch', 'rom': 'Test.nsp'}
        self.process('40', '1', ['python3', 'switchlauncher.py', '-system', 'switch', '-rom', 'Test.nsp'])
        self.replies[('getwindowclassname', '200')] = 'eden'
        self.replies[('key', '--window', '200', 'F4')] = ''
        target = self.exit.inspect(game)
        cfg = self.proc / 'qt-config.ini'
        cfg.write_text(r'Shortcuts\Main%20Window\Continue\Pause%20Emulation\KeySeq=F4' + '\n'
                       r'Shortcuts\Main%20Window\Toggle%20Turbo%20Speed\KeySeq=Ctrl+Z' + '\n'
                       r'Shortcuts\Main%20Window\Audio%20Mute\Unmute\KeySeq=Alt+F4' + '\n')
        with patch('game_exit.SWITCH_CONFIG', cfg), patch('game_exit.shutil.which', return_value=None):
            self.assertEqual(self.exit.tools(game, target), {'pause': 'F4', 'fast_forward': 'ctrl+z'})
            self.exit.tap(game, target, 'pause')
            self.assertEqual(self.calls[-1], ['xdotool', 'key', '--window', '200', 'F4'])
            with self.assertRaises(OSError): self.exit.tap(game, target, 'mute')
            self.replies[('getwindowclassname', '200')] = 'other'
            with self.assertRaises(OSError): self.exit.tap(game, target, 'pause')
            self.assertEqual(sum('key' in call for call in self.calls), 1)

    def test_switch_controller_dialog_targets_main_window_same_process(self):
        self.exit.parent = lambda window: '200' if window == '201' else None
        self.game = {'system': 'switch', 'rom': 'Mario Kart 8 Deluxe.nsp'}
        self.process('40', '1', ['python3', '/userdata/system/switchlauncher.py',
                                '-system', 'switch', '-rom', '/userdata/roms/switch/Mario Kart 8 Deluxe.nsp'])
        self.replies.update({
            ('getactivewindow',): '201',
            ('getwindowclassname', '201'): 'eden',
            ('getwindowclassname', '200'): 'eden',
            ('getwindowpid', '201'): '7',
            ('search', '--onlyvisible', '--pid', '7'): '200\n201',
            ('getwindowgeometry', '--shell', '201'): 'WIDTH=800\nHEIGHT=600',
        })
        self.assertEqual(self.exit.inspect(self.game)['window'], '200')

    def test_dialog_cannot_redirect_exit_to_another_process(self):
        self.exit.parent = lambda window: '201'
        self.replies[('getwindowpid', '201')] = '999'
        self.assertIsNone(self.exit.inspect(self.game))

    def test_render_subwindows_are_never_the_exit_target(self):
        self.replies.update({
            ('search', '--onlyvisible', '--pid', '7'): '200\n201',
            ('getwindowclassname', '201'): 'King Boo.x86_64',
            ('getwindowgeometry', '--shell', '201'): 'WIDTH=2000\nHEIGHT=1200',
        })
        self.assertEqual(self.exit.inspect(self.game)['window'], '200')

    def test_ambiguous_launchers_are_rejected(self):
        self.process('41', '1', ['python3', '/usr/bin/emulatorlauncher', '-system', 'steam',
                                '-rom', '/userdata/roms/steam/King Boo.steam'])
        self.assertIsNone(self.exit.inspect(self.game))


if __name__ == '__main__':
    unittest.main()
