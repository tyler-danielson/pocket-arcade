"""Isolated tests for background Steam, authorization scope and game lifetimes."""
import os
from pathlib import Path
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gate
from arcaccess import steam_session as session, steam_launch as launch


class WarmSteamTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root/'steamapps').mkdir()
        self.flag = self.root/'on'
        self.flag.touch()
        self.agent = SimpleNamespace(lock=threading.RLock(), playing=None, registered=None,
                                     transitioning=False, steam_installing=False,
                                     steam_launch_until=0, clock=lambda:20)

    def test_background_only_at_idle_and_only_one_client(self):
        keeper = session.SteamKeeper()
        with patch.multiple(session, ENABLED=self.flag, STEAM=self.root, OWNER=self.root/'pid'), \
             patch.object(session,'in_use',return_value=False) as busy, \
             patch.object(session,'_start',return_value='220') as stamp, \
             patch.object(session.sp,'Popen') as start:
            start.return_value.pid = 123
            start.return_value.poll.return_value = None
            for name in ('playing','registered','transitioning','steam_installing','steam_launch_until'):
                setattr(self.agent,name,21)
                session.SteamKeeper().step(self.agent)
                setattr(self.agent,name,0)
            busy.return_value = True
            session.SteamKeeper().step(self.agent)
            start.assert_not_called()
            busy.return_value = False
            keeper.step(self.agent)
            self.assertEqual(session.owner(),123)
            session.SteamKeeper().step(self.agent)
            start.assert_called_once()
            self.assertEqual(start.call_args.args[0][-1],'-silent')
            self.assertTrue(start.call_args.kwargs['start_new_session'])
            self.assertEqual(start.call_args.kwargs['env']['SDL_JOYSTICK_HIDAPI_XBOX'],'0')
            stamp.return_value = '221'
            self.assertIsNone(session.owner(), 'Do not trust reused process IDs')
            self.flag.unlink()
            session.SteamKeeper().step(self.agent)
            start.assert_called_once()

    def test_temporary_installer_releases_only_its_managed_client(self):
        with patch.object(session,'owner',side_effect=[None,12,12,12,None]), \
             patch.object(session,'in_use',side_effect=[True,False]), \
             patch.object(session.sp,'run') as send, patch.object(session.time,'sleep'):
            session.release_for_install(Mock())
            send.assert_not_called()
            session.release_for_install(Mock())
            self.assertEqual(send.call_args.args[0],[*session.CLIENT,'-shutdown'])

    def test_only_valid_steam_shortcut_uses_the_scoped_launcher(self):
        path = self.root/'game.steam'
        env = {'PATH':'ordinary'}
        with patch.object(gate,'ENABLED',self.flag), patch.object(gate,'owner',return_value=None) as owned, \
             patch.object(gate.os,'access',return_value=True):
            path.write_text('steam://rungameid/123\n')
            gate.steam_environment(path,env)
            self.assertEqual(env,{'PATH':'ordinary'})
            owned.return_value=123
            path.write_text('steam://rungameid/123 -other')
            gate.steam_environment(path,env)
            self.assertEqual(env,{'PATH':'ordinary'})
            path.write_text('steam://rungameid/123\n')
            gate.steam_environment(path,env)
            self.assertEqual(env['ARCADE_STEAM_APP'],'123')
            self.assertTrue(env['PATH'].endswith('steam-bin'+os.pathsep+'ordinary'))

    def test_refuse_changed_game_or_switches(self):
        with patch.dict(os.environ,ARCADE_STEAM_APP='123'), patch.object(launch.sp,'Popen') as start:
            for args in [[],['steam://rungameid/3'],['-shutdown'],['steam://run/123','-silent']]:
                self.assertEqual(launch.launch(args),1)
            start.assert_not_called()

    def test_match_namespace_pids_only_for_selected_app_and_flatpak(self):
        for pid,appid,flatpak in [('404','123','Steam'),('405','99','Steam'),('406','123','Other')]:
            folder=self.root/pid
            (folder/'root').mkdir(parents=True)
            (folder/'root/.flatpak-info').touch()
            (folder/'environ').write_bytes(f'SteamAppId={appid}\0FLATPAK_ID=com.valvesoftware.{flatpak}\0'.encode())
            (folder/'status').write_text('NSpid:\t'+pid+'\t4\n')
        self.assertEqual(launch.game_pids('123',self.root),{'404','4'})

    def test_short_command_exit_does_not_end_play_and_helpers_can_change(self):
        sender=Mock()
        sender.poll.return_value=0
        reveal=Mock()
        with patch.object(launch,'game_pids',side_effect=[set(),{'1'},set(),{'2'},set(),set()]), \
             patch.object(launch,'foreground',side_effect=[False,True]), \
             patch.object(launch,'owner',return_value=100), \
             patch.object(launch.time,'monotonic',side_effect=[0,1,2,3,3.1,4,5]), \
             patch.object(launch.time,'sleep'), patch.object(launch.sp,'run') as commands:
            self.assertEqual(launch.wait_for_game('123',sender,reveal),0)
        reveal.assert_called_once_with()
        commands.assert_not_called()

    def test_early_launch_failure_always_removes_art(self):
        with patch.dict(os.environ,ARCADE_STEAM_APP='123'),patch.object(launch,'in_use',return_value=True), \
             patch.object(launch,'owner',return_value=12),patch.object(launch,'show_cover') as show, \
             patch.object(launch,'game_pids',return_value=set()),patch.object(launch.sp,'Popen') as popen:
            popen.return_value.poll.return_value=1
            self.assertEqual(launch.launch(['steam://rungameid/123']),1)
            show.return_value.stdin.close.assert_called_once()
            self.assertEqual(popen.call_args.args[0], [*session.CLIENT,'-silent','steam://rungameid/123'])


if __name__ == '__main__':
    unittest.main()
