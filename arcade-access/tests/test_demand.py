"""First play uses the real catalog, policy and file copy with a fake ES handoff."""
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from input_guard_fixture import ReadyInputGuard
from test_nas_library import Fixture
from arcaccess.agent import Agent
from arcaccess.arcade_view import ArcadeView
from arcaccess import nas_library as lib
from arcaccess.views import Views


class DemandTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        f = self.f = Fixture(Path(temp.name).resolve())
        self.row = f.browse(query='Race Night')['games'][0]
        self.key, self.gid = self.row['key'], self.row['id']
        self.assertNotIn('error', f.change({self.key:'demand'}))
        self.target = Path(f.games[self.gid]['path'])
        f.preflight = lambda: {'ready':True, 'errors':[]}
        self.agent = Agent({'enabled':True}, f, input_guard=ReadyInputGuard())
        self.agent.library = f.api
        f.api.agent = self.agent
        self.agent._handoff = Mock(return_value={'ok':True})
        self.agent.selector_catalog = True
        self.addCleanup(f.api.stop)
        self.grant()

    def grant(self, revision=1, allowed=True):
        self.agent.sync({'enabled':True, 'allowed':[self.gid] if allowed else [],
                         'epoch':'e'*32, 'revision':revision, 'grant':'once',
                         'context':{'kind':'game','target':self.gid,'name':'Race Night'}})
        self.agent.applied = ['e'*32,revision]

    def play(self):
        return self.agent.launch({'game':self.gid})

    def wait(self):
        self.f.api.worker.join(5)
        self.assertFalse(self.f.api.worker.is_alive())
        return self.f.api.job

    def test_browse_then_play_downloads_once_even_after_restart_offline(self):
        f = self.f
        self.assertEqual(f.browse(filter='demand')['games'][0]['id'], self.gid)
        self.assertEqual(f.browse(filter='local')['total'], 1)
        self.assertTrue(f.browse(filter='demand')['games'][0]['visible'])
        self.assertIn(self.gid, f.games)
        self.assertFalse(self.target.exists())
        with patch.object(lib,'install',wraps=lib.install) as copy:
            self.assertTrue(self.play()['downloading'])
            self.assertNotIn('error', self.wait())
            self.assertEqual(self.target.read_bytes(),f.source.read_bytes())
            self.agent._handoff.assert_called_once_with(f.root/'active'/'snes'/(self.gid+'.zip'))
            self.assertEqual(f.browse(filter='demand')['total'],0)
            self.assertEqual(f.browse(filter='local')['total'],2)
            f.api.connector = Mock(side_effect=OSError('offline'))
            f.source.unlink()
            f.reload()
            self.assertEqual(Path(f.games[self.gid]['path']),self.target)
            self.assertEqual(self.play(),{'ok':True})
            self.assertEqual(self.agent._handoff.call_count,2)
            f.api.connector.assert_not_called()
            self.assertEqual(copy.call_count,1)
            self.assertNotIn('error',f.change({self.key:'hide'}))
            self.assertNotIn(self.gid,f.games)
            self.assertNotIn('error',f.change({self.key:'demand'}))
            self.assertTrue(self.target.is_file())

    @unittest.skipIf(os.name=='nt','EmulationStation uses Linux symlinks')
    def test_projected_menu_link_exists_and_only_real_rom_can_reach_emulator(self):
        f = self.f
        view = Views.__new__(Views)
        view.root, view.systems, view.games = f.root, f.systems, f.games
        view.prepare([self.gid], 'Ready')
        link = next((f.root/'views').glob('*/snes/*.zip'))
        self.assertTrue(link.is_file())
        self.assertFalse(self.target.exists())
        body = {'pid':os.getpid(), 'system':'snes','path':str(link)}
        with self.assertRaises(ValueError):
            self.agent.authorize(body)
        self.assertFalse(self.agent.registered)
        self.play()
        self.assertNotIn('error',self.wait())
        self.assertEqual(self.agent.authorize(body)['path'],str(self.target))
        self.assertEqual(self.agent.consumed_grant,'once')

    def test_locked_or_hidden_game_never_downloads(self):
        with patch.object(lib,'install') as copy:
            self.grant(2,False)
            with self.assertRaises(ValueError):
                self.play()
            self.grant(3)
            self.f.change({self.key:'hide'})
            self.assertNotIn(self.gid,self.f.games)
            self.grant(4,False)
            with self.assertRaises(ValueError):
                self.play()
            copy.assert_not_called()

    def test_network_loss_space_and_changed_source_are_retryable(self):
        f=self.f
        with patch.object(f.api,'connector',side_effect=OSError('offline')):
            self.play()
            self.assertIn('NAS',self.wait()['error'])
        with patch.object(lib.shutil,'disk_usage',return_value=Mock(free=lib.RESERVE)):
            self.play()
            self.assertIn('space',self.wait()['error'])
        data=f.source.read_bytes()
        f.source.write_bytes(b'changed')
        self.play()
        self.assertIn('changed',self.wait()['error'])
        self.agent._handoff.assert_not_called()
        self.assertFalse(self.target.exists())
        self.assertIsNone(self.agent.consumed_grant)
        self.assertIsNotNone(self.agent.status()['download']['error'])
        f.source.write_bytes(data)
        self.play()
        self.assertNotIn('error',self.wait())
        self.agent._handoff.assert_called_once()

    def test_busy_worker_grant_change_and_cancellation(self):
        f = self.f
        entered, resume = threading.Event(), threading.Event()
        def connect(_):
            entered.set()
            resume.wait(4)
            return f.mount
        f.api.connector=connect
        for cancel in (True,False):
            entered.clear()
            resume.clear()
            self.play()
            try:
                self.assertTrue(entered.wait(2))
                self.assertIn('NAS',ArcadeView(self.agent).session()['download'])
                with self.assertRaises(ValueError):
                    self.play()
                with self.assertRaises(ValueError):
                    f.api.handle({'action':'scan'})
                if cancel:
                    f.api.handle({'action':'cancel'})
                else:
                    self.grant(2)  # same title, different policy
            finally:
                resume.set()
            self.assertIn('error',self.wait())
            self.assertFalse(self.target.exists())
            self.assertEqual(list(self.target.parent.glob('.copy-*')),[])
            self.agent._handoff.assert_not_called()
