"""Cover assets stay small, local to a game system, and behind admin login."""
import base64
from http.server import ThreadingHTTPServer
from io import BytesIO
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arcaccess.artwork import Covers, cover_path, cover_url
from arcaccess.agent import Agent
from arcaccess.common import game_id
from arcaccess.server import App, handler_for

try:
    from PIL import Image
except ImportError:
    Image = None


def metadata(**fields):
    entry = ET.Element('game')
    for key, value in fields.items():
        ET.SubElement(entry, key).text = str(value)
    return entry


def game_with_art(**fields):
    return {'metadata': ET.tostring(metadata(**fields), encoding='unicode')}


def png(width, height, pixels=True):
    """A small RGB fixture, or only a header for dimension-limit checks."""
    def chunk(kind, data):
        return struct.pack('!I', len(data)) + kind + data + struct.pack('!I', zlib.crc32(kind + data))
    raw = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('!2I5B', width, height, 8, 2, 0, 0, 0))
    data = zlib.compress((b'\0' + b'\x20\x80\xc0' * width) * height) if pixels else b''
    return raw + chunk(b'IDAT', data) + chunk(b'IEND', b'')


class CoverPathTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve() / 'roms'
        self.root.mkdir()
        self.inside = self.root / 'images'
        self.inside.mkdir()
        self.outside = Path(self.temp.name) / 'private.jpg'
        self.outside.write_bytes(b'private fixture')

    def test_prefer_boxart_then_thumbnail_then_image(self):
        for name in ('box.png', 'thumb.jpg', 'screen.webp'):
            (self.inside / name).write_bytes(b'fixture')
        entry = metadata(boxart='./images/box.png', thumbnail='./images/thumb.jpg', image='./images/screen.webp')
        self.assertEqual(cover_path(entry, self.root), self.inside / 'box.png')
        (self.inside / 'box.png').unlink()
        self.assertEqual(cover_path(entry, self.root), self.inside / 'thumb.jpg')
        (self.inside / 'thumb.jpg').unlink()
        self.assertEqual(cover_path(entry, self.root), self.inside / 'screen.webp')

    def test_traversal_absolute_outside_and_network_are_not_assets(self):
        values = ('../private.jpg', str(self.outside), 'https://example.invalid/private.jpg',
                  'file://' + str(self.outside), '//example.invalid/share/picture.png')
        for value in values:
            with self.subTest(value=value):
                self.assertIsNone(cover_path(metadata(image=value), self.root))

    def test_symlink_outside_is_rejected(self):
        link = self.inside / 'escape.jpg'
        try:
            link.symlink_to(self.outside)
        except OSError:
            self.skipTest('This host does not allow test symlinks')
        self.assertIsNone(cover_path(metadata(image='./images/escape.jpg'), self.root))

    def test_missing_directory_and_non_raster_files_are_not_assets(self):
        (self.inside / 'picture.svg').write_text('<svg/>')
        (self.inside / 'directory.png').mkdir()
        for value in ('images/missing.jpg', 'images/picture.svg', 'images/directory.png'):
            with self.subTest(value=value):
                self.assertIsNone(cover_path(metadata(image=value), self.root))
        self.assertIsNone(cover_path(None, self.root))

    def test_bad_preferred_path_can_fall_back_to_local_image(self):
        image = self.inside / 'safe.jpg'
        image.write_bytes(b'fixture')
        self.assertEqual(cover_path(metadata(boxart='../private.jpg', thumbnail='https://invalid/cover.png',
                                             image='./images/safe.jpg'), self.root), image)

    def test_url_has_only_game_identity_and_changes_when_art_changes(self):
        image = self.inside / 'safe.jpg'
        image.write_bytes(b'first fixture')
        entry = metadata(image='./images/safe.jpg')
        identity = game_id('snes', 'test.zip')
        first = cover_url(identity, entry, self.root)
        self.assertRegex(first, r'^/api/admin/cover/[a-f0-9]{32}\?v=[a-f0-9]{16}$')
        self.assertNotIn('safe.jpg', first)
        self.assertNotIn(str(self.root), first)
        image.write_bytes(b'changed fixture of different length')
        self.assertNotEqual(first, cover_url(identity, entry, self.root))
        self.assertEqual('', cover_url(identity, metadata(image='missing.png'), self.root))


