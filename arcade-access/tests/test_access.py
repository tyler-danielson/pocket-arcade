import copy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
import urllib.request
import urllib.error
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from arcaccess.common import Signer, check_secret, game_id, hash_secret
from arcaccess.store import Store
from arcaccess.policy import Policy
from arcaccess.reader import Debounce
from arcaccess.agent import Agent
from input_guard_fixture import ReadyInputGuard
from arcaccess.server import App, handler_for
from arcaccess.views import definitions, Views
from gate import rewrite_args
from companion_guard import canonical_event


class Clock:
    def __init__(self): self.now=1000
    def __call__(self): return self.now
    def advance(self,seconds): self.now+=seconds


class AccessCase(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.store=Store(Path(self.temp.name)/'test.sqlite3');self.addCleanup(self.store.db.close)
        self.clock=Clock();self.policy=Policy(self.store,self.clock)
        self.games=[{'id':game_id('steam','King Boo.steam'),'system':'steam','name':'King Boo','relative':'King Boo.steam','path':'/userdata/roms/steam/King Boo.steam'},
                    {'id':game_id('megadrive','NHL 98.zip'),'system':'megadrive','name':'NHL 98','relative':'NHL 98.zip','path':'/userdata/roms/megadrive/NHL 98.zip'}]
        self.store.update_catalog(self.games)
        self.store.save_profile({'id':'admin','name':'Admin','pin':'123456','all_games':True})
        self.store.save_profile({'id':'kid','name':'Kid','pin':'654321','games':[self.games[0]['id']]})
        self.store.set('enforcement',True)
        self.policy.report({'playing':None,'input_idle':0})

    def card(self,kind='profile',target='kid',uid='01020304'):
        return self.store.save_card({'label':'Test card','kind':kind,'target':target},uid)

    def playing(self,session='a'):
        return {'playing':{'session':session,'game':self.games[0]['id'],'name':'King Boo'},'input_idle':0}

    def test_pin_unlock_is_scoped(self):
        self.policy.unlock_pin('kid','654321');self.assertEqual(self.policy.allowed(),[self.games[0]['id']])

    def test_wrong_pin_does_not_unlock(self):
        with self.assertRaises(ValueError):self.policy.unlock_pin('admin','654321')
        self.assertIsNone(self.policy.context)

    def test_pin_rate_limit_global_across_profiles(self):
        for _ in range(5):
            with self.assertRaises(ValueError):self.policy.unlock_pin('kid','000000')
        with self.assertRaisesRegex(ValueError,'Too many'):self.policy.unlock_pin('admin','123456')
        self.clock.advance(61);self.policy.unlock_pin('admin','123456')

    def test_hashes_have_salt_and_verify(self):
        a,b=hash_secret('012345'),hash_secret('012345');self.assertNotEqual(a,b);self.assertTrue(check_secret('012345',a));self.assertFalse(check_secret('12345',a))

    def test_admin_sees_new_games_kid_does_not(self):
        self.policy.unlock_pin('admin','123456');self.assertEqual(len(self.policy.allowed()),2)
        self.policy.unlock_pin('kid','654321');self.assertEqual(len(self.policy.allowed()),1)

    def test_game_card_independently_grants_excluded_game(self):
        self.policy.unlock_pin('kid','654321');self.card('game',self.games[1]['id']);self.policy.scan('01020304')
        self.assertEqual(self.policy.allowed(),[self.games[1]['id']]);self.assertEqual(self.policy.context['kind'],'game')

    def test_game_exit_locks_game_card(self):
        self.card('game',self.games[0]['id']);self.policy.scan('01020304');self.policy.report(self.playing());self.policy.report({'playing':None,'input_idle':0});self.assertIsNone(self.policy.context)

    def test_profile_persists_after_game(self):
        self.policy.unlock_pin('kid','654321');self.policy.report(self.playing());self.policy.report({'playing':None,'input_idle':0});self.assertEqual(self.policy.context['target'],'kid')

    def test_switch_requires_confirmation_and_cancel_keeps_session(self):
        self.policy.unlock_pin('kid','654321');self.policy.report(self.playing());self.card('profile','admin');self.policy.scan('01020304')
        self.assertEqual(self.policy.context['target'],'kid');token=self.policy.pending['token'];self.policy.confirmation(token,cancel=True);self.assertEqual(self.policy.context['target'],'kid')

    def test_confirm_waits_for_actual_exit(self):
        self.policy.unlock_pin('kid','654321');self.policy.report(self.playing());self.policy.request(None)
        self.assertEqual(self.policy.confirmation(self.policy.pending['token']),'a');self.assertIsNotNone(self.policy.context)
        self.policy.report({'playing':None,'input_idle':0});self.assertIsNone(self.policy.context)

    def test_stale_game_confirmation_rejected(self):
        self.policy.unlock_pin('kid','654321');self.policy.report(self.playing());self.policy.request(None);token=self.policy.pending['token'];self.policy.report(self.playing('b'))
        with self.assertRaises(ValueError):self.policy.confirmation(token)

    def test_confirmation_expires(self):
        self.policy.report(self.playing());self.policy.request(None);token=self.policy.pending['token'];self.clock.advance(61)
        with self.assertRaises(ValueError):self.policy.confirmation(token)

    def test_same_card_is_not_relaunched(self):
        self.card('game',self.games[0]['id']);self.policy.scan('01020304');version=self.policy.revision;self.policy.report(self.playing());self.policy.scan('01020304');self.assertEqual(version,self.policy.revision);self.assertIsNone(self.policy.pending)

    def test_game_launch_is_single_shot_after_view_ack(self):
        self.card('game',self.games[0]['id']);self.policy.scan('01020304');self.assertIsNone(self.policy.next_launch());self.policy.agent['applied']=[self.policy.epoch,self.policy.revision]
        self.assertEqual(self.policy.next_launch(),self.games[0]['id']);self.assertIsNone(self.policy.next_launch())

    def test_download_does_not_time_out_or_repeat_a_single_game_grant(self):
        p = self.policy
        gid = self.games[0]['id']
        self.card('game',gid)
        p.scan('01020304')
        policy = [p.epoch,p.revision]
        p.agent['applied'] = policy
        self.assertEqual(p.next_launch(),gid)
        transfer = {'game':gid,'policy':policy,'message':'Downloading · 42%'}
        for _ in range(3):
            self.clock.advance(60)
            p.report({'applied':policy,'input_idle':300,'download':transfer})
            self.assertIsNone(p.next_launch())
            self.assertEqual(p.library_access()['status'],'starting')
            self.assertIn('42%',p.state()['download']['message'])
        p.report({'applied':policy,'download':{**transfer,'error':'NAS offline'}})
        self.assertIsNone(p.context)
        self.assertEqual(p.library_access()['status'],'locked')
        self.assertEqual(p.state()['download']['error'],'NAS offline')

    def test_profile_download_prevents_idle_lock_only_for_the_original_player(self):
        p=self.policy
        p.unlock_pin('kid','654321')
        policy=[p.epoch,p.revision]
        transfer={'game':self.games[0]['id'],'policy':policy,'message':'Verifying game'}
        self.clock.advance(7300)
        p.report({'applied':policy,'input_idle':7300,'download':transfer})
        self.assertEqual(p.context['target'],'kid')
        self.assertEqual(p.library_access()['status'],'starting')
        p.unlock_pin('admin','123456')
        p.report({'applied':[p.epoch,p.revision],'download':transfer})
        self.assertIsNone(p.state()['download'])
        self.assertEqual(p.library_access()['status'],'ready')

    def test_idle_controller_or_touch_activity_prevents_lock(self):
        self.policy.unlock_pin('kid','654321');self.clock.advance(301);self.policy.report({'playing':None,'input_idle':1});self.assertIsNotNone(self.policy.context)
        self.policy.activity();self.policy.report({'playing':None,'input_idle':500});self.assertIsNotNone(self.policy.context)
        self.clock.advance(301);self.policy.report({'playing':None,'input_idle':500});self.assertIsNone(self.policy.context)

    def test_idle_never_interrupts_game(self):
        self.policy.unlock_pin('kid','654321');self.policy.report(self.playing());self.clock.advance(9999);self.policy.report({**self.playing(),'input_idle':9999});self.assertIsNotNone(self.policy.context)

    def test_disconnect_denies_new_but_keeps_running_game(self):
        self.policy.unlock_pin('kid','654321');self.policy.report(self.playing());self.policy.report(None);self.assertIsNone(self.policy.context);self.assertIsNotNone(self.policy.playing)
        with self.assertRaises(ValueError):self.policy.unlock_pin('admin','123456')

    def test_restart_locks(self):
        self.policy.unlock_pin('admin','123456');fresh=Policy(self.store);self.assertIsNone(fresh.context);self.assertNotEqual(fresh.epoch,self.policy.epoch)

    def test_enrollment_consumes_scan_without_unlock(self):
        self.card();e=self.policy.begin_enrollment();self.policy.scan('01020304');self.assertIsNone(self.policy.context);self.assertEqual(self.policy.enrolled_uid(e['token']),'01020304')

    def test_enrollment_expires(self):
        e=self.policy.begin_enrollment();self.policy.scan('01020304');self.clock.advance(61)
        with self.assertRaises(ValueError):self.policy.enrolled_uid(e['token'])

    def test_disabled_and_unknown_cards_do_not_interrupt(self):
        identity=self.card();self.store.save_card({'id':identity,'label':'Disabled','kind':'profile','target':'kid','enabled':False});self.policy.scan('01020304');self.assertIsNone(self.policy.context);self.policy.scan('99887766');self.assertIsNone(self.policy.context)

    def test_duplicate_card_requires_explicit_edit(self):
        self.card()
        with self.assertRaisesRegex(ValueError,'already enrolled'):self.card()

    def test_revoking_active_card_removes_access(self):
        identity=self.card();self.policy.scan('01020304');self.store.save_card({'id':identity,'label':'Removed','kind':'profile','target':'kid','enabled':False});self.policy.refresh_policy();self.assertIsNone(self.policy.context)

    def test_deleted_game_stays_missing_not_reassigned_by_title(self):
        self.card('game',self.games[0]['id']);self.store.update_catalog(self.games[1:]);self.policy.scan('01020304');self.assertIsNone(self.policy.context);self.assertFalse(self.store.catalog(True)[self.games[0]['id']]['present'])

    def test_backup_roundtrip_keeps_ids_and_secret_hashes(self):
        self.card();backup=self.store.backup();self.store.restore(backup);self.assertTrue(check_secret('654321',self.store.profile('kid')['pin']));self.assertEqual(self.store.cards()[0]['uid'],'01020304');self.assertTrue(self.store.get('enforcement'));self.assertFalse(self.store.get('recovery_verified'))

    def test_malformed_restore_changes_nothing(self):
        before=self.store.backup();bad=copy.deepcopy(before);bad['profiles'][0]['pin']='plain secret'
        with self.assertRaises(ValueError):self.store.restore(bad)
        self.assertEqual(self.store.profiles(True),before['profiles'])

    def test_restore_rejects_string_boolean_that_would_grant_all_games(self):
        bad=self.store.backup();bad['profiles'][1]['all_games']='false'
        with self.assertRaises(ValueError):self.store.restore(bad)

    def test_recovery_profile_cannot_be_disabled(self):
        with self.assertRaises(ValueError):self.store.save_profile({'id':'admin','name':'Admin','all_games':False})

    def test_usage_recorded_with_duration(self):
        self.policy.unlock_pin('kid','654321');self.policy.report(self.playing());self.clock.advance(92);self.policy.report({'playing':None,'input_idle':0})
        entry=next(h for h in self.store.history() if h['event']=='game_ended');self.assertEqual(entry['data']['seconds'],92);self.assertEqual(entry['data']['profile'],'kid')

    def test_controls_becoming_ready_does_not_split_usage(self):
        first=self.playing('starting');first['playing']['identity']='launch1';self.policy.report(first)
        second=self.playing('controls-ready');second['playing']['identity']='launch1';self.policy.report(second)
        self.assertEqual(sum(h['event']=='game_started' for h in self.store.history()),1)


class MechanismTests(unittest.TestCase):
    def test_signed_rpc_replay_and_tampering_rejected(self):
        clock=Clock();s=Signer('a1'*32,clock);headers=s.headers('POST','/sync',b'{}');self.assertFalse(s.verify('POST','/launch',b'{}',headers));self.assertTrue(s.verify('POST','/sync',b'{}',headers));self.assertFalse(s.verify('POST','/sync',b'{}',headers))
        headers=s.headers('POST','/sync',b'{}');clock.advance(31);self.assertFalse(s.verify('POST','/sync',b'{}',headers))

    def test_reader_requires_removal_before_repeat(self):
        clock=Clock();seen=[];d=Debounce(seen.append,clock);d.feed('aa');d.feed('aa');d.feed(None);clock.advance(.5);d.feed(None);d.feed('aa');self.assertEqual(seen,['aa']);clock.advance(.8);d.feed(None);d.feed('aa');self.assertEqual(seen,['aa','aa'])

    def test_original_rom_replaces_only_rom_arg(self):
        args=['-system','steam','-rom','/view/test.steam','-gameinfoxml','/tmp/info.xml'];self.assertEqual(rewrite_args(args,'/rom/King Boo.steam'),['-system','steam','-rom','/rom/King Boo.steam','-gameinfoxml','/tmp/info.xml']);self.assertEqual(args[3],'/view/test.steam')

    def test_invalid_rom_arg_rejected(self):
        for args in [[],['-rom'],['-rom','a','-rom','b']]:
            with self.assertRaises(ValueError):rewrite_args(args,'x')

    def test_projection_only_contains_selected_symlink_and_keeps_metadata(self):
        if sys.platform=='win32': self.skipTest('Symlink projection is verified on Linux hosts')
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);v=object.__new__(Views);v.root=root/'access';roms=root/'roms';roms.mkdir();(roms/'a.zip').write_bytes(b'original');(roms/'b.zip').write_bytes(b'other');
            import xml.etree.ElementTree as E
            v.systems={'s':E.fromstring(f'<system><path>{roms}</path></system>')};v.games={'a':{'id':'a','system':'s','name':'A','path':str(roms/'a.zip'),'metadata':'<game><path>./a.zip</path><image>./images/a.png</image></game>'},'b':{'id':'b','system':'s','name':'B','path':str(roms/'b.zip'),'metadata':''}}
            folder=v.prepare(['a'],'Test');self.assertTrue((folder/'s/a.zip').is_symlink());self.assertFalse((folder/'s/b.zip').exists());self.assertEqual((roms/'a.zip').read_bytes(),b'original');tree=E.parse(folder/'s/gamelist.xml');self.assertEqual(tree.findtext('game/image'),str(roms/'./images/a.png'))
            self.assertEqual(canonical_event({'system':['s'],'rom':['a.zip']},folder)['rom'],['a.zip'])

    def test_invalid_event_paths_are_not_resolved(self):
        query={'system':['../../etc'],'rom':['passwd']};self.assertIs(canonical_event(query),query)

    def test_boot_replaces_admin_view_with_locked_view_and_restore_recovers_custom_launcher(self):
        if sys.platform=='win32':self.skipTest('Linux symlink and boot-layout test')
        import xml.etree.ElementTree as E
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);es=root/'es';es.mkdir();base=root/'base.xml'
            base.write_text('<systemList><system><name>steam</name><path>/missing/roms/steam</path><command>emulatorlauncher %CONTROLLERSCONFIG% -system %SYSTEM% -rom %ROM%</command></system><system><name>imageviewer</name><path>/userdata/screenshots</path><command>emulatorlauncher -system imageviewer -rom %ROM%</command></system></systemList>')
            custom=es/'es_systems_steam.cfg';source='<systemList><system><name>steam</name><command>python /custom/launcher.py -system %SYSTEM% -rom %ROM%</command></system></systemList>';custom.write_text(source)
            (es/'es_settings.cfg').write_text('<config/>')
            v=Views(root/'access',es,base);v.manifest={'configs':{str(custom):source},'settings':'<config/>','batocera':''}
            (v.root/'config.json').write_text('{"enabled":true}')
            old=v.root/'views'/'old-admin';old.mkdir(parents=True);(old/'steam').mkdir();(v.root/'active').symlink_to(old,target_is_directory=True)
            with patch.object(v,'backup'),patch.object(v,'settings'),patch.object(v,'retroarch_restrictions'):
                v.boot_locked()
                self.assertFalse((v.root/'active/steam').exists());self.assertTrue((v.root/'active/arcade_access/status.access').exists())
                overlay=E.parse(es/'es_systems_arcade_access.cfg');image=next(s for s in overlay.getroot() if s.findtext('name')=='imageviewer');self.assertEqual(image.findtext('path'),str(v.root/'active/imageviewer'))
                self.assertIn('gate.py',custom.read_text());v.restore();self.assertEqual(custom.read_text(),source)

    def test_agent_lease_and_revision_fail_closed(self):
        clock=Clock();views=type('V',(),{'games':{}})();agent=Agent({'enabled':True},views,clock,input_guard=ReadyInputGuard());agent.desired={'epoch':'a','revision':1,'allowed':['g']};agent.applied=['a',1];agent.lease=clock()+9;self.assertTrue(agent.permission('g'));self.assertFalse(agent.permission('other'));clock.advance(10);self.assertFalse(agent.permission('g'));agent.lease=clock()+9;agent.applied=['a',0];self.assertFalse(agent.permission('g'))

    def test_game_grant_cannot_launch_twice_even_after_permission_edit(self):
        clock=Clock();agent=Agent({'enabled':True},type('V',(),{'games':{}})(),clock,input_guard=ReadyInputGuard())
        agent.desired={'epoch':'a','revision':2,'allowed':['g'],'context':{'kind':'game'},'grant':'one'};agent.applied=['a',2];agent.lease=clock()+9;agent.consumed_grant='one'
        self.assertFalse(agent.permission('g'));agent.desired['grant']='two';self.assertTrue(agent.permission('g'))

    def test_closing_barrier_blocks_old_context_until_next_revision(self):
        clock=Clock();agent=Agent({'enabled':True},type('V',(),{'games':{}})(),clock,input_guard=ReadyInputGuard())
        agent.desired={'epoch':'a','revision':1,'allowed':['g'],'context':None};agent.applied=['a',1];agent.lease=clock()+9;agent.exit_barrier=['a',1]
        self.assertFalse(agent.permission('g'));agent.desired['revision']=2;agent.applied=['a',2];self.assertTrue(agent.permission('g'))


class WebTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.app=App(self.temp.name,{'agent':'http://127.0.0.1:1','key':'aa'*32,'companion':'http://127.0.0.1:1'});self.addCleanup(self.app.store.db.close)
        self.server=ThreadingHTTPServer(('127.0.0.1',0),handler_for(self.app));threading.Thread(target=self.server.serve_forever,daemon=True).start();self.addCleanup(self.server.server_close);self.addCleanup(self.server.shutdown)
        self.url=f'http://127.0.0.1:{self.server.server_port}';self.cookie='';self.csrf=''

    def request(self,path,data=None,headers=None):
        h={'Content-Type':'application/json','X-Arcade-Control':'1','Cookie':self.cookie,'X-CSRF-Token':self.csrf,**(headers or {})}
        req=urllib.request.Request(self.url+path,data=json.dumps(data).encode() if data is not None else None,headers=h)
        try:r=urllib.request.urlopen(req,timeout=5)
        except urllib.error.HTTPError as error:r=error
        body=r.read();return r.status,json.loads(body) if r.headers.get('Content-Type')=='application/json' else body,r.headers

    def setup_admin(self):
        code,data,headers=self.request('/api/setup',{'code':self.app.pair_code,'password':'test password 123','pin':'123456'});self.assertEqual(code,200);self.csrf=data['csrf'];self.cookie=headers['Set-Cookie'].split(';')[0]

    def test_no_admin_without_login(self):
        code,_,_=self.request('/api/admin');self.assertEqual(code,401)

    def test_unknown_host_cannot_read_local_setup_code(self):
        code,_,_=self.request('/api/panel',headers={'Host':'untrusted.example'});self.assertEqual(code,403)

    def test_bootstrap_code_not_on_public_route(self):
        code,data,_=self.request('/api/public');self.assertEqual(code,200);self.assertNotIn(self.app.pair_code,json.dumps(data))

    def test_setup_requires_physical_code(self):
        code,_,_=self.request('/api/setup',{'code':'wrong','password':'test password 123','pin':'123456'});self.assertEqual(code,400);self.assertFalse(self.app.store.get('admin_password'))

    def test_admin_cookie_and_csrf_required(self):
        self.setup_admin();self.assertEqual(self.request('/api/admin')[0],200);self.assertEqual(self.request('/api/admin/settings',{'idle_seconds':600},headers={'X-CSRF-Token':''})[0],403);self.assertEqual(self.request('/api/admin/settings',{'idle_seconds':600})[0],200)

    def test_cross_origin_mutation_denied(self):
        self.setup_admin();self.assertEqual(self.request('/api/admin/settings',{'idle_seconds':600},headers={'Origin':'http://untrusted.example'})[0],403)

    def test_enforcement_cannot_skip_agent_preflight(self):
        self.setup_admin();self.app.policy.connected=True;self.app.store.set('recovery_verified',True)
        code,data,_=self.request('/api/admin/enforcement',{'enabled':True});self.assertEqual(code,400);self.assertIn('arcade checks',data['message']);self.assertFalse(self.app.store.get('enforcement'))

    def test_no_remote_scan_injection_route(self):
        self.setup_admin();self.assertEqual(self.request('/api/admin/scan',{'uid':'12345678'})[0],400)

    def test_logout_revokes_session(self):
        self.setup_admin();self.assertEqual(self.request('/api/logout',{})[0],200);self.assertEqual(self.request('/api/admin')[0],401)

    def test_companion_json_proxy_preserves_raw_json(self):
        class Upstream(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_GET(self):
                body=b'{"ok":true,"mode":"browse"}'
                self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
        upstream=ThreadingHTTPServer(('127.0.0.1',0),Upstream)
        threading.Thread(target=upstream.serve_forever,daemon=True).start()
        self.addCleanup(upstream.server_close);self.addCleanup(upstream.shutdown)
        self.app.config['companion']=f'http://127.0.0.1:{upstream.server_port}'
        code,data,_=self.request('/health');self.assertEqual(code,200);self.assertEqual(data,{'ok':True,'mode':'browse'})


if __name__=='__main__':unittest.main()
