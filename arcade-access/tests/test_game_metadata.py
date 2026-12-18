"""Exercise real library and projection paths without touching the cabinet."""
import base64
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

from test_nas_library import Fixture
from test_steam_library import sample_steam
from arcaccess import game_metadata as meta, nas_library as lib
from arcaccess.agent import Agent
from arcaccess.server import App
from arcaccess.artwork import Covers

try:
    from PIL import Image
except ImportError:
    Image = None


def upload(color):
    out = BytesIO()
    Image.new('RGBA' if len(color) == 4 else 'RGB', (90, 120), color).save(out, format='PNG')
    return base64.b64encode(out.getvalue()).decode('ascii')


class MetadataTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.f = Fixture(Path(tmp.name).resolve())
        self.gid = self.f.gid
        self.api = self.f.api
        self.source = self.f.original_games[self.gid]
        self.source.update(age_min=17, age_label='M', metadata=(
            '<game><name>Original</name><desc>First</desc><genre>Action</genre>'
            '<releasedate>19961013T000000</releasedate><playcount>123</playcount>'
            '<favorite>true</favorite><video>./videos/clip.mp4</video><other test="x"/></game>'))
        self.f.reload()

    def read(self, key=None):
        return self.api.handle(dict(action='metadata', key=key or self.gid))

    def save(self, key=None, **data):
        result = self.api.handle(dict(action='save-metadata', key=key or self.gid,
                                      version=self.api.version(), **data))
        self.assertTrue(result['pending'])
        self.f.reload()
        return result

    def test_native_edits_are_reversible_and_preserve_access_and_unknown_fields(self):
        self.assertEqual(self.read()['original']['releasedate'], '1996-10-13')
        desc = 'Line one\nEscaped <tag> & café 🎮'
        self.save(fields=dict(name='New Edition', desc=desc, releasedate='2000-02-29',
                              players='1–4', rating='0.9', genre='', lang='en', tags='co-op'))
        game = self.f.games[self.gid]
        self.assertEqual((game['age_min'], game['age_label']), (17, 'M'))
        self.assertEqual(game['scraped']['year'], '2000')
        self.assertTrue(game['scraped']['media']['video'])
        entry = ET.fromstring(game['metadata'])
        self.assertEqual(entry.findtext('name'), 'New Edition')
        self.assertEqual(entry.findtext('desc'), desc)
        self.assertIsNone(entry.find('genre'))
        self.assertEqual(entry.findtext('rating'), '0.9')
        self.assertEqual(entry.findtext('releasedate'), '20000229T000000')
        self.assertEqual(entry.find('other').get('test'), 'x')
        self.assertEqual(entry.findtext('playcount'), '123')
        self.assertEqual(entry.findtext('favorite'), 'true')
        self.assertEqual(self.f.browse(query='New Edition')['games'][0]['id'], self.gid)
        self.assertEqual(self.f.browse(filter='edited')['total'], 1)
        self.assertEqual(self.source['name'], 'Original')
        self.api = lib.GameLibrary(self.api.agent)
        self.assertEqual(self.read()['fields']['desc'], desc)
        self.save(fields={'desc': None})
        self.assertEqual(self.read()['fields']['desc'], 'First')
        self.assertEqual(self.read()['fields']['name'], 'New Edition')
        self.save(fields={tag:None for tag in self.read()['edited']})
        self.assertEqual(self.f.games[self.gid], self.source)

    def test_nas_edits_survive_storage_switch_scrape_hide_and_rescan(self):
        f = self.f
        row = f.browse(query='Race Night')['games'][0]
        key, gid = row['key'], row['id']
        self.assertNotEqual(key, gid)
        self.save(key, fields=dict(name='Night Run', desc='My notes'))
        self.assertNotIn(gid, f.games)
        self.assertFalse(self.api.state['entries'])
        self.api.perform(None)
        with patch.object(lib, 'MOUNT', f.mount):
            self.assertNotIn('error', f.change({key:'nas'}))
            self.assertEqual(f.games[gid]['name'], 'Night Run')
            self.assertNotIn('error', f.change({key:'local'}))
            self.assertNotIn('error', f.change({key:'hide'}))
            self.assertNotIn(gid, f.games)
            self.assertEqual(self.read(key)['fields']['desc'], 'My notes')
            self.assertNotIn('error', f.change({key:'local'}))
        record = self.api.state['entries'][key]
        self.assertNotEqual(record['name'], 'Night Run')
        record['scrape'] = dict(info=dict(desc='Updated scraper', players='4', name='Race Night'))
        self.save(key, fields={'genre':'Adventure'})
        self.assertEqual(f.games[gid]['scraped']['desc'], 'My notes')
        self.assertEqual(f.games[gid]['scraped']['players'], '4')
        self.save(key, fields={'desc':None})
        self.assertEqual(f.games[gid]['scraped']['desc'], 'Updated scraper')

    def test_steam_edit_before_install_does_not_install(self):
        sample_steam(self.f)
        row = self.f.browse(system='steam', query='102')['games'][0]
        key = row['key']
        self.assertEqual(self.read(key)['fields']['developer'], 'Example Studio')
        self.save(key, fields=dict(name='Moon Circuit', publisher='Studio'))
        self.api.installer.assert_not_called()
        self.assertNotIn(row['id'], self.f.games)
        self.assertNotIn('error', self.f.change({key:'steam'}))
        game = self.f.games[row['id']]
        self.assertEqual(game['name'], 'Moon Circuit')
        self.assertEqual(game['scraped']['year'], '2021')
        self.assertEqual(self.f.browse(query='Moon Racer')['games'][0]['name'], 'Moon Circuit')
        self.assertEqual(game['scraped']['publisher'], 'Studio')

    def test_reject_invalid_targets_stale_updates_and_protected_fields(self):
        for fields in ({'name':' '}, {'rating':'nan'}, {'releasedate':'2021-02-29'},
                       {'name':'bad\x00name'}, {'desc':'x'*8001}, {'path':'/outside'},
                       {'emulator':'other'}, {'kidgame':'true'}, {'favorite':'true'}, {'hidden':'true'}):
            with self.subTest(fields=list(fields)), self.assertRaises(ValueError):
                self.save(fields=fields)
        for images in ({'boxart':'../../game'}, {'video':'AA=='}, {'path':None}):
            with self.assertRaises(ValueError):
                self.save(fields={'name':'Must stay original'}, images=images)
        self.assertFalse((self.f.root/lib.MANIFEST).exists())
        with self.assertRaises(ValueError):
            self.read('../private')
        old = self.api.version()
        self.save(fields={'name':'New name'})
        with self.assertRaisesRegex(ValueError, 'changed'):
            self.api.handle(dict(action='save-metadata', version=old, key=self.gid, fields={'name':'stale'}))
        self.api.job = {'running':True}
        with self.assertRaisesRegex(ValueError, 'Wait'):
            self.save(fields={'name':'busy'})
        self.assertEqual(self.read()['fields']['name'], 'New name')

    @unittest.skipUnless(Image, 'Requires Pillow')
    def test_cover_screen_logo_project_independently_and_refresh_pi_cache(self):
        with self.assertRaises(ValueError):
            self.save(images={'boxart':upload((1,2,3)), 'image':'AA=='})
        self.assertFalse((self.f.root/lib.MANIFEST).exists())
        colors = dict(boxart=(250,0,0), image=(0,250,0), marquee=(0,0,250,105))
        self.save(images={tag:upload(color) for tag,color in colors.items()})
        self.assertEqual(set(self.read()['images']), set(colors))
        self.assertTrue(self.api.preview(self.gid)['image'])
        self.assertTrue(self.api.handle(dict(action='metadata-preview',key=self.gid,kind='image'))['image'])
        self.api.agent.covers = Covers()
        class RPC:
            def call(_, path, body, **kw):
                self.assertEqual(path, '/cover')
                return Agent.cover(self.api.agent, body)
        app = App(self.f.root, {}, rpc=RPC())
        self.addCleanup(app.store.db.close)
        app.store.update_catalog(list(self.f.games.values()))
        for kind in (None, 'image', 'marquee'):
            raw = app.cover(self.gid, full=True, kind=kind)
            with Image.open(BytesIO(raw)) as bitmap:
                expected = colors[kind or 'boxart']
                self.assertEqual(len(bitmap.getbands()), len(expected))
                for a, b in zip(bitmap.getpixel((0,0)), expected):
                    self.assertLessEqual(abs(a-b), 3)
        first = app.cover(self.gid, full=True, kind='image')
        self.save(images={'image':upload((20,45,75))})
        app.store.update_catalog(list(self.f.games.values()))
        self.assertNotEqual(app.cover(self.gid, full=True, kind='image'), first)
        self.save(images={'boxart':None, 'image':None, 'marquee':None})
        self.assertEqual(self.f.games[self.gid], self.source)
        self.assertIsNone(self.api.preview(self.gid)['image'])


if __name__ == '__main__':
    unittest.main()
