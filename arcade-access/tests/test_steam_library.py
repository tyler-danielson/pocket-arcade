"""Disposable Steam caches, launcher destinations and library selections."""
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arcaccess import steam_library as steam
from arcaccess import steam_install
from arcaccess.common import game_id
from test_nas_library import Fixture


def binary(values, names=None):
    out = bytearray()
    for key, value in values.items():
        out.append(0 if isinstance(value, dict) else 2 if isinstance(value, int) else 1)
        if names is None:
            out.extend(key.encode()+b'\0')
        else:
            out.extend(struct.pack('<I', names.setdefault(key,len(names))))
        if isinstance(value, dict):
            out.extend(binary(value,names))
        elif isinstance(value, int):
            out.extend(struct.pack('<I',value))
        else:
            out.extend(value.encode()+b'\0')
    return bytes(out)+b'\x08'


def fake_install(agent, root, games, progress):
    for game in games:
        app = game['steamId']
        progress('Downloading '+game['name'], 64, 128)
        (root/'steamapps'/'common'/app).mkdir(exist_ok=True)
        (root/'steamapps'/f'appmanifest_{app}.acf').write_text(
            f'"AppState" {{ "appid" "{app}" "installdir" "{app}" "StateFlags" "4" "SizeOnDisk" "256" }}')


def sample_steam(f):
    root = f.root/'client'
    cache = root/'appcache'
    cache.mkdir(parents=True)
    library = f.root/'steam'
    library.mkdir()
    system = f.systems['steam'] = ET.Element('system')
    ET.SubElement(system,'path').text = str(library)
    ET.SubElement(system,'fullname').text = 'Steam'
    ET.SubElement(system,'extension').text = '.steam'
    launcher = library/'Harbor.steam'
    launcher.write_bytes(b'steam://rungameid/101\n')
    gid = game_id('steam', launcher.name)
    f.original_games[gid] = dict(id=gid,system='steam',system_name='Steam',name='Harbor',
                                 path=str(launcher),relative=launcher.name,metadata='')
    apps = root/'steamapps'
    (apps/'common'/'Harbor').mkdir(parents=True)
    (apps/'appmanifest_101.acf').write_text(
        '"AppState" { "appid" "101" "installdir" "Harbor" "StateFlags" "4" "SizeOnDisk" "4096" }')
    packages = struct.pack('<II',0x06565528,1)
    for package, ids in [(0,[107]), (12,[101,102,103,104,105,106,108])]:
        values = {str(i):v for i,v in enumerate(ids)}
        packages += struct.pack('<I',package)+bytes(32)+binary({str(package):{'appids':values}})
    (cache/'packageinfo.vdf').write_bytes(packages+b'\xff'*4)
    records, names = b'', {}
    for app, title, kind in [(101,'Harbor','Game'),(102,'Moon Racer','game'),(103,'Valley','Game'),
                             (104,'Map Pack','DLC'),(105,'Runtime','Tool'),(106,'Trial Demo','Game'),
                             (107,'Public only','Game'),(108,'Demo App','Demo'),(109,'Unrelated','Game')]:
        common = {'type':kind, 'name':title, 'oslist':'linux,windows', 'primary_genre':'9',
                  'controller_support':'full', 'steam_release_date':'1609459200',
                  'associations':{'0':{'type':'developer','name':'Example Studio'}}}
        doc = binary({'appinfo':{'common':common}}, names)
        records += struct.pack('<II',app,len(doc)+60)+bytes(60)+doc
    records += bytes(4)
    index = struct.pack('<I',len(names))+b''.join(k.encode()+b'\0' for k in names)
    (cache/'appinfo.vdf').write_bytes(struct.pack('<IIQ',0x07564429,1,16+len(records))+records+index)
    f.api.steam = steam.SteamLibrary(root)
    f.api.installer = Mock(side_effect=fake_install)
    f.api.cache = None
    f.reload()
    return root


class SteamTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.f = Fixture(Path(temp.name).resolve())
        self.root = sample_steam(self.f)
        self.row = self.f.browse(system='steam',query='102')['games'][0]

    def test_library_is_read_only_and_filters_packages_and_installs(self):
        f = self.f
        page = f.browse(system='steam')
        self.assertEqual(page['steam'],dict(count=3, installed=1, shown=1, warning=''))
        self.assertEqual([g['name'] for g in page['games']], ['Harbor','Moon Racer','Valley'])
        self.assertEqual(f.browse(filter='download')['total'],2)
        self.assertEqual(f.browse(system='steam',filter='local')['total'],1)
        self.assertEqual(self.row['recommended'],'steam')
        self.assertFalse(self.row['visible'])
        self.assertFalse((f.root/'game-library.json').exists())
        self.assertFalse((f.root/'steam'/'.arcade-library').exists())
        self.assertEqual(len(f.games),2)
        f.api.installer.assert_not_called()

    def test_shards_variable_index_and_platform_estimate(self):
        cache = self.root/'appcache'/'appinfo'
        cache.mkdir()
        names = {}
        def depot(system, size):
            return dict(config=dict(oslist=system),manifests=dict(public=dict(size=str(size))))
        common = dict(type='game',name='Moon Racer',oslist='windows,linux')
        depots = {'1':depot('linux',1024), '2':depot('windows',2048),
                  '3':dict(depot('linux',16),dlcappid='200')}
        body = b''.join(bytes(20)+binary(dict(appinfo=dict(appid=app,common=common,depots=depots)),names)
                        for app in [109,102])
        keys = b''.join(k.encode()+b'\0' for k in names)
        index = bytes(162)
        header = struct.pack('<11I',0x0756442a,1,0,256,2,len(index),len(names),len(keys),len(body),0,0)
        shard = cache/'appinfo_07.vdf'
        shard.write_bytes(header+index+keys+body)
        page = self.f.browse(system='steam',refreshSteam=True)
        self.assertEqual([r['steamId'] for r in page['games'] if not r.get('native')],['102'])
        self.assertEqual(next(r for r in page['games'] if r.get('steamId')=='102')['installSize'],1024)
        shard.write_bytes(header+index+keys+body[:-1])
        self.assertTrue(self.f.browse(refreshSteam=True)['steam']['warning'])

    def test_verify_completed_install_before_adding_and_skip_installed(self):
        f = self.f
        f.api.installer = Mock()
        result = f.change({self.row['key']:'steam'})
        self.assertIn('did not finish',result['error'])
        self.assertNotIn(self.row['id'],f.games)
        self.assertFalse((f.root/'steam'/'.arcade-library').exists())
        f.api.installer.side_effect = fake_install
        self.assertNotIn('error',f.change({self.row['key']:'steam'}))
        self.assertEqual(f.browse(system='steam')['steam']['installed'],2)
        f.change({self.row['key']:'hide'})
        f.change({self.row['key']:'steam'})
        self.assertEqual(f.api.installer.call_count,2)

    def test_partial_failure_cancel_and_space_do_not_publish(self):
        f = self.f
        path = self.root/'steamapps'/'appmanifest_102.acf'
        path.write_text('"appid" "102" "StateFlags" "1026" "BytesToDownload" "200" "BytesDownloaded" "50"')
        self.assertEqual(steam.install_state(self.root,'102')['downloaded'],50)
        changes = {self.row['key']:'steam', f.gid:'hide'}
        with patch('arcaccess.nas_library.shutil.disk_usage',return_value=Mock(free=10)):
            self.assertIn('space', f.change(changes)['error'])
        f.api.installer.assert_not_called()
        f.api.installer.side_effect = ValueError('Check Steam sign-in')
        self.assertIn('sign-in', f.change(changes)['error'])
        f.api.installer.side_effect = InterruptedError()
        self.assertIn('Cancelled',f.change(changes)['message'])
        self.assertIn(f.gid,f.games)
        self.assertNotIn(self.row['id'],f.games)
        self.assertFalse((f.root/'game-library.json').exists())
        with self.assertRaises(ValueError):
            steam_install.install_games(f.api.agent,self.root,[self.row],lambda *_:None)

    def test_download_uses_only_console_install_and_reports_bytes(self):
        proc = Mock()
        proc.poll.return_value = None
        progress = Mock()
        states = [{},dict(ready=False,download=100,downloaded=50),dict(ready=True)]
        with patch.object(steam_install,'install_state',side_effect=states), \
             patch.object(steam_install,'_Log') as events, patch.object(steam_install.time,'sleep'), \
             patch.object(steam_install.sp,'run') as call:
            events.return_value.read.return_value = ''
            steam_install._download(proc,{},'102','Moon Racer',progress)
        self.assertEqual(call.call_args.args[0],steam_install.CLIENT+['-console','+app_install','102'])
        progress.assert_any_call('Downloading Moon Racer',50,100)

    def test_waits_for_workshop_after_game_manifest_reports_ready(self):
        folder = self.root/'steamapps'/'workshop'
        folder.mkdir()
        file = folder/'appworkshop_101.acf'
        proc, progress = Mock(), Mock()
        proc.poll.return_value = None
        def tick(seconds):
            if progress.call_count == 2:
                file.write_text('"NeedsDownload" "1"')
                self.assertTrue(steam.workshop_pending(self.root,'101'))
            elif progress.call_count == 4:
                file.write_text('"NeedsDownload" "0" "NeedsUpdate" "0"')
        with patch.object(steam_install,'STEAM',self.root), patch.object(steam_install.time,'sleep',tick):
            steam_install._finish(proc,'101','Harbor',progress)
        progress.assert_any_call('Downloading Workshop content for Harbor',0,0)
        self.assertFalse(steam.workshop_pending(self.root,'101'))
        self.assertEqual(progress.call_count,10)

    def test_steam_reservation_blocks_launch_and_is_released_on_error(self):
        from arcaccess.agent import Agent
        agent = Agent({'enabled':True},self.f)
        harbor = self.f.browse(system='steam',filter='local')['games'][0]
        def fail_display():
            self.assertTrue(agent.steam_installing)
            with patch.object(agent,'permission',return_value=True):
                with self.assertRaisesRegex(ValueError,'Steam is installing'):
                    agent.launch({'game':harbor['id']})
                with self.assertRaisesRegex(ValueError,'Steam is installing'):
                    agent.authorize({'path':self.f.games[harbor['id']]['path'],'system':'steam'})
            raise ValueError('Private display unavailable')
        with patch.object(steam_install,'_in_use',side_effect=[True,False]), \
             patch.object(steam_install,'owner',return_value=None), \
             patch.object(steam_install,'release_for_install') as release, \
             patch.object(steam_install.time,'sleep') as wait, \
             patch.object(steam_install,'_display',side_effect=fail_display):
            with self.assertRaisesRegex(ValueError,'Private display unavailable'):
                steam_install.install_games(agent,steam.STEAM,[self.row],Mock())
        wait.assert_called_once()
        release.assert_called_once()
        self.assertFalse(agent.steam_installing)

    def test_native_hide_show_and_mixed_batch_preserve_app_and_permissions_identity(self):
        f = self.f
        harbor = f.browse(system='steam',filter='local')['games'][0]
        self.assertEqual(harbor['id'],game_id('steam','Harbor.steam'))
        self.assertEqual(harbor['size'],4096)
        original = Path(f.original_games[harbor['id']]['path'])
        snes = f.browse(query='Race Night')['games'][0]
        self.assertNotIn('error',f.change({harbor['key']:'hide',self.row['key']:'steam',snes['key']:'local'}))
        self.assertNotIn(harbor['id'], f.games)
        self.assertIn(snes['id'], f.games)
        self.assertEqual(original.read_bytes(),b'steam://rungameid/101\n')
        self.assertNotIn('error', f.change({harbor['key']:'steam'}))
        self.assertIn(harbor['id'],f.games)
        self.assertIn(self.row['id'],f.games)

    def test_generated_shortcut_metadata_and_later_batocera_duplicate(self):
        f, gid = self.f,self.row['id']
        self.assertNotIn('error',f.change({self.row['key']:'steam'}))
        game = f.games[gid]
        self.assertEqual(game['scraped']['developer'],'Example Studio')
        self.assertEqual(game['scraped']['year'],'2021')
        self.assertEqual(game['scraped']['genre'],'Racing')
        path = Path(game['path'])
        self.assertEqual(path.read_bytes(),b'steam://rungameid/102\n')
        auto = f.root/'steam'/'Moon Racer.steam'
        auto.write_bytes(path.read_bytes())
        key = game_id('steam',auto.name)
        f.original_games[key] = {**game, 'id':key, 'relative':auto.name, 'path':str(auto)}
        f.reload()
        self.assertNotIn(key,f.games)
        self.assertEqual(f.browse(query='Moon Racer')['total'],1)
        self.assertNotIn('error',f.change({gid:'hide'}))
        self.assertNotIn(key,f.games)
        self.assertNotIn(gid,f.games)
        self.assertTrue(auto.is_file() and path.is_file())
        self.assertNotIn('error',f.change({gid:'steam'}))
        self.assertIn(gid,f.games)
        path.write_bytes(b'steam://rungameid/103\n')
        f.original_games.pop(key)
        f.reload()
        self.assertNotIn(gid,f.games)

    def test_bad_or_missing_cache_and_stale_changes(self):
        f = self.f
        previous = f.api.version()
        (self.root/'steamapps'/'appmanifest_101.acf').write_text('"appid" "101" "StateFlags" "1026"')
        page=f.browse(system='steam',refreshSteam=True)
        self.assertEqual(page['steam']['installed'],0)
        self.assertEqual(page['games'][0]['steamStatus'],'incomplete')
        with self.assertRaises(ValueError):
            f.api.handle(dict(action='apply',version=previous,changes={self.row['key']:'steam'}))
        (self.root/'appcache'/'appinfo.vdf').write_bytes(b'broken')
        self.assertTrue(f.browse(refreshSteam=True)['steam']['warning'])
        self.assertEqual(f.browse(system='snes')['total'],2)
        self.assertEqual(f.browse(system='steam')['total'],3)

    def test_reject_files_commands_and_arbitrary_apps(self):
        f=self.f
        for key,mode in [(self.row['key'],'nas'),(self.row['key'],'local'),('999','steam'),
                         ('../gamelist.xml','steam'),(f.gid,'steam')]:
            with self.assertRaises(ValueError):
                f.api.handle(dict(action='apply',version=f.api.version(),changes={key:mode}))
        with self.assertRaises(ValueError):
            steam.shortcut(f.root,'1\n--other')
        with self.assertRaises(ValueError):
            f.api.steam.add(f.root/'steam','109')
        self.assertFalse((f.root/'game-library.json').exists())

    def test_hashed_art_preview_and_import(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest('Pillow is provided by Batocera')
        folder=self.root/'appcache'/'librarycache'/'102'/'asset'
        folder.mkdir(parents=True)
        Image.new('RGB',(80,120)).save(folder/'library_capsule.jpg')
        Image.new('RGB',(160,75)).save(folder/'library_header.jpg')
        self.assertTrue(self.f.api.preview(self.row['key'])['image'])
        self.assertFalse((self.f.root/'game-library.json').exists())
        self.f.change({self.row['key']:'steam'})
        game=self.f.games[self.row['id']]
        self.assertTrue(game['cover_url'])
        self.assertEqual(game['scraped']['media'],dict(boxart=True,image=True))


if __name__ == '__main__':
    unittest.main()
