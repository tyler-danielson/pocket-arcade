import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from types import SimpleNamespace
from http.server import ThreadingHTTPServer
from arcaccess.arcade_view import ArcadeView, clean_settings, handler_for


class ArcadeViewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.now = 20
        self.agent = SimpleNamespace(lock=threading.RLock(), config={'enabled': True}, playing=None,
            registered=None, transitioning=False, desired={'epoch':'e', 'revision':1, 'allowed':[]},
            applied=['e',1], clock=lambda:self.now, lease=30,
            permission=lambda identity:identity in self.agent.desired['allowed'])
        self.agent.views = SimpleNamespace(games={'a':{'id':'a','system':'snes','system_name':'SNES',
            'relative':'Game (USA).zip','name':'Super Game','metadata':'<game><genre>Platform</genre></game>'}})
        self.view = ArcadeView(self.agent, self.temp.name, clock=lambda:self.now)
        self.map = {'player':{'x':0,'y':0},'room':'Concourse','nearby':None,
                    'layout':{'rooms':[{'x':-8,'y':-20,'w':12,'h':12,'name':'Classics','color':'#ffd06b'}],
                              'floors':[{'x':-8,'y':-8,'w':16,'h':16}], 'cabinets':[{'x':-6,'y':-15}]}}

    def tearDown(self):
        self.temp.cleanup()

    def test_arcades_share_a_floor_but_must_report_the_selected_entrance(self):
        branches = ['arcade', 'arcade-gold', 'arcade-orchard', 'arcade-boardwalk',
                    'arcade-sunset', 'arcade-ocean']
        locations = [dict(id=key, name=key, x=x*8, y=0, w=6, h=4, entry=dict(x=x*8+3, y=4),
                          description='Choose a game', district='Harbor')
                     for x, key in enumerate(branches)]
        self.map['layout']['town'] = dict(locations=locations, blocks=[])
        self.view.update({**self.map, 'walk': None, 'area': 'street'})
        for key in branches:
            trip = self.view.request_walk(dict(location=key, mode='jump'))['walk']
            self.view.update({**self.map, 'walk': dict(trip, status='arrived'),
                              'area': 'arcade', 'location': key})
            self.assertEqual(self.view.companion()['walk']['status'], 'arrived')
        trip = self.view.request_walk(dict(location='arcade-orchard', mode='walk'))['walk']
        self.view.update({**self.map, 'walk': dict(trip, status='arrived'),
                          'area': 'arcade', 'location': 'arcade-boardwalk'})
        self.assertEqual(self.view.companion()['walk']['status'], 'cancelled')

    def test_map_travel_requires_a_visible_location_and_matching_arrival(self):
        item = dict(id='home', name='Home', x=12, y=-4, w=6, h=4, entry=dict(x=15, y=0),
                    description='Consoles', district='Maple Street')
        self.map['layout']['town'] = dict(locations=[item], blocks=[])
        self.view.update({**self.map, 'walk': None, 'area': 'street'})
        for order in [{'mode':'jump','location':'pizza'}, {'mode':'jump','location':'unknown'},
                      {'mode':'launch','location':'home'}, {'mode':'walk','location':'home','x':0}]:
            with self.assertRaises(ValueError):
                self.view.request_walk(order)
        for mode in ['walk', 'jump']:
            trip = self.view.request_walk({'mode':mode, 'location':'home'})['walk']
            self.assertEqual(self.view.companion()['walk'], trip)
            self.view.update({**self.map, 'walk':dict(trip,status='arrived'),'area':'home','location':'home'})
            self.assertEqual(self.view.companion()['walk']['status'],'arrived')
            self.view.update({**self.map, 'walk':None, 'area':'street'})
            self.assertIsNone(self.view.companion()['walk'])
        self.assertFalse(self.view.allowed('a'))

    def test_live_route_is_only_drawn_for_the_matching_walk(self):
        home = dict(id='home', name='Home', x=12, y=-4, w=6, h=4, entry=dict(x=15, y=0),
                    description='Consoles', district='Maple Street')
        self.map['layout']['town'] = dict(locations=[home], blocks=[])
        frame = dict(self.map, walk=None, area='street')
        self.view.update(frame)
        order = dict(location='home', mode='walk')
        first = self.view.request_walk(order)['walk']
        route = {'phase':'ride', 'path':[[0, 0]], 'after':[[12, 0], [15, 0]],
                 'bus':{'from':[0, 0], 'to':[12, 0], 'progress':0.5,
                        'roads':[[0, 2], [4, 2], [4, 4], [12, 4]]}}
        frame.update(walk=dict(first, status='walking'), route=dict(route, ignored=True))
        self.assertNotIn('route', self.view.update(frame)['walk'])
        self.assertEqual(self.view.companion()['walk']['route'], route)
        for bad in [dict(route, path=[[0, 0]]*385), dict(route, after=[[float('nan'), 2]]),
                    dict(route, bus=dict(route['bus'], roads=[[1, 2]]*385)),
                    dict(route, bus=dict(route['bus'], roads=[[1, False]])),
                    dict(route, bus=dict(route['bus'], progress=1.2)), dict(route, phase='invalid')]:
            self.view.update(dict(frame, route=bad))
            state = self.view.companion()['walk']
            self.assertNotIn('route', state)
            self.assertEqual(state['status'], 'walking')
        self.view.update(frame)
        second = self.view.request_walk(order)['walk']
        self.assertNotIn('route', self.view.companion()['walk'])
        self.view.update(frame)
        self.assertEqual(self.view.companion()['walk'], second)
        self.view.update(dict(frame, walk=dict(second, status='walking')))
        self.view.request_walk({'cancel': second['id']})
        self.assertIsNone(self.view.companion()['walk'])

    def test_room_travel_is_bound_to_the_current_floor_plans(self):
        room = dict(x=-16, y=-10, w=12, h=10, id='upper:loft-0', count=3, detail='GBA')
        stair = dict(x=0, y=-4, w=2.56, h=2.88, up=False, code='1F', steps=6)
        plan = dict(area='upper', name='Second floor', rooms=[room], stairs=[stair], fixtures=[])
        self.map['layout']['plans'] = [plan]
        self.view.update({**self.map, 'walk': None})
        published = self.view.companion()['layout']['plans'][0]
        self.assertEqual((published['building'], published['code']), ('home', '2F'))
        self.assertEqual(published['stairs'][0]['steps'], 6)
        target = dict(roomId=room['id'], mode='walk')
        for invalid in [dict(roomId='upper:missing'), dict(mode='launch'), dict(x=1), dict(location='home')]:
            with self.assertRaises(ValueError):
                self.view.request_walk({**target, **invalid})
        for area in ['home', 'upper']:
            order = self.view.request_walk({**target, 'mode': 'jump'})['walk']
            self.view.update(dict(area=area, player=dict(x=-8, y=-5), roomId=room['id'],
                                  walk=dict(id=order['id'], status='arrived')))
            self.assertEqual(self.view.companion()['walk']['status'], 'arrived' if area=='upper' else 'cancelled')
        self.view.request_walk(target)
        self.map['layout']['plans'] = []
        self.assertIsNone(self.view.update({**self.map, 'walk':None})['walk'])
        self.assertFalse(self.view.allowed('a'))
        for bad in [dict(rooms=[room, room]), dict(area='arcade'), dict(stairs=[dict(stair, up=True)]),
                    dict(fixtures=[dict(room, kind='tv', w=-1)])]:
            self.map['layout']['plans'] = [{**plan, **bad}]
            with self.assertRaises(ValueError):
                self.view.update(self.map)

    def test_public_floor_never_unlocks_games(self):
        data=self.view.catalog()
        self.assertTrue(data['locked'])
        self.assertEqual(len(data['catalog']['games']),1)
        self.assertFalse(data['catalog']['games'][0]['unlocked'])
        self.agent.desired['allowed']=['a']; self.agent.desired['revision']=2; self.agent.applied=['e',2]
        self.assertTrue(self.view.catalog()['catalog']['games'][0]['unlocked'])
        self.assertFalse(self.view.allowed('forged-id'))

    def test_non_game_shortcuts_do_not_create_cabinets_or_empty_systems(self):
        examples = {
            'flatpak': ['The Chromium Authors.flatpak', 'Valve Corporation.flatpak','hmlendea.flatpak'],
            'odcommander': ['od-commander.odc'],
            'ports': ['GeForceNOW.sh','Sudachi Qlauncher.sh','Switch AppImages Updater.sh','Switch Updater.sh'],
            'steam': ['Steam.steam'],
            'switch': ['eden_config.xci_config','tools/eden_qlaunch.XCI_CONFIG'],
            'pygame': ['pygun/pygun.pygame'],
        }
        games = self.agent.views.games
        for system, names in examples.items():
            for name in names:
                games[name] = {**games['a'],'system':system,'relative':name}
        keep = {'steam':'King Boo.steam','switch':'Mario Kart 8 Deluxe.nsp',
                'ports':'Arcade Game.sh','pygame':'retrotrivia/retrotrivia.pygame',
                'flatpak':'My Game.flatpak','snes':'Steam.zip'}
        for system, name in keep.items():
            games[name] = {**games['a'],'system':system,'relative':name}
        data = self.view.catalog()['catalog']
        self.assertEqual({game['id'] for game in data['games']}, {'a', *keep.values()})
        self.assertEqual({s['id'] for s in data['systems']}, set(keep))
        self.assertIn('Steam.steam', games)

    def test_full_collection_survives_profiles_cards_expiry_and_catalog_refresh(self):
        self.agent.views.games['b']={**self.agent.views.games['a'],'id':'b','name':'Second Game','relative':'Second.zip'}
        for revision,kind,name,allowed in [(2,'profile','Alice',['a']),(3,'profile','Bo',['b']),(4,'game','Game card',['a'])]:
            self.agent.desired.update(revision=revision,context={'kind':kind,'name':name},allowed=allowed,grant='grant-'+str(revision))
            self.agent.applied=['e',revision]
            data=self.view.catalog()
            self.assertEqual({g['id'] for g in data['catalog']['games']},{'a','b'})
            self.assertEqual({g['id'] for g in data['catalog']['games'] if g['unlocked']},set(allowed))
            self.assertEqual(data['profile'],name)
            self.assertFalse(self.view.allowed('b' if allowed==['a'] else 'a'))
        before=self.view.session()['signature']
        self.agent.views.games={**self.agent.views.games,'c':{**self.agent.views.games['a'],'id':'c','name':'New game','relative':'New.zip'}}
        self.assertNotEqual(self.view.session()['signature'],before)
        self.assertEqual(len(self.view.catalog()['catalog']['games']),3)
        self.now=40
        data=self.view.catalog();self.assertTrue(data['locked']);self.assertEqual(data['profile'],'')
        self.assertTrue(all(not g['unlocked'] for g in data['catalog']['games']))
        self.now=20;self.agent.desired['closing']=True
        self.assertTrue(all(not g['unlocked'] for g in self.view.catalog()['catalog']['games']))

    def test_consumed_nfc_grant_and_exit_barrier_dim_games_without_removing_them(self):
        self.agent.desired.update(allowed=['a'],context={'kind':'game','name':'Game card'},grant='one-play')
        self.assertTrue(self.view.catalog()['catalog']['games'][0]['unlocked'])
        self.agent.consumed_grant='one-play'
        data=self.view.catalog();self.assertTrue(data['locked']);self.assertEqual(len(data['catalog']['games']),1)
        self.assertFalse(data['catalog']['games'][0]['unlocked'])
        self.agent.desired['grant']='another-play'
        self.assertTrue(self.view.catalog()['catalog']['games'][0]['unlocked'])
        self.agent.exit_barrier=['e',1]
        self.assertFalse(self.view.catalog()['catalog']['games'][0]['unlocked'])

    def test_walk_is_public_but_never_unlocks_or_launches_a_cabinet(self):
        self.view.update({**self.map, 'walk': None})
        first = self.view.request_walk({'game': 'a'})['walk']
        self.assertEqual(self.view.update({**self.map, 'walk': None})['walk'], first)
        report = {'id': first['id'], 'status': 'walking'}
        self.view.update({**self.map, 'walk': report})
        self.assertEqual(self.view.companion()['walk']['status'], 'walking')
        second = self.view.request_walk({'game': 'a'})['walk']
        self.view.request_walk({'cancel': first['id']})
        self.assertEqual(self.view.update({**self.map, 'walk': report})['walk'], second)
        arrival = {'id': second['id'], 'status': 'arrived'}
        self.assertIsNone(self.view.update({**self.map, 'nearby': 'a', 'walk': arrival})['walk'])
        self.assertEqual(self.view.companion()['walk']['status'], 'arrived')
        self.assertFalse(self.view.allowed('a'))
        self.assertIsNone(self.agent.playing)
        self.view.update({**self.map, 'walk': None})
        self.assertIsNone(self.view.companion()['walk'])

    def test_tour_preferences_update_without_rebuilding_the_catalog_and_expire_with_the_lease(self):
        catalog = self.view.catalog()
        self.assertEqual(catalog['tourSettings'], {})
        settings = dict(tour_route='1:2', sight_ms=8000, shop_ms=6000, cabinet_ms=10000)
        self.agent.desired.update(tour_settings=settings)
        self.assertEqual(self.view.session()['tourSettings'], settings)
        self.assertEqual(self.view.catalog()['tourSettings'], settings)
        self.assertEqual(self.view.session()['signature'], catalog['signature'])
        self.agent.lease = self.now
        self.assertEqual(self.view.session()['tourSettings'], {})

    def test_wander_route_is_passive_and_disappears_on_takeover(self):
        self.agent.desired.update(attract_seconds=120)
        self.agent.last_input = self.now - 130
        route = dict(phase='ride', origin=[61.5, 9.5], path=[[6, 10]], after=[[8, 11], [10, 12]],
                     bus={'from':[6, 10], 'to':[8, 11], 'progress':0.3, 'roads':[[6, 9], [8, 9]],
                          'fromName':'Pine Terrace', 'toName':'Ballfields'})
        frame = dict(self.map, area='street', walk=None, tour={'location':'fields'},
                     tourRoute=route, signature=self.view.session()['signature'])
        self.assertIsNone(self.view.update(frame)['walk'])
        state = self.view.companion()
        self.assertEqual(state['tourRoute'], route)
        self.assertIsNone(state['walk'])
        self.assertIsNone(state['target'])
        for change in [dict(tour=None), dict(signature='old'), dict(tourRoute=None),
                       dict(tourRoute=dict(route, origin=[0, float('nan')]))]:
            self.view.update(dict(frame, **change))
            self.assertNotIn('tourRoute', self.view.companion())
        self.view.update(frame)
        self.agent.last_input = self.now
        self.assertNotIn('tourRoute', self.view.companion())
        self.agent.last_input -= 130
        self.view.update(frame)
        order = self.view.request_walk({'game':'a'})['walk']
        self.assertNotIn('tourRoute', self.view.companion())
        self.assertEqual(self.view.update(frame)['walk'], order)
        self.assertNotIn('tourRoute', self.view.companion())

    def test_tour_destinations_are_passive_validated_and_separate_from_manual_trips(self):
        self.agent.desired.update(attract_seconds=120)
        self.agent.last_input = self.now - 130
        def report(game, **extra):
            return self.view.update({**self.map, 'walk': None, 'tour': game,
                                     'signature': self.view.session()['signature'], **extra})['tourSeconds']
        self.assertEqual(report(None), 120)
        for location in ('cinema', 'bridge', 'eastpier'):
            self.assertEqual(report({'location':location}), 120)
            state = self.view.companion()
            self.assertEqual(state['tour'], {'location':location})
            self.assertIsNone(state['walk'])
            self.assertIsNone(state['target'])
        for invalid in ({'location':'unknown'}, {'location':['cinema']}, {'location':'cinema','game':'a'}):
            self.assertEqual(report(invalid), 0)
            self.assertIsNone(self.view.companion()['tour'])
        self.assertEqual(report('a'), 120)
        data = self.view.companion()
        self.assertEqual(data['tour'], 'a')
        self.assertIsNone(data['walk'])
        self.assertIsNone(data['target'])  # walking to the game
        self.assertFalse(self.view.allowed('a'))
        self.assertEqual(report('a', nearby='a'), 120)
        self.assertEqual(self.view.companion()['target']['name'], 'Super Game')
        self.assertEqual(report('unknown'), 0)
        self.assertIsNone(self.view.companion()['tour'])
        self.assertEqual(report('a', signature='outdated'), 0)
        self.agent.desired.update(context={'kind':'profile','name':'Player'}, allowed=['b'])
        self.assertEqual(report('a'), 0)
        self.agent.desired['allowed'] = ['a']
        self.assertEqual(report('a'), 120)
        self.agent.last_input = self.now
        self.assertIsNone(self.view.companion()['tour'])
        self.assertEqual(report('a'), 0)
        self.agent.last_input -= 130
        self.assertEqual(report('a'), 120)
        trip = self.view.request_walk({'game':'a'})['walk']
        self.assertIsNone(self.view.companion()['tour'])
        self.assertEqual(report('a'), 0)
        self.assertEqual(self.view.companion()['walk'], trip)
        self.view.request_walk({'cancel':trip['id']})
        self.assertEqual(report('a'), 120)
        self.agent.lease = self.now
        self.assertEqual(report('a'), 0)
        self.assertIsNone(self.agent.playing)

    def test_walk_rejects_invalid_offline_and_busy_destinations(self):
        self.view.update(self.map)
        with self.assertRaises(ValueError):
            self.view.request_walk({'game': 'a'})  # Older floor without a walker.
        self.view.update({**self.map, 'walk': None})
        self.agent.views.games['utility'] = {'system': 'steam', 'relative': 'Steam.steam'}
        for body in ({'game': 'absent'}, {'game': 'utility'}, {'game':'a', 'x':4}, {'game': []}):
            with self.assertRaises(ValueError):
                self.view.request_walk(body)
        self.agent.playing = {'game': 'a'}
        with self.assertRaises(ValueError):
            self.view.request_walk({'game':'a'})
        self.agent.playing = None
        self.view.request_walk({'game':'a'})
        self.now += 4
        with self.assertRaises(ValueError):
            self.view.request_walk({'game':'a'})
        self.assertIsNone(self.view.update({**self.map, 'walk':None})['walk'])

    def test_manual_cancellation_and_wrong_cabinet_never_signal_arrival(self):
        self.view.update({**self.map, 'walk': None})
        for status in ('cancelled', 'arrived'):
            order = self.view.request_walk({'game':'a'})['walk']
            report = {'id': order['id'], 'status':status}
            self.assertIsNone(self.view.update({**self.map, 'walk':report})['walk'])
            self.assertEqual(self.view.companion()['walk']['status'], 'cancelled')
        order = self.view.request_walk({'game':'a'})['walk']
        self.view.request_walk({'cancel': order['id']})
        self.assertIsNone(self.view.update({**self.map, 'walk':order})['walk'])

    def test_map_switches_to_catalog_art_and_expires(self):
        self.view.update(self.map)
        self.assertTrue(self.view.companion()['active'])
        self.assertIsNone(self.view.companion()['target'])
        self.view.update({'player':{'x':-6,'y':-14},'nearby':'a'})
        self.assertEqual(self.view.companion()['target']['art'],'/art/snes/Game%20%28USA%29.zip')
        self.assertEqual(self.view.companion()['target']['name'],'Super Game')
        self.now+=3.1
        self.assertFalse(self.view.companion()['active'])

    def test_running_game_takes_priority_and_unknown_cabinet_has_no_art(self):
        self.map['nearby']='https://untrusted.example/evil'; self.view.update(self.map)
        self.assertIsNone(self.view.companion()['target'])
        self.agent.playing={'game':'a'}
        self.assertFalse(self.view.companion()['active'])

    def test_second_player_map_position_cannot_change_primary_cabinet_art(self):
        self.map['player2']={'x':-6,'y':-14}
        self.view.update(self.map)
        self.assertEqual(self.view.companion()['player2'],{'x':-6,'y':-14})
        self.assertIsNone(self.view.companion()['target'])
        self.view.update({'player':{'x':0,'y':0},'player2':{'x':9,'y':12},'nearby':'a'})
        self.assertEqual(self.view.companion()['target']['name'],'Super Game')
        for value in (float('nan'),float('inf'),True,100001):
            with self.assertRaises(ValueError):
                self.view.update({'player':{'x':0,'y':0},'player2':{'x':value,'y':0}})
        self.assertEqual(self.view.companion()['player2'],{'x':9,'y':12})
        self.view.update({'player':{'x':1,'y':0}})
        self.assertNotIn('player2',self.view.companion(),'Older clients remain supported')

    def test_preferences_validate_types_and_survive_restart(self):
        for invalid in ({'screenArtwork':1},{'defaultZoom':True},{'marqueeSpeed':'turbo'},{'unknown':False}):
            with self.assertRaises(ValueError):clean_settings(invalid)
        self.view.preferences({'marqueeSpeed':'slow','floorNames':False,'defaultZoom':1.5})
        restored=ArcadeView(self.agent,self.temp.name)
        self.assertEqual(restored.preferences()['settings']['defaultZoom'],1.5)

    def test_bad_layout_never_overwrites_previous_good_state(self):
        self.view.update(self.map)
        with self.assertRaises(ValueError):self.view.update({'player':{'x':float('nan'),'y':1}})
        self.assertEqual(self.view.companion()['player'],{'x':0,'y':0})

    def test_loopback_origin_host_and_traversal_boundaries(self):
        root=Path(self.temp.name)/'current';root.mkdir();(root/'Pocket-Arcade-Isometric-Prototype.html').write_text('home')
        (Path(self.temp.name)/'secret.json').write_text('private')
        server=ThreadingHTTPServer(('127.0.0.1',0),handler_for(self.view))
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        def request(path,body=None,host='127.0.0.1:8100',origin='http://127.0.0.1:8100'):
            connection=http.client.HTTPConnection('127.0.0.1',server.server_port)
            connection.request('GET' if body is None else 'POST',path,body=None if body is None else json.dumps(body),headers={'Host':host,'Origin':origin,'X-Arcade-Control':'1','Content-Type':'application/json'})
            response=connection.getresponse();raw=response.read();connection.close();return response.status,raw
        try:
            self.assertEqual(request('/')[0],200)
            self.assertEqual(request('/',host='evil.example')[0],403)
            self.assertEqual(request('/api/state',self.map,origin='https://evil.example')[0],403)
            self.assertEqual(request('/../secret.json')[0],404)
            self.assertEqual(request('/api/state',self.map)[0],200)
        finally:server.shutdown();server.server_close();thread.join()