@unittest.skipUnless(Image, 'Pillow decoding is tested on the Batocera host')
class ThumbnailTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / 'cover.png'
        self.covers = Covers()
        self.game = game_with_art(image='cover.png')

    def test_thumbnail_is_small_jpeg_with_preserved_aspect_ratio(self):
        self.path.write_bytes(png(400, 600))
        result = self.covers.get(self.game, self.root)
        self.assertTrue(result['ok'])
        raw = base64.b64decode(result['image'], validate=True)
        self.assertLess(len(raw), 20_000)
        with Image.open(BytesIO(raw)) as thumb:
            self.assertEqual(thumb.format, 'JPEG')
            self.assertLessEqual(thumb.width, 160)
            self.assertLessEqual(thumb.height, 200)
            self.assertAlmostEqual(thumb.width / thumb.height, 400 / 600, delta=.01)

    def test_missing_corrupt_and_malformed_metadata_are_graceful(self):
        for game in (self.game, {'metadata': '<broken'}, {'metadata': ''}):
            self.assertEqual(self.covers.get(game, self.root), {'ok': True, 'image': None})
        self.path.write_bytes(b'not a PNG')
        self.assertEqual(self.covers.get(self.game, self.root), {'ok': True, 'image': None})

    def test_large_file_is_rejected_before_decoding(self):
        with self.path.open('wb') as handle:
            handle.truncate(20_000_001)
        with patch.object(Image, 'open', side_effect=AssertionError('Should reject before decoding')):
            self.assertIsNone(self.covers.get(self.game, self.root)['image'])

    def test_huge_dimensions_and_pillow_bomb_are_graceful(self):
        for size in ((5000, 5000), (20000, 20000)):
            with self.subTest(size=size):
                self.path.write_bytes(png(*size, pixels=False))
                self.assertIsNone(self.covers.get(self.game, self.root)['image'])

    def test_cache_avoids_decoding_again_but_changed_asset_is_refreshed(self):
        self.path.write_bytes(png(20, 30))
        first = self.covers.get(self.game, self.root)
        with patch.object(Image, 'open', side_effect=AssertionError('Decoded cached image again')):
            self.assertEqual(self.covers.get(self.game, self.root), first)
        before = self.path.stat().st_mtime_ns
        self.path.write_bytes(png(40, 50))
        os.utime(self.path, ns=(before + 1_000_000_000, before + 1_000_000_000))
        second = self.covers.get(self.game, self.root)
        self.assertNotEqual(first['image'], second['image'])


class AgentCoverTests(unittest.TestCase):
    def setUp(self):
        self.identity = game_id('snes', 'test.zip')
        self.game = {'id': self.identity, 'system': 'snes', 'metadata': ''}
        self.views = SimpleNamespace(games={self.identity: self.game},
                                     systems={'snes': metadata(path='/userdata/roms/snes')})
        self.agent = Agent({'enabled': False}, views=self.views)
        self.agent.covers = Mock()

    def test_only_catalog_game_and_system_choose_the_asset(self):
        self.agent.cover({'game': self.identity, 'path': '/etc/shadow', 'folder': '/etc',
                          'metadata': '<game><image>/etc/shadow</image></game>'})
        self.agent.covers.get.assert_called_once_with(self.game, '/userdata/roms/snes')

    def test_unknown_game_or_file_path_cannot_reach_thumbnail_reader(self):
        for identity in ('../etc/shadow', '/userdata/roms/snes/picture.jpg', 'missing', None, {}):
            with self.subTest(identity=identity), self.assertRaisesRegex(ValueError, 'Unknown game'):
                self.agent.cover({'game': identity})
        self.agent.covers.get.assert_not_called()


class CoverWebTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        # The transport verifies JPEG's signature; decoding/size are tested above.
        self.jpeg = b'\xff\xd8\xff\xe0test thumbnail bytes'
        self.rpc = Mock()
        self.rpc.call.return_value = {'ok': True, 'image': base64.b64encode(self.jpeg).decode('ascii')}
        self.app = App(self.temp.name, {'agent': 'http://127.0.0.1:1', 'key': 'aa' * 32,
                                       'companion': 'http://127.0.0.1:1'}, rpc=self.rpc)
        self.addCleanup(self.app.store.db.close)
        self.identity = game_id('snes', 'test.zip')
        self.game = {'id': self.identity, 'name': 'Test game', 'system': 'snes',
                     'cover_url': f'/api/admin/cover/{self.identity}?v=first'}
        self.app.store.update_catalog([self.game])
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), handler_for(self.app))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.url = f'http://127.0.0.1:{self.server.server_port}'
        self.cookie = ''

    def login(self):
        token, _ = self.app.login()
        self.cookie = 'arcade_admin=' + token
        return token

    def request(self, path=None, headers=None):
        path = path or self.game['cover_url']
        request = urllib.request.Request(self.url + path, headers={'Cookie': self.cookie, **(headers or {})})
        try:
            response = urllib.request.urlopen(request, timeout=5)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            return response.status, response.read(), response.headers

    def test_unauthenticated_request_does_not_contact_arcade(self):
        self.assertEqual(self.request()[0], 401)
        self.rpc.call.assert_not_called()

    def test_signed_in_admin_gets_image_with_no_store_and_nosniff(self):
        self.login()
        status, body, headers = self.request()
        self.assertEqual((status, body), (200, self.jpeg))
        self.assertEqual(headers['Content-Type'], 'image/jpeg')
        self.assertEqual(headers['Cache-Control'], 'no-store')
        self.assertEqual(headers['X-Content-Type-Options'], 'nosniff')
        self.rpc.call.assert_called_once_with('/cover', {'game': self.identity}, timeout=10)

    def test_cached_asset_still_requires_unexpired_admin_session(self):
        token = self.login()
        self.assertEqual(self.request()[0], 200)
        self.assertEqual(self.request()[0], 200)
        self.assertEqual(self.rpc.call.call_count, 1)
        self.app.sessions[token]['expires'] = 0
        self.assertEqual(self.request()[0], 401)
        self.assertEqual(self.rpc.call.call_count, 1)

    def test_unknown_or_removed_game_never_uses_cached_asset(self):
        self.login()
        self.assertEqual(self.request('/api/admin/cover/..%2F..%2Fprivate.jpg')[0], 404)
        self.rpc.call.assert_not_called()
        self.assertEqual(self.request()[0], 200)
        self.app.store.update_catalog([])
        self.assertEqual(self.request()[0], 404)
        self.assertEqual(self.rpc.call.call_count, 1)

    def test_request_query_cannot_choose_upstream_file_or_cache_identity(self):
        self.login()
        self.assertEqual(self.request(self.game['cover_url'] + '&path=/etc/shadow&url=http://example.invalid')[0], 200)
        self.rpc.call.assert_called_once_with('/cover', {'game': self.identity}, timeout=10)

    def test_catalog_art_version_change_refreshes_cached_image(self):
        self.login()
        self.assertEqual(self.request()[0], 200)
        self.game['cover_url'] = f'/api/admin/cover/{self.identity}?v=changed'
        self.app.store.update_catalog([self.game])
        self.assertEqual(self.request()[0], 200)
        self.assertEqual(self.rpc.call.call_count, 2)

    def test_bad_or_oversized_payload_is_not_served_or_cached(self):
        self.login()
        for payload in ('not base64!', 'A' * 150_001, base64.b64encode(b'<svg/>').decode('ascii'), {'image': 'invalid'}):
            with self.subTest(payload_type=type(payload).__name__):
                self.rpc.call.return_value = {'ok': True, 'image': payload}
                self.assertEqual(self.request()[0], 503)
        self.rpc.call.return_value = {'ok': True, 'image': base64.b64encode(self.jpeg).decode('ascii')}
        self.assertEqual(self.request()[0], 200)
        self.assertEqual(self.rpc.call.call_count, 5)

    def test_missing_art_is_404_not_a_broken_json_image(self):
        self.login()
        self.rpc.call.return_value = {'ok': True, 'image': None}
        status, body, headers = self.request()
        self.assertEqual(status, 404)
        self.assertEqual(headers['Content-Type'], 'application/json')
        self.assertFalse(json.loads(body)['ok'])


if __name__ == '__main__':
    unittest.main()
