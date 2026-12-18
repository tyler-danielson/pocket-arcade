"""The kiosk's cursor theme is transparent, private, complete and repeatable."""
import ctypes as C
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pi'))
import invisible_cursor
import kiosk


class CursorTests(unittest.TestCase):
    def test_file_contains_one_valid_fully_transparent_argb_pixel(self):
        raw = invisible_cursor.cursor_bytes()
        self.assertEqual(len(raw), 68)
        self.assertEqual(struct.unpack_from('<4sIII', raw), (b'Xcur', 16, 0x10000, 1))
        kind, size, position = struct.unpack_from('<III', raw, 16)
        self.assertEqual((kind, size, position), (0xfffd0002, 24, 28))
        self.assertEqual(struct.unpack_from('<9I', raw, position), (36, kind, size, 1, 1, 1, 0, 0, 0))
        self.assertEqual(struct.unpack_from('<I', raw, 64)[0], 0)

    def test_installed_xcursor_library_loads_the_generated_image(self):
        try:
            library = C.CDLL('libXcursor.so.1')
        except OSError:
            self.skipTest('Installed Xcursor loader is a Linux validation check')
        class Image(C.Structure):
            _fields_ = [(name, C.c_uint32) for name in
                        ('version', 'size', 'width', 'height', 'xhot', 'yhot', 'delay')] + [('pixels', C.POINTER(C.c_uint32))]
        library.XcursorFilenameLoadImage.argtypes = [C.c_char_p, C.c_int]
        library.XcursorFilenameLoadImage.restype = C.POINTER(Image)
        library.XcursorImageDestroy.argtypes = [C.POINTER(Image)]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'cursor'
            path.write_bytes(invisible_cursor.cursor_bytes())
            image = library.XcursorFilenameLoadImage(os.fsencode(path), 24)
            self.assertTrue(image)
            try:
                self.assertEqual((image.contents.width, image.contents.height), (1, 1))
                self.assertEqual(image.contents.pixels[0], 0)
            finally:
                library.XcursorImageDestroy(image)

    def test_theme_is_private_covers_aliases_and_preserves_unrelated_environment(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'icons'
            aliases = Path(directory) / 'system'
            aliases.mkdir()
            (aliases / ('a' * 32)).write_bytes(b'not copied')
            environment = {'ARCADE_DISPLAY_TRANSFORM': '180', 'XCURSOR_THEME': 'visible', 'OTHER': 'kept'}
            invisible_cursor.configure(environment, root, aliases)
            self.assertEqual(environment['ARCADE_DISPLAY_TRANSFORM'], '180')
            self.assertEqual(environment['OTHER'], 'kept')
            self.assertEqual(environment['XCURSOR_PATH'], str(root))
            self.assertEqual(environment['XCURSOR_THEME'], 'ArcadeInvisible')
            for name in ['default', 'left_ptr', 'pointer', 'hand1', 'hand2', 'text', 'xterm',
                         'watch', 'wait', 'progress', 'move', 'ew-resize', 'a' * 32]:
                self.assertEqual((root / 'ArcadeInvisible/cursors' / name).read_bytes(), invisible_cursor.cursor_bytes())
            self.assertIn('Inherits=ArcadeInvisible', (root / 'default/index.theme').read_text())
            self.assertEqual((aliases / ('a' * 32)).read_bytes(), b'not copied')

    def test_repeated_start_does_not_rewrite_cursor_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            invisible_cursor.configure({}, root, root / 'missing')
            path = root / 'ArcadeInvisible/cursors/default'
            before = path.stat().st_mtime_ns
            invisible_cursor.configure({}, root, root / 'missing')
            self.assertEqual(path.stat().st_mtime_ns, before)

    def test_kiosk_configures_theme_before_cage_and_keeps_rotation(self):
        class StopExec(BaseException): pass
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            with patch.dict(os.environ, {'ARCADE_DISPLAY_URL': 'http://127.0.0.1:8088/panel',
                                         'ARCADE_DISPLAY_TRANSFORM': '180'}), \
                 patch('kiosk.Path.home', return_value=Path(directory)), \
                 patch('kiosk.sys.argv', ['kiosk.py']), \
                 patch('kiosk.os.getuid', return_value=1000, create=True), \
                 patch('kiosk.urlopen') as urlopen, \
                 patch('kiosk.configure_cursor', side_effect=lambda: calls.append('cursor')), \
                 patch('kiosk.os.execv', side_effect=lambda *args: (_ for _ in ()).throw(StopExec())) as execute:
                urlopen.return_value.__enter__.return_value.status = 200
                with self.assertRaises(StopExec):
                    kiosk.main()
                self.assertEqual(calls, ['cursor'])
                self.assertEqual(execute.call_args.args[0], '/usr/bin/cage')
                self.assertEqual(execute.call_args.args[1][-1], '--client')


if __name__ == '__main__':
    unittest.main()
