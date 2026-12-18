"""Disposable UI test server. Never contacts a cabinet or ships as a service."""
from pathlib import Path
import argparse
import json
import sys
import tempfile
import secrets
import threading
import time
from http.server import ThreadingHTTPServer
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from arcaccess.server import App,handler_for
from arcaccess.common import hash_secret,game_id
from arcaccess.arcade_view import CHOICES, clean_settings

class FakeRPC:
    def __init__(self):
        self.display = {k: options[0] for k, options in CHOICES.items()}

    def call(self,path,data=None,timeout=0):
        if path == '/arcade-display':
            if data:
                self.display.update(clean_settings(data['settings']))
            return {'ok': True, 'settings': self.display}
        if path=='/launch':
            game=next(game for game in games if game['id']==data['game'])
            app.policy.report({'playing':{'session':'preview-game','identity':'preview-process',
                                          'game':game['id'],'name':game['name']},'input_idle':0})
            return {'ok':True}
        if path=='/controls':
            if data and data.get('action')=='exit':
                app.policy.report({'playing':None,'input_idle':0,'preflight':{'ready':True,'errors':[]}})
                return {'ok':True}
            playing=app.policy.playing
            return {'ok':True,'available':bool(playing),'actions':['exit'] if playing else [],'session':playing['session'] if playing else None,'message':'Isolated UI preview'}
        if path=='/catalog':return {'ok':True,'games':games}
        if path=='/cover':return {'ok':True,'image':covers.get(data['game'])}
        return {'ok':True}

games=[{'id':game_id(s,p),'system':s,'system_name':system,'relative':p,'path':'/test/'+s+'/'+p,'name':name}
       for s,p,system,name in [('steam','King Boo.steam','Steam','King Boo'),('megadrive','NHL 98.zip','Sega Mega Drive','NHL 98'),('steam','Broforce.steam','Steam','Broforce')]]
parser = argparse.ArgumentParser()
parser.add_argument('--catalog', help='Optional local JSON with games and cover image data for an isolated preview')
parser.add_argument('--panel-state', choices=['disabled','menu','game','locked'], default='disabled')
parser.add_argument('--port', type=int, default=8877)
parser.add_argument('--reader', action='store_true', help='Simulate an optional NFC reader')
parser.add_argument('--test-cards', action='store_true', help='Accept test card taps on the fixture process stdin')
args = parser.parse_args()
covers = {}
if args.catalog:
    fixture = json.loads(Path(args.catalog).read_text(encoding='utf-8'))
    games, covers = fixture['games'], fixture.get('covers', {})
