"""The same staged transfer, XML and authenticated Pi routes used by the editor."""
import base64
import http.client
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
import xml.etree.ElementTree as ET

from test_nas_library import Fixture
from arcaccess import library_media as media
from arcaccess.server import App, handler_for, panel_media, byte_range


class LibraryMediaTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.f = Fixture(Path(tmp.name).resolve())
        self.api, self.gid = self.f.api, self.f.gid
        self.pdf = b'%PDF-1.4\n' + b' ' * (media.CHUNK + 16) + b'\n%%EOF\n'
        self.f.original_games[self.gid]['metadata'] = '<game><video>./videos/old.mp4</video></game>'

    def call(self, action, **kw):
        return self.api.handle(dict(action=action, key=self.gid, version=self.api.version(), **kw))

    def start(self, kind, raw):
        token = None
        for i in range(0, len(raw), media.CHUNK):
            result = self.call('upload-media', kind=kind, total=len(raw), offset=i, token=token,
                               chunk=base64.b64encode(raw[i:i+media.CHUNK]).decode())
            token = result['token']
        return token

    def wait(self, kind, token):
        for _ in range(500):
            result = self.call('media-status', kind=kind, token=token)
            if result['status'] == 'ready':
                return
            time.sleep(.02)
        self.fail('Conversion timed out')

    def publish(self, kind, raw):
        token = self.start(kind, raw)
        self.wait(kind, token)
        self.assertFalse((self.f.root/'game-library.json').exists())
        self.call('save-metadata', files={kind:token}, fields=dict(desc='My notes'))
        self.f.reload()
        return ET.fromstring(self.f.games[self.gid]['metadata'])

    def test_staging_commit_restoration_and_bounds(self):
        token = self.start('manual', self.pdf)
        self.wait('manual', token)
        self.assertNotIn('manual', self.call('metadata')['files'])
        with self.assertRaises(ValueError):
            self.call('save-metadata', files={'video':token})
        other = self.f.browse(query='Race Night')['games'][0]['key']
        with self.assertRaises(ValueError):
            self.api.handle(dict(action='save-metadata', key=other, version=self.api.version(), files={'manual':token}))
        self.call('cancel-media', kind='manual', token=token)
        self.assertFalse(self.api.uploads.items)
        with self.assertRaises(ValueError):
            self.call('save-metadata', files={'manual':token})
        entry = self.publish('manual', self.pdf)
        self.assertIn('./.arcade-library/custom/'+self.gid+'/', entry.findtext('manual'))
        self.assertEqual((self.f.root/'snes'/entry.findtext('manual')).read_bytes(),self.pdf)
        self.assertEqual(entry.findtext('video'),'./videos/old.mp4')
        self.assertIn('manual',self.call('metadata')['files'])
        self.assertEqual(self.f.games[self.gid]['scraped']['desc'],'My notes')
        self.assertFalse(self.api.uploads.items)
        self.call('save-metadata',files={'manual':None, 'video':''})
        self.f.reload()
        self.assertEqual(self.call('metadata')['files'],{})
        self.call('save-metadata',files={'video':None})
        self.f.reload()
        self.assertEqual(self.call('metadata')['files'],dict(video='old.mp4'))

    def test_invalid_media_never_publishes_or_reads_arbitrary_paths(self):
        for kind, payload in [('manual',b'%PDF-1.3 incomplete'), ('manual',b'wrong'), ('video',b'%PDF-1.5\n%%EOF')]:
            token = self.start(kind,payload)
            with self.assertRaises(ValueError):
                self.wait(kind,token)
            self.call('cancel-media',kind=kind,token=token)
        with self.assertRaises(ValueError):
            self.call('upload-media',kind='video',offset=0,total=999999999,chunk='AA==')
        with self.assertRaises(ValueError):
            self.call('upload-media',kind='video',offset=1,total=2,chunk='AA==')
        for files in [{'path':'secret'}, {'video':'../old.mp4'}, {'manual':'file:///secret'}, {'manual':True}]:
            with self.assertRaises(ValueError):
                self.call('save-metadata',files=files)
        (self.f.root/'outside.pdf').write_bytes(self.pdf)
        self.f.original_games[self.gid]['metadata'] = '<game><manual>../outside.pdf</manual></game>'
        self.assertEqual(self.call('media-read',kind='manual')['size'],0)
        self.assertFalse((self.f.root/'game-library.json').exists())

    def server(self):
        class RPC:
            def call(_, route, data, **kwargs):
                self.assertEqual(route,'/game-library')
                return self.api.handle(data)
        app = App(self.f.root, {}, rpc=RPC())
        self.addCleanup(app.store.db.close)
        app.store.update_catalog(list(self.f.games.values()))
        app.game_info = panel_media(self.f.games.values())
        app.store.set('enforcement',True)
        app.policy.report({'playing':None,'input_idle':0})
        self.app = app
        self.http = ThreadingHTTPServer(('127.0.0.1',0), handler_for(app))
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.addCleanup(self.http.server_close)
        self.addCleanup(self.http.shutdown)

    def profile(self, pid):
        p = self.app.policy
        p.request(dict(kind='profile', target=pid, name=pid))
        p.report({'playing':None,'input_idle':0,'applied':[p.epoch,p.revision]})

    def get(self, path, headers=None):
        conn = http.client.HTTPConnection('127.0.0.1', self.http.server_port,timeout=8)
        try:
            conn.request('GET',path,headers=headers or {})
            reply = conn.getresponse()
            return reply.status, dict(reply.getheaders()), reply.read()
        finally:
            conn.close()

    def test_admin_pdf_download_and_http_ranges(self):
        self.publish('manual', self.pdf)
        self.server()
        path = '/api/admin/game-library/file/'+self.gid+'/manual'
        self.assertEqual(self.get(path)[0],401)
        cookie = {'Cookie':'arcade_admin='+self.app.login()[0]}
        code, headers, data = self.get(path,cookie)
        self.assertEqual((code, data),(200,self.pdf))
        self.assertIn('attachment', headers['Content-Disposition'])
        self.assertEqual(headers['Content-Type'],'application/pdf')
        for header, length in [('bytes=0-1',2), ('bytes=-9',9), ('bytes=1048576-',len(data)-1048576)]:
            code, headers, part = self.get(path,{**cookie,'Range':header})
            self.assertEqual((code,len(part)),(206,length))
            self.assertTrue(headers['Content-Range'].endswith('/'+str(len(self.pdf))))
        for value in ('bytes=-0', 'bytes=4-2', 'bytes=0-5,9-11', 'bytes=999999999-', 'bad'):
            self.assertIsNone(byte_range(value,len(self.pdf)))
            self.assertEqual(self.get(path,{**cookie,'Range':value})[0],416)

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'Requires FFmpeg')
    def test_transcoded_clip_permissions_and_seeking(self):
        sample = self.f.root/'test.mp4'
        subprocess.run(['ffmpeg','-nostdin','-v','error','-f','lavfi','-i','testsrc2=size=320x240:rate=30',
                        '-t','1','-c:v','libx264',str(sample)],check=True)
        entry = self.publish('video',sample.read_bytes())
        video = (self.f.root/'snes'/entry.findtext('video')).read_bytes()
        self.assertLess(video.find(b'moov'), video.find(b'mdat'))
        self.server()
        path = '/media/video/snes/Original.sfc'
        self.assertEqual(self.get(path)[0],403)
        self.profile('kid')
        self.assertEqual(self.get(path)[0],403)
        self.assertFalse(self.app.policy.library()['games'][0]['previewVideo'])
        self.profile('admin')
        self.assertTrue(self.app.policy.library()['games'][0]['previewVideo'])
        code, headers, buf = self.get(path, {'Range':'bytes=100-900'})
        self.assertEqual((code,buf),(206,video[100:901]))
        self.assertEqual(headers['Content-Type'],'video/mp4')
        self.assertTrue(json.loads(self.get('/meta/snes/Original.sfc')[2])['media']['video'])
        self.app.policy.agent_reported_at -= 10
        self.assertEqual(self.get(path)[0],403)
        self.profile('kid')
        self.assertEqual(self.get(path)[0],403)


if __name__ == '__main__':
    unittest.main()
