"""Offline tests. The fixture never contacts an external metadata provider."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
from zipfile import ZipFile
import zlib

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from arcaccess import scraper
from test_nas_library import Fixture


class ScraperTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.f = Fixture(self.root)
        self.f.api.scraper = scraper.Scraper(self.root)
        self.row = self.f.browse(query='race night')['games'][0]
        self.gid, self.key = self.row['id'], self.row['key']
        self.file = '12345678-1234-1234-1234-123456789abc.png'
        games = ET.Element('LaunchBox')
        snes = scraper.PLATFORMS['snes']
        for gid, system, title in [('1',snes,'Race Night'),('2','Arcade','Race Night'),
                                   ('3',snes,'Duplicate'), ('4',snes,'Duplicate')]:
            item = ET.SubElement(games, 'Game')
            for tag, value in [('DatabaseID',gid),('Name',title),('Platform',system),('ReleaseType','Released'),
                               ('MaxPlayers','2'),('Genres','Racing; Sports'),('ReleaseDate','1994-10-02'),
                               ('Developer','Test'),('Publisher','Studio'),('Overview','Race & win!')]:
                ET.SubElement(item,tag).text = value
        ET.SubElement(games, 'GameAlternateName').extend(
            [ET.fromstring('<AlternateName>Night Racer</AlternateName>'), ET.fromstring('<DatabaseID>1</DatabaseID>')])
        for kind,file in [('Box - Front','../../secret.png'),('Box - Front',self.file),
                          ('Screenshot - Gameplay',self.file.replace('1','a'))]:
            entry = ET.SubElement(games,'GameImage')
            for tag,value in [('Type',kind),('DatabaseID','1'),('FileName',file)]:
                ET.SubElement(entry,tag).text = value
        with ZipFile(self.root/'games.zip','w') as z:
            z.writestr('Metadata.xml',ET.tostring(games))
            z.writestr('Mame.xml','<LaunchBox><MameFile><FileName>test1</FileName><Name>Race Night</Name></MameFile></LaunchBox>')
        self.index = self.root/scraper.INDEX
        scraper.build_index(self.root/'games.zip',self.index)

    def fake_image(self, file, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'\xff\xd8\xff' + path.name.encode())

    def test_requires_unique_platform_match_and_safe_image_names(self):
        self.assertEqual(scraper.match(self.index,'snes','Race Night (U) [!]')['files']['boxart'],[self.file])
        self.assertEqual(scraper.match(self.index,'snes','Night Racer (USA)')['id'],1)
        self.assertEqual(scraper.match(self.index,'mame','TEST1')['id'],2)
        for name in ['Duplicate','Race Night 2','Race']:
            self.assertIsNone(scraper.match(self.index,'snes',name))
        self.assertIsNone(scraper.match(self.index,'nes','Race Night'))
        with self.assertRaises(ValueError):
            scraper.media_path(self.root,'../../unsafe','image')

    def test_preview_only_downloads_the_cover_and_reuses_it_on_import(self):
        import base64
        api = self.f.api
        before = api.version()
        with patch.object(scraper,'preview_jpeg',side_effect=lambda p:p.read_bytes()), \
             patch.object(scraper,'save_image',side_effect=self.fake_image) as fetch:
            raw = base64.b64decode(api.preview(self.key)['image'])
            self.assertTrue(raw.startswith(bytes.fromhex('ffd8ff')))
            self.assertTrue(api.preview(self.key)['image'])
            self.assertEqual(fetch.call_count,1)
            self.assertEqual(fetch.call_args.args[0],self.file)
            self.assertEqual(api.version(),before)
            self.assertNotIn(self.gid,self.f.games)
            self.assertFalse((self.root/'snes'/'.arcade-library').exists())
            self.assertNotIn('error',self.f.change({self.key:'nas'}))
            self.assertEqual(fetch.call_count,2)  # Only the screenshot was missing.
            self.assertEqual(self.f.games[self.gid]['scraped']['media'],{'boxart':True,'image':True})
            self.assertEqual(base64.b64decode(api.preview(self.key)['image']),raw)

    def test_unknown_preview_key_and_no_match_have_no_side_effects(self):
        api = self.f.api
        with patch.object(scraper,'download') as download:
            for key in ['../rom','0'*32,None]:
                with self.assertRaises(ValueError):
                    api.preview(key)
            self.assertIsNone(api.preview(self.f.browse(system='switch')['games'][0]['key'])['image'])
            self.assertIsNone(api.preview(self.f.gid)['image'])
            download.assert_not_called()
        self.assertFalse(api.state['entries'])

    def test_automatic_info_and_cached_art_survive_storage_and_visibility(self):
        with patch.object(scraper,'save_image',side_effect=self.fake_image) as fetch:
            self.assertNotIn('error', self.f.change({self.key:'nas'}))
            game = self.f.games[self.gid]
            self.assertEqual(game['name'],'Race Night')
            self.assertIn(self.gid,game['cover_url'])
            self.assertEqual(game['scraped']['year'],'1994')
            self.assertEqual(game['scraped']['players'],'2')
            self.assertEqual(game['scraped']['media'],{'boxart':True,'image':True})
            xml = ET.fromstring(game['metadata'])
            self.assertEqual(xml.findtext('desc'),'Race & win!')
            self.assertEqual(xml.findtext('genre'),'Racing, Sports')
            self.assertEqual(scraper.media_file(game,self.root/'snes','image').name,'image.jpg')
            self.assertEqual(scraper.media_file(game,self.root/'snes','boxart').name,'boxart.jpg')
            self.assertFalse((self.root/'snes/gamelist.xml').exists())
            self.f.change({self.key:'hide'})
            self.assertNotIn(self.gid,self.f.games)
            self.f.change({self.key:'local'})
            self.assertEqual(game['scraped'],self.f.games[self.gid]['scraped'])
            self.assertEqual(fetch.call_count,2)

    def test_failed_art_does_not_block_game_and_can_be_retried(self):
        with patch.object(scraper,'save_image',side_effect=OSError('offline')):
            self.assertNotIn('error',self.f.change({self.key:'nas'}))
        self.assertIn(self.gid,self.f.games)
        self.assertEqual(self.f.browse(query='race night')['games'][0]['infoStatus'],'text')
        self.assertFalse(self.f.games[self.gid]['cover_url'])
        with patch.object(scraper,'save_image',side_effect=self.fake_image):
            self.assertNotIn('error',self.f.change({self.key:'retry'}))
        self.assertTrue(self.f.games[self.gid]['cover_url'])
        self.assertEqual(self.f.games[self.gid]['storage'],'nas')
        self.assertIn('error',self.f.change({self.f.gid:'retry'}))

    def test_network_failure_and_unmatched_titles_remain_available(self):
        with patch.object(scraper.Scraper,'ensure_index',side_effect=OSError('offline')):
            self.assertNotIn('error',self.f.change({self.key:'nas'}))
        self.assertEqual(self.f.games[self.gid]['name'],self.row['name'])
        self.assertNotIn('scraped',self.f.games[self.gid])
        self.assertEqual(self.f.browse(query='race night')['games'][0]['infoStatus'],'unavailable')
        switch = self.f.browse(system='switch')['games'][0]
        self.assertNotIn('error',self.f.change({switch['key']:'nas'}))
        self.assertEqual(self.f.browse(system='switch')['games'][0]['infoStatus'],'unmatched')

    def test_single_file_zip_identity_and_ambiguous_hashes(self):
        file = self.root/'odd.zip'
        with ZipFile(file,'w') as z:
            z.writestr('data.sfc',b'data')
        crc = zlib.crc32(b'data')
        text = f'game (\n name "Race Night (USA)"\n rom ( name "game.sfc" size 4 crc {crc:08X} )\n)'
        (self.root/'snes-no-intro.dat').write_text(text)
        self.assertEqual(self.f.api.scraper.identify('snes',file),'Race Night (USA)')
        self.assertIsNone(scraper.checksum_table(text+'\n'+text.replace('Race Night','Another'))[4,crc])
        with ZipFile(file,'a') as z:
            z.writestr('game2.sfc',b'other')
        self.assertIsNone(scraper.fingerprint(file))

    def test_imported_games_backfill_once_without_changing_storage_ids_or_hidden_list(self):
        f = self.f
        f.api.scraper = None
        self.assertNotIn('error', f.change({self.key:'nas',f.gid:'hide'}))
        old = f.api.state
        f.api.scraper = scraper.Scraper(self.root)
        with patch.object(scraper,'save_image',side_effect=self.fake_image) as fetch:
            self.assertFalse(f.api.backfill())
            f.reload()
            self.assertFalse(f.api.backfill())
        self.assertEqual(set(f.games),{self.gid})
        self.assertEqual(fetch.call_count,2)
        self.assertEqual(old['hidden'],f.api.state['hidden'])
        self.assertEqual(f.games[self.gid]['storage'],'nas')
        self.assertTrue(f.games[self.gid]['scraped'])
        self.assertNotIn('scrape',old['entries'][self.key])

    def test_cancel_during_lookup_preserves_selection(self):
        with patch.object(scraper.Scraper,'ensure_index',side_effect=InterruptedError()):
            job = self.f.change({self.key:'nas'})
        self.assertIn('Cancelled',job['message'])
        self.assertNotIn(self.gid,self.f.games)


if __name__=='__main__':
    unittest.main()