with tempfile.TemporaryDirectory() as directory:
    app=App(directory,{'agent':'http://127.0.0.1:1','key':secrets.token_hex(32),'companion':'http://127.0.0.1:1'},rpc=FakeRPC())
    app.store.set('admin_password',hash_secret(globals().get('demo_password','preview-password-only')))
    app.store.save_profile({'id':'admin','name':'Admin · test data','pin':'123456','all_games':True})
    app.store.save_profile({'id':'kid','name':'Kid · test data','pin':'654321','games':[games[0]['id'],games[1]['id']]})
    app.store.update_catalog(games)
    app.store.save_card({'label':'King Boo · test card','kind':'game','target':games[0]['id']},'01020304')
    if args.test_cards:
        app.store.save_card({'label':'Kid · test card','kind':'profile','target':'kid'},'05060708')
        def taps():
            for line in sys.stdin:
                if line.strip() == 'tap':
                    print('accepted' if app.policy.scan('05060708') else 'declined', flush=True)
        threading.Thread(target=taps,daemon=True).start()
    app.policy.report({'playing':None,'input_idle':0,'preflight':{'ready':True,'errors':[]}})
    app.policy.reader.update(ready=args.reader,sample_verified=args.reader,message='Simulated reader · isolated UI test' if args.reader else 'No reader · PIN-only preview')
    if args.panel_state!='disabled':
        app.store.set('enforcement',True)
        if args.panel_state!='locked':
            app.policy.unlock_pin('kid','654321')
        if args.panel_state=='game':
            app.policy.report({'playing':{'session':'preview-game','identity':'preview-process','game':games[0]['id'],'name':'King Boo'},'input_idle':0})
    class PreviewHandler(handler_for(app)):
        def do_GET(self):
            if 'demo_root' in globals() and self.path.startswith('/play/'):
                if not self.valid_host() or not self.local():
                    return self.reply(403, {'ok': False})
                name = self.path.split('?', 1)[0][6:] or 'Pocket-Arcade-Isometric-Prototype.html'
                path = (demo_root / name).resolve()
                kinds = {'.js': 'text/javascript', '.html': 'text/html; charset=utf-8',
                         '.css': 'text/css', '.png': 'image/png', '.webp': 'image/webp'}
                if (not path.is_relative_to(demo_root) or not path.is_file()
                        or path.suffix not in kinds or '.test.' in path.name):
                    return self.reply(404, {'ok': False})
                return self.reply(200, path.read_bytes(), kinds[path.suffix])
            # Fixed companion fixtures, never requests to a real arcade.
            if self.path=='/shared/marquee-data.js':
                return self.reply(200,b'export const SYSTEM_META = {};','text/javascript')
            if self.path=='/fonts/fonts.css':
                return self.reply(200,b'','text/css')
            if self.path=='/overrides':
                return self.reply(200,{})
            if self.path.startswith('/meta/'):
                return self.reply(200,{'ok':True,'players':'1–2','genre':'Arcade','desc':'Isolated preview game.'})
            if self.path=='/events':
                self.send_response(200)
                self.send_header('Content-Type','text/event-stream')
                self.send_header('Cache-Control','no-store')
                self.send_header('Connection','close')
                self.end_headers()
                self.close_connection=True
                try:
                    for _ in range(60):
                        playing=app.policy.playing
                        state={'mode':'game' if playing else 'browse','game':{'name':'King Boo','system':'steam'} if playing else None}
                        self.wfile.write(('event: state\ndata: '+json.dumps(state)+'\n\n').encode())
                        self.wfile.flush()
                        time.sleep(1)
                except OSError:
                    pass
                return
            super().do_GET()
    stopped = threading.Event()
    def scans():
        while not stopped.is_set():
            if args.reader and app.policy.enrollment and not app.policy.enrollment['uid']:
                time.sleep(2);app.policy.scan('AABBCCDD')
            app.policy.report({'playing':app.policy.playing,'input_idle':0,'applied':[app.policy.epoch,app.policy.revision],'preflight':{'ready':True,'errors':[]}})
            identity=app.policy.next_launch()
            if identity:
                game=next(game for game in games if game['id']==identity)
                app.policy.report({'playing':{'session':'preview-game','identity':'preview-process','game':identity,'name':game['name']},'input_idle':0})
            stopped.wait(.5)
    scanner = threading.Thread(target=scans, daemon=True)
    scanner.start()
    server = ThreadingHTTPServer(('127.0.0.1',args.port),PreviewHandler)
    if 'demo_root' in globals():
        print(f'\n  Pocket Arcade\n\n  Walk around   http://127.0.0.1:{server.server_port}/play/'
              f'\n  Companion     http://127.0.0.1:{server.server_port}/panel'
              f'\n  Admin         http://127.0.0.1:{server.server_port}/admin'
              f'\n  Temporary admin password   {demo_password}'
              '\n\n  The walkable demo is independent of the sample admin and companion.'
              '\n  Press Ctrl+C to stop. Changes are temporary.\n', flush=True)
    else:
        print(f'Isolated UI fixture at http://127.0.0.1:{server.server_port}/admin',flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stopped.set()
        server.server_close()
        scanner.join()
        app.store.db.close()
