"""No network or real games required for automatic media checks."""
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_nas_library import Fixture
from arcaccess import media_sources as sources, nas_library
from arcaccess.auto_media import exists


class AutomaticMediaTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.f = Fixture(Path(tmp.name).resolve())
        self.lib = self.f.api
        self.gid = self.f.gid
        self.folder = self.f.root/'snes'
        self.pdf = b'%PDF-1.5\nTest\n%%EOF'
        for item in (patch.object(nas_library, 'MOUNT', self.f.mount),
                     patch.object(sources, 'archive_files', return_value={})):
            item.start()
            self.addCleanup(item.stop)

    def run_scan(self, force=False):
        self.lib.media.run(force=force)
        self.f.reload()
        return self.lib.handle(dict(action='status'))['mediaJob']

    def test_new_nas_game_and_existing_native_without_hidden_or_offered_titles(self):
        self.assertEqual(len(self.lib.media.tasks(False)), 1)
        row = self.f.browse(query='race night')['games'][0]
        self.f.change({row['key']:'demand'})
        self.assertNotEqual(row['id'], row['key'])
        for system, name in ((self.folder, 'Original-manual'), (self.f.mount/'SNES','Race Night (U)')):
            (system/'manuals').mkdir()
            (system/'manuals'/(name+'.pdf')).write_bytes(self.pdf)
        stats = self.run_scan()
        self.assertEqual((stats['manual'], stats['video'], stats['checked']), (2,0,2))
        self.assertEqual(self.lib.media.tasks(False), [])
        self.assertNotEqual(self.f.games[row['id']]['path'],str(self.f.source))
        self.assertFalse(Path(self.f.games[row['id']]['path']).exists())
        self.assertEqual(self.f.original_games[self.gid]['metadata'], '')
        self.assertFalse(self.lib.state.get('metadata'))
        self.assertIn('manual', self.f.games[row['id']]['edited'])
        self.assertTrue(self.f.games[row['id']]['scraped']['media']['manual'])
        self.assertEqual(self.lib.handle(dict(action='media-read', key=row['key'], kind='manual'))['size'],len(self.pdf))
        self.f.change({row['key']:'hide'})
        self.assertEqual([item[0]['id'] for item in self.lib.media.tasks(True)], [self.gid])

    def test_existing_media_custom_edits_clears_and_restore(self):
        (self.folder/'Original.pdf').write_bytes(self.pdf)
        (self.folder/'real.mp4').write_bytes(b'existing file')
        self.f.original_games[self.gid]['metadata'] = '<game><video>./real.mp4</video></game>'
        self.f.reload()
        self.assertEqual(self.run_scan()['manual'], 1)
        def save(**kwargs):
            self.lib.handle(dict(action='save-metadata', key=self.gid, version=self.lib.version(), **kwargs))
            self.f.reload()
        save(fields={'name':'New name'}, files={'manual':''})
        self.assertEqual(self.run_scan(force=True)['checked'], 0)
        self.assertFalse(self.lib.handle(dict(action='metadata', key=self.gid))['files'].get('manual'))
        save(files={'manual':None})
        editor = self.lib.handle(dict(action='metadata', key=self.gid))
        self.assertEqual(editor['files'], dict(manual='manual.pdf', video='real.mp4'))
        self.assertEqual(editor['edited'], ['name'])
        game = self.f.games[self.gid]
        self.assertEqual(set(game['edited']), {'name','manual'})
        self.assertEqual(game['name'], 'New name')
        self.assertEqual((self.folder/'real.mp4').read_bytes(), b'existing file')
        self.f.original_games[self.gid]['metadata'] = '<game><manual>./Original.pdf</manual></game>'
        self.f.reload()
        self.assertNotIn('manual', self.f.games[self.gid]['edited'])

    def test_bad_pdf_keeps_video_and_uses_short_retry(self):
        (self.folder/'Original.pdf').write_bytes(b'<html>Invalid</html>')
        (self.folder/'Original-video.mp4').write_bytes(b'clip')
        with patch('arcaccess.auto_media.prepare_video', side_effect=lambda src,dst:dst.write_bytes(b'prepared')):
            result = self.run_scan()
        self.assertEqual(result,dict(video=1,manual=0,checked=1,failed=1))
        game = self.f.games[self.gid]
        info = self.lib.handle(dict(action='media-read',game=self.gid,version=game['media_version'],kind='video'))
        self.assertEqual(info['size'],8)
        self.assertTrue(game['scraped']['media']['video'])
        checks = self.lib.state['media_checked'][self.gid]
        self.assertLess(checks['manual'],checks['video'])
        self.assertFalse(self.lib.pending)
        version = self.lib.version()
        self.run_scan(force=True)
        self.assertEqual(version,self.lib.version())

    def test_concurrent_override_wins_and_no_premature_projection(self):
        def edit(*args):
            self.assertFalse(self.lib.job.get('running'))
            self.lib.handle(dict(action='save-metadata',key=self.gid,version=self.lib.version(),files={'manual':''}))
            self.f.reload()
            return './manual.pdf'
        with patch('arcaccess.auto_media.prepare', side_effect=edit):
            self.lib.media.run()
        self.assertTrue(self.lib.media.wake.is_set())
        self.assertFalse(self.lib.state.get('auto_media'))
        self.assertEqual(self.lib.media.tasks(True)[0][-1], ['video'])

    def test_no_reference_outside_system_and_no_custom_overwrite(self):
        self.assertFalse(exists(self.folder,'../share/SNES/rom/Race Night (USA).zip'))
        (self.folder/'upload.pdf').write_bytes(self.pdf)
        self.lib.state['metadata'] = {self.gid:{'manual':'./upload.pdf','video':''}}
        self.assertFalse(self.lib.media.tasks(True))
        self.assertTrue(self.lib.handle(dict(action='find-media'))['mediaJob']['running'])
        self.assertFalse(self.lib.job.get('running'))
        self.lib.agent.playing = {'game':self.gid}
        self.assertTrue(self.lib.media.busy())

    def test_automatic_refresh_after_selection(self):
        row = self.f.browse(query='race night')['games'][0]
        from unittest.mock import Mock
        self.lib.scraper = Mock()
        self.lib.scraper.fetch.return_value = dict(status='unmatched')
        self.f.change({row['key']:'nas'})
        self.assertTrue(self.lib.media.wake.is_set())
        self.assertFalse(self.lib.media.retry)
        self.assertTrue(self.lib.media.job['running'])


