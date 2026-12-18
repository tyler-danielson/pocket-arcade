"""Password-free local administration retains request guards and arcade PINs."""
import http.client
import hmac
import json
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock
from http.server import ThreadingHTTPServer

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arcaccess.common import check_secret, hash_secret
from arcaccess.server import App, handler_for, local_admin_peer


class LocalAdminTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.app = App(self.temp.name, {'agent':'http://127.0.0.1:1','key':'ab'*32,
            'companion':'http://127.0.0.1:1','admin_password_required':False})
        self.addCleanup(self.app.store.db.close)
        self.app.store.set('admin_password', hash_secret('test password only'))
        self.app.store.save_profile({'id':'admin','name':'Admin','all_games':True,'pin':'123456'})
        self.app.store.set('enforcement', True)
        self.peer = '10.1.2.3'
        owner = self
        class PeerHandler(handler_for(self.app)):
            def setup(self):
                super().setup()
                self.client_address = (owner.peer, self.client_address[1])
        self.server = ThreadingHTTPServer(('127.0.0.1',0), PeerHandler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.cookie = self.csrf = ''

    def request(self, path, data=None, **overrides):
        conn = http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=5)
        headers = {'Cookie':self.cookie,'Content-Type':'application/json','Connection':'close',
                   'X-Arcade-Control':'1','X-CSRF-Token':self.csrf,**overrides}
        conn.request('GET' if data is None else 'POST',path,
                     body=None if data is None else json.dumps(data),headers=headers)
        response = conn.getresponse()
        result = response.status, json.loads(response.read()), dict(response.getheaders())
        conn.close()
        return result

    def bootstrap(self):
        status, body, headers = self.request('/api/public')
        self.assertEqual(status,200)
        self.assertTrue(body['authenticated'])
        self.assertFalse(body['password_required'])
        self.cookie = headers['Set-Cookie'].split(';')[0]
        self.csrf = body['csrf']
        return headers

    def test_game_library_requires_admin_session_and_csrf(self):
        path = '/api/admin/game-library'
        rpc = self.app.rpc.call = Mock(return_value={'ok': True, 'games': []})
        request = {'action':'browse', 'system':'snes'}
        self.assertEqual(self.request(path, request)[0], 403)
        self.bootstrap()
        self.assertEqual(self.request(path, request, **{'X-CSRF-Token':'invalid'})[0], 403)
        rpc.assert_not_called()
        self.assertEqual(self.request(path, request)[0], 200)
        rpc.assert_called_once_with('/game-library', request, timeout=12)
        self.assertIsNone(self.app.policy.context)

    def test_previews_require_admin_and_accept_only_an_indexed_key(self):
        key = 'c'*32
        path = '/api/admin/game-library/cover/'
        rpc = self.app.rpc.call = Mock(return_value={'ok':True,'image':'/9j/YXJ0'})
        self.assertEqual(self.request(path+key)[0],401)
        self.bootstrap()
        self.assertEqual(self.request(path+'private.png')[0],404)
        rpc.assert_not_called()
        conn = http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=5)
        conn.request('GET',path+key,headers={'Cookie':self.cookie})
        reply = conn.getresponse()
        self.assertEqual(reply.status,200)
        self.assertEqual(reply.read(),bytes.fromhex('ffd8ff')+b'art')
        conn.close()
        rpc.assert_called_once_with('/game-library/cover',{'key':key},timeout=18)

    def test_imported_metadata_uses_the_selected_catalog_and_existing_panel_access(self):
        from arcaccess.server import panel_media
        gid = 'e'*32
        relative = '.arcade-library/record/Race Night.sfc'
        game = dict(id=gid, name='Race Night', relative=relative, system='snes', cover_url='cover',
                    scraped={'name':'Race Night','year':'1994','media':{'boxart':True}})
        rpc = self.app.rpc.call = Mock(return_value={'ok':True,'games':[game]})
        self.app.refresh_catalog()
        path = '/meta/snes/.arcade-library%2Frecord%2FRace%20Night.sfc'
        self.assertEqual(self.request(path)[0],403)
        self.bootstrap()
        for url in [path,'/meta/snes/Race%20Night.sfc',f'/meta/snes/{gid}.sfc']:
            code,data,_ = self.request(url)
            self.assertEqual(code,200)
            self.assertEqual(data['year'],'1994')
            self.assertEqual(data['art'],path.replace('/meta/', '/art/'))
        rpc.return_value = {'ok':True,'image':'/9j/YXJ0'}
        conn = http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=5)
        conn.request('GET',data['art'],headers={'Cookie':self.cookie})
        reply = conn.getresponse()
        self.assertEqual(reply.status,200)
        self.assertEqual(reply.read(),bytes.fromhex('ffd8ff')+b'art')
        conn.close()
        rpc.assert_called_with('/cover',{'game':gid,'full':True},timeout=10)
        self.assertNotIn(('snes','race night.sfc'),panel_media([game,{**game,'id':'f'*32,
            'relative':'another/Race Night.sfc'}]))
        rpc.return_value = {'ok':True,'games':[]}
        self.app.refresh_catalog()
        self.assertFalse(self.app.game_info)

    def test_panel_walk_only_accepts_a_current_panel_selection(self):
        path = '/api/panel/library/walk'
        policy = self.app.policy
        policy.report({'applied': [policy.epoch, policy.revision]})
        rpc = self.app.rpc.call = Mock(return_value={'ok': True})
        request = {'game': 'a'*32, 'version': policy.library_access()['version']}
        self.assertEqual(self.request(path, request)[0], 403)
        self.bootstrap()
        self.assertEqual(self.request(path, request, **{'X-CSRF-Token':'invalid'})[0], 403)
        self.assertEqual(self.request(path, {**request, 'version': 'old'})[0], 400)
        self.assertEqual(self.request(path, {**request, 'launch': True})[0], 400)
        rpc.assert_not_called()
        self.assertEqual(self.request(path, request)[0], 200)
        rpc.assert_called_once_with('/arcade-walk', {'game': request['game']}, timeout=2)
        for mode in ['walk', 'jump']:
            target = {'mode':mode, 'location':'home'}
            self.assertEqual(self.request(path, target)[0], 200)
            rpc.assert_called_with('/arcade-walk', target, timeout=2)
            self.assertEqual(self.request(path, {**target,'launch':True})[0], 400)
            self.assertEqual(self.request(path, {**target,'location':'not-a-place'})[0], 400)
            room = {'mode': mode, 'roomId': 'upper:study-0'}
            self.assertEqual(self.request(path, room)[0], 200)
            rpc.assert_called_with('/arcade-walk', room, timeout=2)
            for bad in [dict(x=0), dict(game='a'), dict(mode='launch'), dict(roomId='../bad')]:
                self.assertEqual(self.request(path, {**room, **bad})[0], 400)
        self.assertIsNone(policy.context)
        self.assertIsNone(policy.launch)

    def test_panel_library_browse_and_profile_launch(self):
        library = '/api/panel/library'
        launch = library + '/launch'
        one, two, removed = '1'*32, '2'*32, '3'*32
        games = [{'id': name, 'name': name, 'system': 'steam', 'system_name': 'Steam',
                  'path': '/private/' + name, 'relative': name + '.steam',
                  'cover_url': '/api/admin/cover/' + name} for name in [one, two, removed]]
        self.app.store.update_catalog(games)
        self.app.store.update_catalog(games[:2])
        self.app.store.save_profile({'id':'kid','name':'Kid','pin':'654321','games':[one]})
        policy = self.app.policy
        rpc = self.app.rpc.call = Mock(return_value={'ok': True})
        policy.report({'applied': [policy.epoch, policy.revision]})
        self.assertEqual(self.request(library)[0], 403)
        self.assertEqual(self.request(library + '/cover/' + one)[0], 403)
        self.bootstrap()
        status, data, _ = self.request(library)
        self.assertEqual(status, 200)
        self.assertEqual(data['access']['status'], 'locked')
        self.assertEqual({g['id'] for g in data['games']}, {one, two})
        self.assertTrue(all(g['cover'] and not g['allowed'] for g in data['games']))
        self.assertTrue(all('path' not in g and 'cover_url' not in g for g in data['games']))
        self.assertEqual(self.request('/api/panel/cover/' + one)[0], 403)
        old = {'game': one, 'version': data['access']['version']}
        self.assertEqual(self.request(launch, old)[0], 400)
        policy.unlock_pin('kid', '654321')
        data = self.request(library)[1]
        self.assertEqual({g['id'] for g in data['games'] if g['allowed']}, {one})
        body = {'game':one, 'version':data['access']['version']}
        self.assertEqual(self.request(launch, body)[0], 400)  # Waiting for agent sync.
        policy.report({'applied': [policy.epoch, policy.revision]})
        self.assertEqual(self.request('/api/panel')[1]['library']['status'], 'ready')
        for headers in ({'Cookie':''}, {'X-CSRF-Token':''}, {'X-Arcade-Control':''},
                        {'Origin':'http://invalid.example'}, {'Host':'invalid.example'}):
            self.assertEqual(self.request(launch, body, **headers)[0], 403)
        for request in [old, {'game':one}, {**body,'game':two}, {**body,'game':removed},
                        {**body,'game':'/path/to/rom'}, {**body,'game':{}}]:
            self.assertEqual(self.request(launch, request)[0], 400)
        rpc.assert_not_called()
        self.assertEqual(self.request(launch, body)[0], 200)
        self.assertEqual(self.request(launch, body)[0], 400)
        policy.report({'applied': [policy.epoch, policy.revision], 'playing': {'session':'test','game':one}})
        self.assertEqual(self.request(launch, body)[0], 400)
        policy.report({'applied': [policy.epoch, policy.revision]})
        self.assertEqual(policy.context['target'], 'kid')
        self.assertEqual(policy.library_access()['status'], 'ready')
        rpc.assert_called_once_with('/launch', {'game': one}, timeout=6)

    def test_library_and_pin_picker_filter_tools_but_preserve_admin_inventory(self):
        self.app.store.update_catalog([
            {'id':'client','name':'Custom title','system':'steam','relative':'Steam.steam'},
            {'id':'game','name':'King Boo','system':'steam','relative':'King Boo.steam'},
            {'id':'setup','name':'Configuration','system':'switch','relative':'citron_config.xci_config'},
        ])
        policy = self.app.policy
        policy.report({})
        self.assertEqual([g['id'] for g in policy.library()['games']], ['game'])
        with self.assertRaises(ValueError):
            policy.set_card_target('screen','select','c'*32,'client',policy.library_access()['version'])
        choices = policy.begin_pin_selection('123456')
        self.assertEqual([g['id'] for g in choices['games']], ['game'])
        self.assertEqual(choices['profiles'][0]['game_count'], 1)
        self.assertEqual(set(self.app.store.catalog()), {'client','game','setup'})
        policy.select_choice(choices['token'], 'profile', 'admin')
        self.assertEqual(set(policy.allowed()), {'client','game','setup'})

    def prepare_card_library(self):
        self.bootstrap()
        policy = self.app.policy
        first, second = '1'*32, '2'*32
        self.app.store.update_catalog([{'id':first,'name':'King Boo','system':'steam'},
                                       {'id':second,'name':'Other','system':'steam'}])
        self.app.store.save_profile({'id':'kid','name':'Kid','games':[first]})
        self.app.store.save_card({'label':'Player','kind':'profile','target':'kid'}, '01020304')
        self.app.store.save_card({'label':'Other','kind':'game','target':second}, '05060708')
        policy.report({'applied':[policy.epoch,policy.revision]})
        target = {'action':'select','key':'a'*32,'game':first,'version':policy.library_access()['version']}
        return policy, '/api/panel/library/card-target', target, second

    def test_card_launch_uses_single_game_grant_and_checks_assignment(self):
        policy, route, target, second = self.prepare_card_library()
        for headers in ({'Cookie':''}, {'X-CSRF-Token':''}, {'X-Arcade-Control':''},
                        {'Origin':'http://invalid.example'}, {'Host':'invalid.example'}):
            self.assertEqual(self.request(route, target, **headers)[0], 403)
        for bad in ({'key':''}, {'game':'removed'}, {'uid':'01020304'}, {'profile':'admin'}):
            self.assertEqual(self.request(route, {**target,**bad})[0], 400)
        self.assertTrue(self.request(route, target)[1]['active'])
        self.assertFalse(self.request(route, {**target,'action':'renew','version':'stale'})[1]['active'])
        self.assertIsNone(policy.context)
        for uid in ('00000000','05060708'):
            self.assertFalse(policy.scan(uid))
            self.assertIsNone(policy.context)
            self.assertIsNone(policy.next_launch())
            self.assertEqual(policy.library_access()['cardDeclined'],target['game'])
        self.assertTrue(policy.scan('01020304'))
        self.assertIsNone(policy.selection)
        self.assertIsNone(policy.card_target)
        self.assertEqual(policy.context['profile'],'kid')
        self.assertEqual(policy.allowed(), [target['game']])
        policy.refresh_policy()
        self.assertEqual(policy.context['kind'],'game')
        self.assertIsNone(policy.next_launch())
        policy.report({'applied':[policy.epoch, policy.revision]})
        self.assertEqual(policy.next_launch(),target['game'])
        self.assertTrue(policy.scan('01020304'))
        self.assertIsNone(policy.next_launch())
        self.assertEqual(policy.context['kind'],'game')
        policy.report({'playing':{'game':target['game'],'session':'single'}})
        policy.report({'playing':None})
        self.assertEqual(policy.library_access()['status'],'locked')
        self.assertTrue(self.request(route, {**target,'version':policy.library_access()['version']})[1]['active'])
        self.assertTrue(policy.scan('01020304'))
        card = self.app.store.card('01020304')
        self.app.store.save_card({**card, 'target':'admin'})
        policy.refresh_policy()
        self.assertIsNone(policy.context)
        self.assertIsNone(policy.next_launch())

    def test_card_target_is_short_lived_owner_scoped_and_does_not_override_enrollment(self):
        policy, route, target, second = self.prepare_card_library()
        now = policy.clock()
        policy.clock = lambda: now
        self.assertTrue(self.request(route, target)[1]['active'])
        new = {**target,'game':second,'key':'b'*32}
        self.assertTrue(self.request(route, new)[1]['active'])
        for action in ('renew','clear'):
            self.assertFalse(self.request(route,{**target,'action':action})[1]['active'])
        self.assertFalse(policy.scan('01020304'))
        self.assertIsNone(policy.context)
        self.assertTrue(policy.scan('05060708'))
        self.assertEqual(policy.context['target'],second)
        policy.report({'playing':{'game':second,'session':'dedicated'}})
        policy.report({'playing':None})
        target['version'] = policy.library_access()['version']
        self.assertTrue(self.request(route,target)[1]['active'])
        now += 4
        self.assertTrue(self.request(route,{**target,'action':'renew'})[1]['active'])
        now += 3
        policy.report({})
        self.assertFalse(policy.scan('05060708'))
        self.assertIsNone(policy.context)
        now += 4
        policy.report({})
        self.assertTrue(policy.scan('01020304'))
        self.assertEqual(policy.context['kind'],'profile')
        policy.request(None)
        target['version'] = policy.library_access()['version']
        self.assertTrue(self.request(route,target)[1]['active'])
        policy.begin_enrollment()
        policy.scan('01020304')
        self.assertIsNone(policy.context)
        policy.enrollment = None
        self.request(route,{**target,'action':'clear'})
        self.assertFalse(self.request(route,{**target,'action':'renew'})[1]['active'])
        self.assertTrue(policy.scan('01020304'))
        self.assertEqual(policy.context['kind'],'profile')

    def test_paired_tablet_card_uses_only_its_own_selection(self):
        policy, route, target, second = self.prepare_card_library()
        key = bytes(range(16))
        self.app.tablet_reader.key_file.write_text(key.hex())
        def tap():
            nonce = self.request('/api/panel/reader/challenge', {})[1]['nonce']
            proof = hmac.digest(key, ('card/'+nonce+'/01020304').encode(), 'sha256').hex()
            return self.request('/api/panel/reader/present', {'nonce':nonce,'proof':proof})[1]['accepted']
        self.assertTrue(self.request(route, {**target,'game':second})[1]['active'])
        self.assertFalse(tap())
        self.assertIsNone(policy.context)
        self.assertTrue(self.request(route,target)[1]['active'])
        self.assertTrue(tap())
        self.assertEqual(policy.context['kind'],'game')
        self.assertEqual(policy.context['target'],target['game'])
        policy.report({'playing':{'session':'paired','game':target['game']}})
        policy.report({'playing':None})
        target['version'] = policy.library_access()['version']
        self.assertTrue(self.request(route,target)[1]['active'])
        self.cookie = self.csrf = ''
        self.bootstrap()
        self.request(route,{**target,'action':'clear'})
        self.assertIsNotNone(policy.card_target)
        self.assertTrue(tap())
        self.assertEqual(policy.context['kind'],'profile')

    def test_library_pin_only_grants_the_requested_game_and_relocks(self):
        self.bootstrap()
        route = '/api/panel/library/launch'
        first, second = '1'*32, '2'*32
        self.app.store.update_catalog([{'id':first,'name':'King Boo','system':'steam'},
                                       {'id':second,'name':'Other','system':'steam'}])
        self.app.store.save_profile({'id':'kid','name':'Kid','pin':'654321','games':[first]})
        policy = self.app.policy
        rpc = self.app.rpc.call = Mock()
        policy.report({'applied':[policy.epoch, policy.revision]})
        version = self.request('/api/panel/library')[1]['access']['version']
        body = {'game':first, 'pin':'654321', 'version':version}
        self.assertEqual(self.request(route, body, **{'X-CSRF-Token':''})[0], 403)
        for bad in [{'version':'stale'}, {'pin':'000000'}, {'game':second, 'profile':'admin'},
                    {'game':'3'*32}, {'game':None}]:
            self.assertEqual(self.request(route, {**body, **bad})[0], 400)
            self.assertIsNone(policy.selection)
            self.assertIsNone(policy.context)
            self.assertIsNone(policy.next_launch())
        self.assertEqual(self.request(route, body)[0], 200)
        self.assertIsNone(policy.selection)
        self.assertEqual(policy.context['kind'], 'game')
        self.assertEqual(policy.context['profile'], 'kid')
        self.assertEqual(policy.sync()['allowed'], [first])
        self.assertEqual(self.request(route, body)[0], 400)
        self.assertIsNone(policy.next_launch())
        rpc.assert_not_called()
        applied = [policy.epoch, policy.revision]
        policy.report({'applied':applied})
        self.assertEqual(policy.next_launch(), first)
        self.assertIsNone(policy.next_launch())
        policy.report({'applied':applied, 'playing':{'session':'test','game':first}})
        policy.report({'applied':applied})
        self.assertEqual(policy.library_access()['status'], 'locked')
        self.assertEqual(policy.allowed(), [])
        self.assertEqual(self.request(route, body)[0], 400)

    def test_library_pin_cannot_take_over_a_player_or_pending_chooser(self):
        self.bootstrap()
        policy = self.app.policy
        self.app.store.update_catalog([{'id':'one','name':'One','system':'steam'}])
        policy.report({})
        def attempt():
            return self.request('/api/panel/library/launch',
                                {'game':'one','pin':'123456','version':policy.library_access()['version']})[0]
        token = policy.begin_pin_selection('123456')['token']
        self.assertEqual(attempt(), 400)
        self.assertEqual(policy.selection['token'], token)
        policy.select_choice(token, 'profile', 'admin')
        policy.report({'applied':[policy.epoch, policy.revision]})
        self.assertEqual(attempt(), 400)
        self.assertEqual(policy.context['kind'], 'profile')
        self.assertIsNone(policy.next_launch())

    def test_library_rechecks_cards_locks_stale_agent_and_failed_launch(self):
        policy = self.app.policy
        self.app.store.update_catalog([{'id':'one','name':'One','system':'test'}])
        policy.report({})
        self.app.store.save_card({'label':'Fixture','kind':'profile','target':'admin'}, '01020304')
        policy.scan('01020304')
        sync = {'applied':[policy.epoch,policy.revision]}
        policy.report(sync)
        version = policy.library_access()['version']
        launch = Mock()
        policy.agent_reported_at -= 10
        with self.assertRaises(ValueError):
            policy.launch_from_library('one', version, launch)
        policy.report(sync)
        policy.request_lock()
        with self.assertRaises(ValueError):
            policy.launch_from_library('one', version, launch)
        policy.confirmation(policy.pending['token'], cancel=True)
        launch.assert_not_called()
        launch.side_effect = OSError('Agent offline')
        with self.assertRaises(OSError):
            policy.launch_from_library('one', version, launch)
        self.assertEqual(policy.library_access()['status'], 'ready')
        self.assertEqual(policy.context['target'], 'admin')
        policy.request({'kind':'game','target':'one','name':'One'})
        policy.report({'applied':[policy.epoch,policy.revision]})
        with self.assertRaises(ValueError):
            policy.launch_from_library('one', policy.library_access()['version'], launch)
        self.assertEqual(policy.next_launch(), 'one')
        launch.assert_called_once_with('one')

    def test_lan_bootstrap_without_password_does_not_unlock_arcade_or_alter_pin(self):
        before = self.app.store.profile('admin')['pin']
        headers = self.bootstrap()
        self.assertIn('HttpOnly; SameSite=Strict',headers['Set-Cookie'])
        self.assertEqual(self.request('/api/admin')[0],200)
        self.assertIsNone(self.app.policy.context)
        self.assertTrue(self.app.store.get('enforcement'))
        self.assertEqual(self.app.store.profile('admin')['pin'],before)
        self.assertTrue(check_secret('123456',before))
        self.assertEqual(self.request('/api/panel/pin',{'pin':'wrong'})[0],400)
        self.assertEqual(self.request('/api/admin/scan',{'uid':'12345678'})[0],400)

    def test_optional_installer_on_setup_complete_local_network_only(self):
        self.app.assets = Path(self.temp.name)
        self.assertEqual(self.request('/tablet.apk')[0],404)
        (self.app.assets/'ArcadeCompanion.apk').write_bytes(b'fixture')
        self.app.config['admin_password_required'] = True
        self.assertEqual(self.request('/tablet.apk')[0],403)
        self.app.config['admin_password_required'] = False
        self.peer = '203.0.113.55'
        self.assertEqual(self.request('/tablet.apk')[0],403)
        self.peer = '10.1.2.3'
        conn = http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=5)
        self.addCleanup(conn.close)
        conn.request('GET','/tablet.apk')
        response = conn.getresponse()
        self.assertEqual(response.status,200)
        self.assertEqual(response.getheader('Content-Type'),'application/vnd.android.package-archive')
        self.assertEqual(response.read(),b'fixture')

    def test_paired_reader_proof_is_bound_to_a_session_and_used_only_once(self):
        self.bootstrap()
        start, finish = '/api/panel/reader/challenge', '/api/panel/reader/present'
        self.assertEqual(self.request(start, {})[0], 400)
        key = bytes(range(16))
        self.app.tablet_reader.key_file.write_text(key.hex())
        for headers in ({'Cookie':''}, {'X-CSRF-Token':''}, {'X-Arcade-Control':''},
                        {'Origin':'http://invalid.example'}, {'Host':'invalid.example'}):
            for url in (start,finish):
                self.assertEqual(self.request(url, {}, **headers)[0], 403)
        self.assertEqual(self.request(start, {'uid':'01020304'})[0], 400)
        self.app.policy.connected = True
        self.app.store.save_card({'label':'Fixture','kind':'profile','target':'admin'}, '01020304')
        def proof():
            status, challenge, _ = self.request(start, {})
            self.assertEqual(status, 200)
            nonce = challenge['nonce']
            self.assertEqual(challenge['server'], hmac.digest(key, ('server/'+nonce).encode(), 'sha256').hex())
            return {'nonce':nonce,'proof':hmac.digest(key, ('card/'+nonce+'/01020304').encode(), 'sha256').hex()}
        payload = proof()
        self.assertEqual(self.request(finish, {**payload,'uid':'01020304'})[0], 400)
        self.assertEqual(self.request(finish, payload)[0], 400)
        self.assertFalse(self.request(finish, {**proof(),'proof':'00'*32})[1]['accepted'])
        payload = proof()
        self.cookie, self.csrf = '', ''
        self.bootstrap()
        self.assertEqual(self.request(finish, payload)[0], 400)
        self.assertIsNone(self.app.policy.context)
        self.app.tablet_reader.clock = lambda: 10
        payload = proof()
        self.app.tablet_reader.clock = lambda: 19
        self.assertEqual(self.request(finish, payload)[0], 400)
        self.app.policy.begin_enrollment()
        self.assertEqual(self.request(finish, proof())[0], 400)
        self.assertIsNone(self.app.policy.enrollment['uid'])
        self.app.policy.enrollment = None
        self.app.policy.connected = False
        self.assertEqual(self.request(finish, proof())[0], 400)
        self.assertIsNone(self.app.policy.context)
        self.app.policy.connected = True
        payload = proof()
        self.assertTrue(self.request(finish, payload)[1]['accepted'])
        self.assertEqual(self.app.policy.context['target'], 'admin')
        self.assertFalse(self.app.policy.reader['sample_verified'])
        self.assertEqual(self.request(finish, payload)[0], 400)
        self.app.tablet_reader.key_file.unlink()
        self.assertEqual(self.request(start, {})[0], 400)

    def test_mutations_still_require_session_csrf_origin_header_and_allowed_host(self):
        self.bootstrap()
        data = {'idle_seconds':600}
        for headers in ({'Cookie':''},{'X-CSRF-Token':''},{'X-Arcade-Control':''},
                        {'Origin':'http://untrusted.example'},{'Host':'untrusted.example'}):
            with self.subTest(headers=headers):
                self.assertEqual(self.request('/api/admin/settings',data,**headers)[0],403)
                self.assertEqual(self.app.store.get('idle_seconds'),300)
        self.assertEqual(self.request('/api/admin/settings',data)[0],200)

    def test_public_peer_cannot_bootstrap_login_or_reuse_lan_session(self):
        self.bootstrap()
        self.peer='8.8.8.8'
        self.assertEqual(self.request('/api/public',**{'X-Forwarded-For':'127.0.0.1'})[0],403)
        self.assertEqual(self.request('/api/login',{})[0],403)
        self.assertEqual(self.request('/api/admin')[0],401)
        self.assertEqual(self.request('/api/admin/settings',{'idle_seconds':600})[0],403)

    def test_cross_site_bootstrap_and_unknown_host_cannot_create_session(self):
        for headers in ({'Origin':'http://untrusted.example'}, {'Sec-Fetch-Site':'cross-site'},
                        {'Host':'untrusted.example'}):
            with self.subTest(headers=headers):
                status,_,response = self.request('/api/public',**headers)
                self.assertEqual(status,403)
                self.assertNotIn('Set-Cookie',response)
        self.assertFalse(self.app.sessions)

    def test_existing_session_is_reused_and_expired_session_can_be_replaced(self):
        self.bootstrap()
        self.assertNotIn('Set-Cookie',self.request('/api/public')[2])
        for session in self.app.sessions.values():
            session['expires']=time.monotonic()-1
        self.assertEqual(self.request('/api/admin')[0],401)
        self.bootstrap()
        self.assertEqual(self.request('/api/admin')[0],200)

    def test_password_mode_restores_login_and_rejects_old_automatic_session(self):
        self.bootstrap()
        self.app.config['admin_password_required']=True
        self.assertFalse(self.request('/api/public')[1]['authenticated'])
        self.assertEqual(self.request('/api/admin')[0],401)
        self.assertEqual(self.request('/api/login',{'password':'wrong'})[0],400)
        self.assertEqual(self.request('/api/login',{'password':'test password only'})[0],200)

    def test_first_owner_setup_is_not_skipped_and_false_must_be_a_boolean(self):
        self.app.store.set('admin_password',None)
        status,body,headers=self.request('/api/public')
        self.assertEqual(status,200)
        self.assertTrue(body['setup'])
        self.assertFalse(body['authenticated'])
        self.assertNotIn('Set-Cookie',headers)
        self.assertEqual(self.request('/api/login',{})[0],400)
        for value in ('false',None,0):
            self.app.config['admin_password_required']=value
            self.assertTrue(self.request('/api/public')[1]['password_required'])


class PeerTests(unittest.TestCase):
    def test_only_loopback_and_private_lan_ranges_are_trusted(self):
        for peer in ('127.0.0.1','10.1.2.3','172.16.0.1','172.31.255.254','192.168.4.5',
                     '::1','fd00::123','fe80::1','::ffff:192.168.4.5'):
            with self.subTest(peer=peer): self.assertTrue(local_admin_peer(peer))
        for peer in ('8.8.8.8','192.0.2.20','100.64.0.1','0.0.0.0','169.254.1.2',
                     '172.32.0.1','::','2001:4860:4860::8888','not-an-ip'):
            with self.subTest(peer=peer): self.assertFalse(local_admin_peer(peer))


if __name__=='__main__':
    unittest.main()
