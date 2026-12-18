"""Touchpanel preferences, personal collections and grants in a disposable store."""
import copy
from datetime import datetime, timedelta
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arcaccess.common import game_id
from arcaccess.policy import Policy
from arcaccess.store import Store, TOUCH_DEFAULTS, TOUR_CHOICES, DAY_CHOICES


class TouchpanelTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / 'panel.sqlite'
        self.store = s = Store(self.path)
        self.addCleanup(s.db.close)
        self.games = [{'id': game_id('nes', str(i) + '.nes'), 'system': 'nes',
                       'relative': str(i) + '.nes', 'name': 'Game ' + str(i)} for i in range(16)]
        s.update_catalog(self.games)
        self.ids = [g['id'] for g in self.games]
        s.save_profile({'id': 'kid', 'name': 'Player', 'games': self.ids[:-1]})
        s.set('enforcement', True)
        self.now = 0
        self.today = datetime(2026, 12, 17, 16, 45)
        self.p = Policy(s, lambda: self.now, lambda: self.today)
        self.report()
        self.sign_in('kid')

    def report(self, playing=None, idle=0):
        self.p.report({'applied': [self.p.epoch, self.p.revision], 'input_idle': idle, 'playing': playing})

    def sign_in(self, profile):
        self.p.request({'kind': 'profile', 'target': profile, 'name': 'Player', 'card': None})
        self.report()
        self.version = self.p.library_access()['version']

    def test_favorite_idempotent_persistent_and_private(self):
        first = self.ids[0]
        for _ in range(2):
            self.p.set_favorite(first, self.version, True)
        self.assertEqual([g['id'] for g in self.p.library()['games'] if g['favorite']], [first])
        self.assertEqual(self.version, self.p.library_access()['version'])
        other = Store(self.path)
        self.addCleanup(other.db.close)
        self.assertEqual(other.favorites('kid'), [first])
        self.sign_in('admin')
        self.assertFalse(any(g['favorite'] for g in self.p.library()['games']))
        self.sign_in('kid')
        self.p.set_favorite(first, self.version, False)
        self.assertEqual(self.store.favorites('kid'), [])

    def test_no_arbitrary_owner_or_stale_player(self):
        old = self.version
        for game, value in [(self.ids[-1], True), (self.ids[0], 1), ('bad', True)]:
            with self.assertRaises(ValueError):
                self.p.set_favorite(game, old, value)
        self.sign_in('admin')
        with self.assertRaises(ValueError):
            self.p.set_favorite(self.ids[0], old, True)
        self.assertEqual(self.store.favorites('admin'), [])

    def test_real_starts_unique_newest_first_even_for_old_records(self):
        for i in [2, 1, 2]:
            self.report({'session': str(i), 'game': self.ids[i]})
            self.report()
        self.store.audit('game_started', profile='admin', game=self.ids[3])
        self.store.audit('game_started', profile='kid', game=self.ids[-1])
        self.store.audit('game_started', profile='kid', game='removed')
        self.store.audit('unlocked', profile='kid', game=self.ids[4])
        self.assertEqual(self.p.library()['recent'], [self.ids[2], self.ids[1]])
        for gid in self.ids[:-1]:
            self.store.audit('game_started', profile='kid', game=gid)
        self.assertEqual(self.p.library()['recent'], self.ids[-2:-14:-1])

    def test_locked_and_one_game_grants_have_no_collections(self):
        first = self.ids[0]
        self.p.set_favorite(first, self.version, True)
        self.store.audit('game_started', profile='kid', game=first)
        for grant in [None, {'kind': 'game', 'profile': 'kid', 'target': first, 'name': 'One game'}]:
            self.p.request(grant)
            self.report()
            data = self.p.library()
            self.assertEqual(data['recent'], [])
            self.assertFalse(any(g['favorite'] for g in data['games']))
            with self.assertRaises(ValueError):
                self.p.set_favorite(first, data['access']['version'], False)

    def test_revoked_and_missing_games_drop_from_both_lists(self):
        for gid in self.ids[:3]:
            self.p.set_favorite(gid, self.version, True)
            self.store.audit('game_started', profile='kid', game=gid)
        self.store.update_catalog(self.games[1:])
        self.store.save_profile({'id': 'kid', 'name': 'Player', 'games': self.ids[2:3]})
        self.p.refresh_policy()
        self.report()
        data = self.p.library()
        self.assertEqual(data['recent'], self.ids[2:3])
        self.assertEqual([g['id'] for g in data['games'] if g['favorite']], data['recent'])

    def test_settings_validation_and_atomicity(self):
        settings = dict(TOUCH_DEFAULTS, show_locked=False, attract_seconds=0)
        self.store.save_touchpanel({'touchpanel': settings, 'idle_seconds': 600})
        self.assertEqual(self.p.state()['touchpanel'], settings)
        self.assertEqual(len(self.p.library()['games']), 15)
        self.p.request(None)
        self.assertEqual(len(self.p.library()['games']), 16)
        for invalid in [None, {}, dict(settings, sounds=1), dict(settings, brightness=0),
                        dict(settings, playing='launch'), dict(settings, arbitrary=True),
                        dict(settings, tour_route='0:0'), dict(settings, tour_route='3:5000'),
                        dict(settings, cabinet_ms=True), dict(settings, shop_ms=-6000),
                        dict(settings, sight_ms=4500.0), dict(settings, match_cabinet=1),
                        dict(settings, town_light='wrong'), dict(settings, sunset=4),
                        dict(settings, daily_game='unknown'), dict(settings, daily_every=True),
                        dict(settings, daily_poster=1),
                        dict(settings, slide_seconds=0), dict(settings, attract_media='unmuted')]:
            with self.assertRaises(ValueError):
                self.store.save_touchpanel({'touchpanel': invalid, 'idle_seconds': 300})
        self.assertEqual(self.store.touchpanel(), settings)
        self.assertEqual(self.store.get('idle_seconds'), 600)

    def test_tour_settings_sync_without_changing_grants_or_access_version(self):
        before = self.p.sync()
        settings = dict(TOUCH_DEFAULTS, tour_route='1:3', cabinet_ms=20000, shop_ms=3000, sight_ms=10000,
                        nearby='marquee', playing='controls', slide_seconds=15, attract_media='artwork',
                        match_cabinet=False)
        self.store.save_touchpanel({'touchpanel': settings, 'idle_seconds': 300})
        self.assertEqual(self.p.sync(), dict(before, tour_settings={
            **before['tour_settings'], 'tour_route':'1:3', 'cabinet_ms':20000, 'shop_ms':3000, 'sight_ms':10000}))
        self.assertEqual(self.p.state()['touchpanel'], settings)
        reopened = Store(self.path)
        self.addCleanup(reopened.db.close)
        self.assertEqual(reopened.touchpanel(), settings)

    def test_existing_preferences_and_pre_tour_backups_keep_player_choices(self):
        self.store.save_profile({'id':'admin','name':'Admin','all_games': True,'pin':'123456'})
        old = {k:v for k,v in TOUCH_DEFAULTS.items() if k not in TOUR_CHOICES and k not in DAY_CHOICES}
        old.update(nearby='map', playing='controls', attract_seconds=60)
        self.store.set('touchpanel', old)
        expected = dict(TOUCH_DEFAULTS, **old)
        self.assertEqual(self.store.touchpanel(), expected)
        backup = self.store.backup()
        backup['touchpanel'] = old
        self.store.set('touchpanel', dict(TOUCH_DEFAULTS, tour_route='1:0'))
        self.store.restore(backup)
        self.assertEqual(self.store.touchpanel(), expected)
        previous = {k:v for k,v in expected.items() if k not in DAY_CHOICES}
        previous.update(tour_route='1:3', cabinet_ms=30000)
        self.store.restore(dict(backup, touchpanel=previous))
        self.assertEqual(self.store.touchpanel(), {**expected, **previous})
        backup['touchpanel']['shop_ms'] = 6000
        with self.assertRaises(ValueError):
            self.store.restore(backup)

    def test_weather_settings_and_pre_season_backup(self):
        self.store.save_profile({'id':'admin','name':'Admin','all_games': True,'pin':'123456'})
        backup = self.store.backup()
        old = dict(TOUCH_DEFAULTS, town_light='sunset', sunrise=6)
        del old['town_season'], old['town_weather']
        self.store.restore(dict(backup, touchpanel=old))
        self.assertEqual(self.store.touchpanel(), dict(old, town_season='calendar', town_weather='auto'))
        self.assertEqual(self.p.sync()['tour_settings']['local_date'], self.today.date().isoformat())
        for season, weather in [('fall', 'breeze'), ('spring', 'rain'), ('winter', 'snow'), ('summer', 'clear')]:
            self.store.save_touchpanel(dict(touchpanel=dict(old, town_season=season, town_weather=weather),
                                            idle_seconds=300))
            tour = self.p.sync()['tour_settings']
            self.assertEqual((tour['town_season'], tour['town_weather']), (season, weather))
        with self.assertRaises(ValueError):
            self.store.restore(dict(backup, touchpanel=dict(old, town_season='winter')))
        with self.assertRaises(ValueError):
            self.store.save_touchpanel(dict(touchpanel=dict(TOUCH_DEFAULTS, town_weather='invalid'),
                                            idle_seconds=300))

    def test_clock_rollover_and_daily_pick_never_change_grants(self):
        self.p.request(None)
        self.report()
        self.today = self.today.replace(hour=23, minute=59)
        before = self.p.sync()
        settings = before['tour_settings']
        self.assertEqual(settings['minute'], 1439)
        self.assertEqual(settings['town_light'], 'clock')
        self.assertEqual(settings['daily_game'], self.p.state(public=True)['touchpanel']['daily_game'])
        self.assertEqual(self.p.state()['touchpanel']['daily_game'], 'rotate')
        self.today += timedelta(minutes=1)
        after = self.p.sync()
        self.assertEqual(after['tour_settings']['minute'], 0)
        self.assertNotEqual(after['tour_settings']['daily_game'], settings['daily_game'])
        self.assertEqual(before, dict(after, tour_settings=settings))
        winners = set()
        for _ in self.games:
            winners.add(self.p.sync()['tour_settings']['daily_game'])
            self.today += timedelta(days=1)
        self.assertEqual(winners, set(self.ids))
        self.assertEqual(self.p.sync()['tour_settings']['daily_game'], after['tour_settings']['daily_game'])

    def test_restricted_pin_and_removed_games_fall_back_without_leaking_the_pin(self):
        def pin(game):
            self.store.save_touchpanel({'touchpanel':dict(TOUCH_DEFAULTS, daily_game=game),
                                        'idle_seconds':300})
        pin(self.ids[-1])
        featured = self.p.sync()['tour_settings']['daily_game']
        self.assertIn(featured, self.ids[:-1])
        self.assertEqual(self.p.state(public=True)['touchpanel']['daily_game'], featured)
        self.assertEqual(self.p.state()['touchpanel']['daily_game'], self.ids[-1])
        self.p.request(None)
        self.report()
        self.assertEqual(self.p.sync()['tour_settings']['daily_game'], self.ids[-1])
        self.store.update_catalog(self.games[:1])
        self.assertEqual(self.p.sync()['tour_settings']['daily_game'], self.ids[0])
        pin('off')
        self.assertIsNone(self.p.sync()['tour_settings']['daily_game'])
        pin('rotate')
        self.store.update_catalog([])
        self.assertIsNone(self.p.sync()['tour_settings']['daily_game'])

    def test_restore_keeps_settings_and_favorites_and_accepts_old_backups(self):
        self.store.save_profile({'id':'admin','name':'Admin','all_games': True,'pin':'123456'})
        self.p.set_favorite(self.ids[0], self.version, True)
        saved = self.store.backup()
        bad = copy.deepcopy(saved)
        bad['profiles'][0]['favorites'] = ['invalid']
        with self.assertRaises(ValueError):
            self.store.restore(bad)
        self.store.set_favorite('kid', self.ids[0], False)
        self.store.restore(saved)
        self.assertEqual(self.store.favorites('kid'), self.ids[:1])
        del saved['touchpanel']
        for profile in saved['profiles']:
            del profile['favorites']
        self.store.restore(saved)
        self.assertEqual(self.store.touchpanel(), TOUCH_DEFAULTS)

    def test_idle_respects_touch_and_joystick_and_does_not_end_a_game(self):
        self.assertEqual(self.store.get('idle_seconds'), 300)
        self.now = 122
        self.report(idle=1)
        self.assertEqual(self.p.state()['idle'], 1)
        self.now = 245
        self.report(idle=124)
        self.assertEqual(self.p.state()['idle'], 124)
        self.p.activity()
        self.assertEqual(self.p.state()['idle'], 0)
        self.now = 640
        self.report({'session': 's', 'game': self.ids[0]}, idle=430)
        self.assertIsNotNone(self.p.context)
        self.report(idle=430)
        self.now += 300
        self.report(idle=730)
        self.assertIsNone(self.p.context)

    def test_tour_uses_both_idle_clocks_and_never_keeps_a_player_signed_in(self):
        self.store.set("admin_password", "configured")
        initial = self.p.sync()
        self.now = 121
        self.report(idle=119)
        self.assertEqual(self.p.sync()['attract_seconds'], 0)
        self.report(idle=121)
        self.assertEqual(self.p.sync(), dict(initial, attract_seconds=120))
        self.assertEqual(self.p.panel_idle(), 121)
        self.p.activity()
        self.assertEqual(self.p.sync()['attract_seconds'], 0)
        self.now += 301
        self.report(idle=422)
        self.assertIsNone(self.p.context)
        self.assertEqual(self.p.sync()['attract_seconds'], 0)
        self.now += 120
        self.report(idle=542)
        self.assertEqual(self.p.sync()['attract_seconds'], 120)
        self.assertEqual(self.p.sync()['allowed'], [])
        self.store.save_touchpanel({'touchpanel': dict(TOUCH_DEFAULTS, attract_seconds=0),
                                    'idle_seconds': 300})
        self.assertEqual(self.p.sync()['attract_seconds'], 0)

    def test_no_tour_during_handoff_or_game(self):
        self.store.set("admin_password", "configured")
        self.now = 130
        self.report(idle=130)
        self.p.library_start_until = self.now + 5
        self.assertEqual(self.p.sync()['attract_seconds'], 0)
        self.now += 6
        self.assertEqual(self.p.sync()['attract_seconds'], 0)  # stale heartbeat
        self.report(idle=136)
        self.assertEqual(self.p.sync()['attract_seconds'], 120)
        self.report({'session': 's', 'game': self.ids[0]}, idle=136)
        self.assertEqual(self.p.sync()['attract_seconds'], 0)

    def test_idle_renewals_never_select_an_attract_game(self):
        gid = self.ids[0]
        self.p.set_card_target('panel', 'select', 'a' * 32, gid, self.version)
        self.now = 121
        self.report(idle=121)
        self.p.set_card_target('panel', 'renew', 'a' * 32, gid, self.version)
        self.assertIsNone(self.p._scan_target(True, None))
        self.p.set_card_target('panel', 'select', 'b' * 32, gid, self.version)
        self.assertEqual(self.p._scan_target(True, None)['game'], gid)
