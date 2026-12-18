"""Run with unittest, or --preview for an isolated admin browser fixture."""
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arcaccess import nas_library as lib
from arcaccess.common import game_id


class Fixture:
    def __init__(self, root):
        self.root = root
        self.mount = root/'share'
        self.systems = {}
        for key, name, folder, extensions in [
                ('snes','Super Nintendo','SNES/rom','.smc .zip .sfc .7z'),
                ('ps2','PlayStation 2','ps2/roms','.iso .bin .mdf'),
                ('switch','Nintendo Switch','Switch/ROMs','.xci .nsp .nro .xci_config')]:
            (self.mount/folder).mkdir(parents=True)
            (root/key).mkdir()
            system = self.systems[key] = ET.Element('system')
            for tag, value in [('path',str(root/key)),('fullname',name),('extension',extensions)]:
                ET.SubElement(system,tag).text=value
        for name in ('Ridge Racer.iso','Track 2.bin'):
            (self.mount/'ps2/roms'/name).write_bytes(b'disc')
        for name in ('Base [0100000000001000][v0].nsp','Update [v1].nsp','Another [0100000000001800].nsp',
                     'Extras [0100000000001001].nsp','Game_v65536.nsp','menu.nro','game.xci_config'):
            (self.mount/'Switch/ROMs'/name).write_bytes(b'archive')
        self.source = self.mount/'SNES/rom/Race Night (USA).zip'
        self.source.write_bytes(b'local test image')
        for name in ('app.exe','other.sh','!files.zip','empty.sfc'):
            (self.mount/'SNES/rom'/name).write_bytes(b'' if name.startswith('empty') else b'not a game')
        self.native = root/'snes/Original.sfc'
        self.native.write_bytes(b'already installed')
        self.gid = game_id('snes',self.native.name)
        self.original_games = {self.gid:dict(id=self.gid,name='Original',path=str(self.native),system='snes',
                                               relative=self.native.name,system_name='Super Nintendo',metadata='')}
        self.reload()
        self.api=lib.GameLibrary(SimpleNamespace(views=self), lambda _:self.mount)
        self.api.perform(None)

    def reload(self):
        self.games, self.library_revision = lib.library_catalog(self.root,self.systems,self.original_games)

    def browse(self, **kw):
        return self.api.handle(dict(action='browse',**kw))

    def change(self,changes):
        self.api.handle(dict(action='apply',version=self.api.version(),changes=changes))
        for _ in range(200):
            if not self.api.job.get('running'):
                break
            time.sleep(.01)
        assert not self.api.job.get('running')
        self.reload()
        return self.api.job


class LibraryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.f = Fixture(Path(temp.name).resolve())
        self.row = self.f.browse(query='race night')['games'][0]

    def test_scan_only_lists_supported_base_games_without_publishing(self):
        self.assertEqual(self.f.browse()['counts'],dict(all=4,visible=1,hidden=3,nas=3,local=1))
        self.assertEqual(self.f.browse(system='switch')['total'],1)
        self.assertEqual(self.row['recommended'],'nas')
        self.assertEqual(self.f.browse(system='ps2')['games'][0]['recommended'],'local')
        self.assertEqual(lib.recommend(dict(source='large',size=10**11,system='ps2'),10**9)[0],'nas')
        self.assertEqual(list(self.f.games),[self.f.gid])

    def test_nas_local_hide_and_show_keep_identity_and_copies(self):
        f=self.f
        key, gid = self.row['key'], self.row['id']
        with patch.object(lib,'MOUNT',f.mount):
            self.assertNotIn('error', f.change({key:'nas'}))
            self.assertEqual(Path(f.games[gid]['path']),f.source)
            self.assertNotIn('error', f.change({key:'local'}))
            target = Path(f.games[gid]['path'])
            self.assertEqual(target.read_bytes(), f.source.read_bytes())
            self.assertNotEqual(target,f.source)
            self.assertNotIn('error', f.change({key:'hide',f.gid:'hide'}))
            self.assertFalse(f.games)
            self.assertTrue(target.is_file() and f.native.is_file())
            self.assertNotIn('error', f.change({key:'nas',f.gid:'local'}))
            self.assertEqual(f.games[gid]['storage'],'nas')
            self.assertTrue(target.is_file())
            f.api.connector = lambda _: (_ for _ in ()).throw(OSError('offline'))
            self.assertNotIn('error', f.change({key:'local'}))
            self.assertEqual(Path(f.games[gid]['path']),target)
            self.assertEqual(f.source.read_bytes(),b'local test image')
            f.reload()
            self.assertEqual(set(f.games),{gid,f.gid})

    def test_local_filter_includes_retained_copies_and_missing_copies_can_be_reinstalled(self):
        f = self.f
        key, gid = self.row['key'], self.row['id']
        self.assertNotIn('error', f.change({key:'local'}))
        copy = Path(f.games[gid]['path'])
        self.assertNotIn('error', f.change({key:'nas'}))
        self.assertEqual(f.browse(filter='local')['total'], 2)
        copy.unlink()
        self.assertIn('error', f.change({key:'local'}))
        self.assertNotIn('error', f.change({key:'local'}))
        copy.unlink()
        f.reload()
        self.assertNotIn(gid, f.games)
        self.assertFalse(f.browse(query='race night')['games'][0]['visible'])
        self.assertNotIn('error', f.change({key:'local'}))
        self.assertEqual(copy.read_bytes(), f.source.read_bytes())

    def test_existing_matching_file_never_replaced(self):
        f=self.f
        replica=f.mount/'SNES/rom'/f.native.name
        replica.write_bytes(f.native.read_bytes())
        f.api.perform(None)
        found=f.browse(query='Original')
        self.assertEqual(found['total'],1)
        row=found['games'][0]
        self.assertTrue(row['native'])
        with patch.object(lib,'MOUNT',f.mount):
            self.assertNotIn('error', f.change({row['key']:'nas'}))
            self.assertEqual(Path(f.games[f.gid]['path']),replica)
            self.assertNotIn('error',f.change({row['key']:'local'}))
            self.assertEqual(Path(f.games[f.gid]['path']),f.native)
            self.assertEqual(f.native.read_bytes(),b'already installed')

    def test_rejects_stale_and_arbitrary_paths_and_unsupported_modes(self):
        f=self.f
        for key,mode,version in [('../bad','local',f.api.version()),(self.row['key'],'delete',f.api.version()),
                                 (self.row['key'],'nas','expired'),(f.gid,'nas',f.api.version())]:
            with self.assertRaises(ValueError):
                f.api.handle(dict(action='apply',version=version,changes={key:mode}))
        for source in ['../file','/userdata/file','SNES/../keys','SNES/rom/.hidden','SNES\\rom\\file']:
            self.assertFalse(lib.valid_source(source))

    def test_lost_share_or_changed_file_leaves_manifest_intact(self):
        f=self.f
        f.source.write_bytes(b'changed')
        self.assertIn('error',f.change({f.gid:'hide',self.row['key']:'local'}))
        self.assertIn(f.gid,f.games)
        f.api.connector=lambda _: (_ for _ in ()).throw(OSError('offline'))
        f.api.perform(None)
        self.assertFalse(f.api.online)
        self.assertEqual(f.browse()['total'],4)
        self.assertIn('error',f.change({self.row['key']:'nas'}))
        self.assertEqual(list(f.games),[f.gid])

    def test_incomplete_or_low_space_copy_is_not_published(self):
        f=self.f
        dst=f.root/'cache/game.zip'
        def stop(count):
            raise InterruptedError()
        with self.assertRaises(InterruptedError):
            lib.install(f.source,dst,f.source.stat().st_size,stop)
        self.assertEqual(list(dst.parent.iterdir()),[])
        with patch.object(lib.shutil,'disk_usage',return_value=SimpleNamespace(free=10)):
            self.assertIn('error',f.change({self.row['key']:'local'}))
        self.assertEqual(list(f.games),[f.gid])

    def test_symlink_escape_not_scanned(self):
        candidate=self.f.mount/'SNES/rom/escape.zip'
        try:
            candidate.symlink_to(self.f.native)
        except OSError:
            self.skipTest('No local symlink support')
        self.f.api.perform(None)
        self.assertEqual(self.f.browse(query='escape')['total'],0)


def preview():
    from test_steam_library import sample_steam
    from http.server import ThreadingHTTPServer
    from arcaccess.server import App,handler_for
    from arcaccess.common import hash_secret
    with tempfile.TemporaryDirectory() as directory:
        f=Fixture(Path(directory).resolve())
        sample_steam(f)
        for index in range(54):
            (f.mount/f'SNES/rom/Sample {index+1:02}.sfc').write_bytes(b'sample')
        f.api.perform(None)
        class RPC:
            def call(self,path,data=None,**kwargs):
                if path == '/game-library/cover':
                    return f.api.preview(data['key'])
                if path!='/game-library':
                    raise ValueError('Only the library is running.')
                if f.api.pending:
                    f.reload()
                if data['action'] == 'find-media':
                    with patch('arcaccess.media_sources.Sources.find', return_value=()):
                        f.api.media.run(force=True)
                    return f.api.handle({'action':'status'})
                return f.api.handle(data)
        app=App(directory,{'admin_password_required':False},rpc=RPC())
        app.store.set('admin_password',hash_secret('test-fixture'))
        app.store.update_catalog(list(f.games.values()))
        app.policy.report({'playing':None,'input_idle':0,'preflight':{'ready':True,'errors':[]}})
        server=ThreadingHTTPServer(('127.0.0.1',0),handler_for(app))
        print('http://127.0.0.1:'+str(server.server_port),flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
            app.store.db.close()


if __name__=='__main__':
    if '--preview' in sys.argv:
        preview()
    else:
        unittest.main()

