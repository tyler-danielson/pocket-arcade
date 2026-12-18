"""USB/IP reconnection must not change sides or latch old joydev axes."""
import os
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import Mock, patch

from arcaccess.input_guard import LinuxInput
from arcaccess.home_pads import HomePads
from arcaccess.arcade_home import ArcadeHome, renderer_pressure


class PadTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        dev = root/'dev'
        dev.mkdir()
        nodes = []
        ports, selected = [], []
        for i, event in enumerate(('event21', 'event20')):
            remote, local = '1-1.3.'+str(i+2), '5-'+str(i+1)
            folder = root/'usb'/local
            node = folder/'input'/event
            node.mkdir(parents=True)
            nodes.insert(0, node)
            (dev/event).touch()
            for key, value in [('idVendor','0079'),('idProduct','0006'),('devnum',str(i+6))]:
                (folder/key).write_text(value)
            ports.insert(0, dict(local_busid=local, busid=remote, state=6))
            selected.append(dict(hub_port=str(i+2), busid=remote, vid_pid='0079:0006'))
        inputs = Mock()
        inputs.glob.return_value = nodes
        self.usb = LinuxInput(root/'usb', inputs, dev)
        self.ports = ports
        self.usb.status = lambda: ({'devices': selected}, ports)
        self.usb.open_verified = Mock(side_effect=lambda target: Path(target['path']).name)
        self.usb.grab = Mock(side_effect=AssertionError('home cannot grab sticks'))
        self.usb.release = Mock()
        self.usb.drain = Mock()
        self.axes = dict(event20=(0,0,[]), event21=(0,0,[]))
        def play(handle):
            x,y,buttons = self.axes[handle]
            return dict(x=x,y=y,buttons=set(buttons))
        self.usb.play = play
        self.now = 0
        self.pads = HomePads(self.usb, clock=lambda:self.now)
        self.addCleanup(self.pads.close)

    def test_reversed_enumeration_then_only_p2(self):
        self.pads.sample()
        self.axes['event21'] = (1,0,[288,297])
        self.axes['event20'] = (0,-1,[289])
        self.assertEqual(self.pads.sample(), [[1,0,513],[0,-1,2]])
        self.ports.pop()
        self.now += 2
        self.assertEqual(self.pads.sample(), [None,[0,-1,2]])
        self.usb.release.assert_called_once_with('event21')
        self.pads.close()
        self.assertEqual(self.usb.release.call_count, 2)

    def test_reconnect_reusing_a_node_needs_neutral_on_that_side_only(self):
        self.pads.sample()
        self.axes['event21'] = (0,-1,[288])
        self.axes['event20'] = (1,0,[])
        self.assertEqual(self.pads.sample(), [[0,-1,1],[1,0,0]])
        (self.usb.usb_root/'5-1'/'devnum').write_text('99')
        self.now += 2
        self.assertEqual(self.pads.sample(), [None,[1,0,0]])
        self.usb.release.assert_called_once_with('event21')
        self.axes['event21'] = (0,0,[])
        self.pads.sample()
        self.axes['event21'] = (0,-1,[])
        self.assertEqual(self.pads.sample(), [[0,-1,0],[1,0,0]])

    def test_fresh_neutral_required_and_loss_clears_one_side(self):
        self.axes['event20'] = (0,1,[288])
        self.assertEqual(self.pads.sample(), [[0,0,0],None])
        self.axes['event20'] = (0,0,[])
        self.pads.sample()
        self.axes['event20'] = (-1,0,[291])
        self.assertEqual(self.pads.sample()[1], [-1,0,8])
        self.usb.play = Mock(side_effect=OSError('gone'))
        self.assertEqual(self.pads.sample(), [None,None])
        self.assertEqual(self.usb.release.call_count, 2)


class RendererTests(unittest.TestCase):
    def test_only_managed_renderer_nearing_limit_triggers_recovery(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            for pid in ('6012','6013'):
                p=root/pid
                (p/'fd').mkdir(parents=True)
                title = b'chrome --type=renderer --lang=en\0' if pid=='6012' else b'chrome\0--type=renderer\0'
                (p/'cmdline').write_bytes(title)
                (p/'limits').write_text('Max open files            1024   4096    files\n')
            real_listdir = os.listdir
            counts = {'6012': 192, '6013': 1016}
            def listing(directory):
                if Path(directory).name == 'fd':
                    return range(counts[Path(directory).parent.name])
                return real_listdir(directory)
            with patch.object(os, 'getpgid', create=True, side_effect=lambda pid:5859 if pid==6012 else 111), \
                    patch('arcaccess.arcade_home.os.listdir', side_effect=listing):
                self.assertFalse(renderer_pressure(5859,root))
                counts['6012'] = 1016
                self.assertTrue(renderer_pressure(5859,root))

    def test_busy_games_and_recent_input_never_recycle(self):
        now=[9000.]
        agent=SimpleNamespace(playing=None,registered=None,transitioning=False,last_input=0,desired={'context':None})
        view=SimpleNamespace(directory=Path('.'),clock=lambda:now[0],updated=8999,walk=None,
                             session=lambda:dict(locked=True,tourSeconds=120,download=None))
        home=ArcadeHome(agent,view)
        home.process=Mock(pid=5859)
        home.process.poll.return_value=None
        home.frontmost=True
        with patch('arcaccess.arcade_home.renderer_pressure',return_value=True), patch.object(os,'killpg',create=True) as kill:
            for key,value in [('playing','pong'),('registered',True),('transitioning',True),('last_input',8999),('desired',{'context':{'kind':'profile'}})]:
                original=getattr(agent,key)
                setattr(agent,key,value)
                home.check_renderer()
                setattr(agent,key,original)
            kill.assert_not_called()
            now[0]+=90
            home.check_renderer()
            kill.assert_called_once()
            self.assertEqual(kill.call_args.args[0],5859)
            home.check_renderer()
            kill.assert_called_once()