class MediaProviders(unittest.TestCase):
    def test_individual_pdf_and_arcade_edition(self):
        src = sources.Sources()
        with patch.object(sources, 'archive_files', return_value={'document':('url','sha')}) as fetch:
            row = {'system':'mame', 'localName':'tmnt.zip'}
            self.assertEqual(list(src.find(row, [], 'manual')), [('url','sha')])
            self.assertIn('1989__Konami',fetch.call_args.args[0])
            self.assertFalse(list(src.find({**row,'localName':'tmnt2.zip'}, [], 'manual')))
            self.assertFalse(list(src.find({**row,'system':'sdlpop'}, [], 'manual')))
        with patch.object(sources,'archive_files', return_value={'NHL 98 (USA)':('url','sha')}):
            self.assertTrue(list(src.find({'system':'megadrive','localName':'NHL 98 (4) [b1].zip'}, [], 'video')))

    def test_sega_scans_use_region_and_reject_mismatched_pdf(self):
        docs = [dict(identifier='A_2000_U',title='Race (2000)(U)'),
                dict(identifier='A_2000_J',title='Race (2000)(J)')]
        with patch.object(sources,'read', return_value=json.dumps(dict(response=dict(docs=docs))).encode()):
            files = sources.sega_manuals('segadreamcastmanuals')
            self.assertEqual(sources.match(files,'Race (Japan)'), 'A_2000_J')
            self.assertEqual(sources.match(files,'Race (U)'), 'A_2000_U')
            self.assertFalse(sources.match(files,'Race (Europe)'))
        files = [dict(name=n+'.pdf',size='100',sha1='1'*40,format='Text PDF',source='derivative')
                 for n in ('A_2000_U','B')]
        with patch.object(sources,'read',return_value=json.dumps(dict(files=files)).encode()):
            self.assertEqual(list(sources.archive_files('A_2000_U','manual',single=True)), ['A_2000_U'])

    def test_exact_region_sequel_and_shortname(self):
        games = {'Wave Race 64 (USA) (Rev A)':1, 'Wave Race 64 (Japan)':2}
        self.assertEqual(sources.match(games,'Wave Race 64 (U) (V1.1) [!]'),1)
        self.assertIsNone(sources.match(games,'Wave Race 64'))
        self.assertIsNone(sources.match(games,'Wave Race 64 (E)'))
        self.assertIsNone(sources.match(games,'Wave Race 64 2 (USA)'))
        self.assertIsNone(sources.match({'tmnt2':1},'tmnt',True))
        self.assertEqual(sources.match({'Diddy Kong Racing (USA) (En,Fr) (Rev A)':1},'Diddy Kong Racing (U)'),1)

    def test_archive_rejects_non_original_traversal_and_private_files(self):
        items = [dict(source='original',name=name,sha1='a'*40,size='3') for name in
                 ['A.pdf','B.pdf','../Secret.pdf','good.pdf','wrong.mp4']]
        items[0]['private'] = True
        items[1]['source'] = 'derivative'
        with patch.object(sources,'read',return_value=json.dumps(dict(files=items)).encode()):
            self.assertEqual(list(sources.archive_files('SNESManuals','manual')), ['good'])
        with tempfile.TemporaryDirectory() as tmp, patch.object(sources,'download',return_value=None):
            with self.assertRaises(ValueError):
                sources.fetch('https://archive.org/download/a/file.pdf','a'*40,Path(tmp)/'in','manual')

    def test_no_untrusted_redirect_or_mismatched_steam_game(self):
        for host in ['archive.org.evil','archive.org@localhost','archive.org:80','x@ia.archive.org','127.0.0.1']:
            self.assertFalse(sources.trusted('https://'+host+'/game','archive.org'))
        movie = {'hls_h264':'https://video.akamai.steamstatic.com/store_trailers/1/id/master.m3u8'}
        content = dict(steam_appid=1, movies=[movie], manual_url='https://shared.steamstatic.com/apps/1/manual.pdf')
        with patch.object(sources,'read',return_value=json.dumps({'1':dict(success=True,data=content)}).encode()):
            self.assertEqual(sources.steam_sources('1'),{'video':movie['hls_h264'],'manual':content['manual_url']})
        content['steam_appid'] = 2
        with patch.object(sources,'read',return_value=json.dumps({'1':dict(success=True,data=content)}).encode()):
            self.assertEqual(sources.steam_sources('1'),{})
        self.assertEqual(sources.steam_sources('0&appids=1'),{})

    def test_bounded_steam_preview_and_rejected_external_segments(self):
        master = b'#EXTM3U\n#EXT-X-STREAM-INF:RESOLUTION=854x480\nvariant.m3u8'
        header = b'#EXTM3U\n#EXT-X-MAP:URI="parts/init.m4s"\n'
        url = 'https://video.steamstatic.com/store_trailers/1/a/master.m3u8'
        with patch.object(sources,'read', side_effect=[master,header+b'#EXTINF:3\nparts/a.m4s\n'*40]), \
             patch.object(sources,'download') as download:
            sources.steam_clip(url,BytesIO(),0)
            self.assertEqual(download.call_count,11)
        for bad in [b'../other.m4s',b'https://elsewhere/a.m4s',b'#EXT-X-KEY:URI="x"']:
            with patch.object(sources,'read',side_effect=[master,header+b'#EXTINF:3\n'+bad]), \
                 patch.object(sources,'download') as download, self.assertRaises(ValueError):
                sources.steam_clip(url,BytesIO(),0)
            download.assert_not_called()
