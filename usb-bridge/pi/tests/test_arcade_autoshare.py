"""Hub relocation selection and ownership tests; these do not prove real USB input."""
import copy
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location('arcade_autoshare', Path(__file__).resolve().parents[1] / 'arcade_autoshare.py')
arcade = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(arcade)


class HubTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.sysfs = self.root / 'sys'
        self.sysfs.mkdir()
        self.state = self.root / 'state.json'
        self.shares = self.root / 'shares.json'
        self.config = {'hub': {'vid_pid': '05e3:0610'}, 'devices': [
            {'hub_port': '2', 'vid_pid': '0079:0006'},
            {'hub_port': '3', 'vid_pid': '0079:0006'}]}
        self.calls, self.reports = [], []
        self.cleanup_fails = set()
        self.fail_after_record = False
        arcade.STOP.clear()

    def device(self, busid, identity='0079:0006', devnum='5', device_class='00'):
        path = self.sysfs / busid
        path.mkdir(exist_ok=True)
        vendor, product = identity.split(':')
        for key, value in dict(idVendor=vendor, idProduct=product, devnum=devnum, bDeviceClass=device_class).items():
            (path / key).write_text(value)
        return path

    def hub(self, busid, devnum='5'):
        self.device(busid, '05e3:0610', '4', '09')
        self.device(busid + '.2', devnum=devnum)
        self.device(busid + '.3', devnum=str(int(devnum) + 1))

    def remove_hub(self, busid):
        for path in list(self.sysfs.iterdir()):
            if path.name == busid or path.name.startswith(busid + '.'):
                shutil.rmtree(path)

    def helper(self, *args):
        self.calls.append(args)
        shares = arcade.read_json(self.shares)
        command, busid = args[:2]
        if command == 'share':
            self.assertEqual(args[2:], ('--expected', '0079:0006', '--allow-replug'))
            observed = arcade.fingerprint(self.sysfs / busid)
            # Receipt must precede even a failed/partially completed helper.
            self.assertIn(observed, arcade.read_json(self.state)[busid])
            shares[busid] = observed
            self.shares.write_text(json.dumps(shares))
            if self.fail_after_record:
                raise RuntimeError('interrupted after helper ownership write')
            return {'device': observed}
        self.assertEqual(command, 'unshare')
        if busid in self.cleanup_fails:
            raise RuntimeError('port_cleanup_pending')
        del shares[busid]
        self.shares.write_text(json.dumps(shares))
        return {'busid': busid}

    def manager(self):
        return arcade.PortableExports(self.state, self.shares, self.sysfs, self.helper)

    def cycle(self, manager):
        try:
            devices = arcade.resolve_devices(self.config, self.sysfs)
        except ValueError:
            devices = []
        manager.reconcile(devices, lambda busid, status: self.reports.append((busid, status)))

    def test_relocation_preserves_controller_socket_order(self):
        for parent in ['1-1.2', '1-1.1.2', '1-1.3', '1-1.1.3']:
            self.hub(parent)
            selected = arcade.resolve_devices(self.config, self.sysfs)
            self.assertEqual([d['busid'] for d in selected], [parent + '.2', parent + '.3'])
            self.remove_hub(parent)

    def test_requires_unique_hub_not_just_unique_complete_pair(self):
        self.hub('1-1.2')
        self.device('1-1.3', '05e3:0610', '8', '09')
        with self.assertRaisesRegex(ValueError, 'multiple matching hubs'):
            arcade.resolve_devices(self.config, self.sysfs)

    def test_does_not_treat_nonhub_or_wrong_model_as_hub(self):
        for model, device_class in [('05e3:0610', '00'), ('0424:2514', '09')]:
            self.device('1-1.2', model, '4', device_class)
            with self.assertRaisesRegex(ValueError, 'waiting for hub'):
                arcade.resolve_devices(self.config, self.sysfs)

    def test_requires_all_configured_encoders_and_correct_identity(self):
        self.hub('1-1.2')
        shutil.rmtree(self.sysfs / '1-1.2.3')
        with self.assertRaisesRegex(ValueError, 'all configured'):
            arcade.resolve_devices(self.config, self.sysfs)
        self.device('1-1.2.3', '1234:5678')
        with self.assertRaisesRegex(ValueError, 'different device'):
            arcade.resolve_devices(self.config, self.sysfs)

    def test_read_only_selection_reports_live_layout_and_fails_closed(self):
        absent = arcade.resolve_selection(self.config, self.sysfs)
        self.assertEqual(absent['schema_version'], 1)
        self.assertEqual(absent['hub'], {'vid_pid': '05e3:0610', 'busid': None})
        self.assertEqual(absent['devices'], [])
        self.hub('1-1.2')
        selected = arcade.resolve_selection(self.config, self.sysfs)
        self.assertEqual(selected['hub'], {'vid_pid': '05e3:0610', 'busid': '1-1.2'})
        self.assertEqual(selected['devices'], [
            {'hub_port': '2', 'busid': '1-1.2.2', 'vid_pid': '0079:0006'},
            {'hub_port': '3', 'busid': '1-1.2.3', 'vid_pid': '0079:0006'}])
        self.hub('1-1.3', '9')
        ambiguous = arcade.resolve_selection(self.config, self.sysfs)
        self.assertEqual(ambiguous['devices'], [])
        self.assertIn('multiple', ambiguous['reason'])
        self.assertFalse(self.state.exists())
        self.assertFalse(self.shares.exists())
        self.assertEqual(self.calls, [])

    def test_config_validation_rejects_mixed_unsafe_and_duplicate_sockets(self):
        self.assertIs(arcade.validate_config(self.config), self.config)
        bad_configs = []
        for port in ['../2', '0', '2.3', '--port=2', 2]:
            config = copy.deepcopy(self.config)
            config['devices'][0]['hub_port'] = port
            bad_configs.append(config)
        config = copy.deepcopy(self.config)
        config['devices'][0]['busid'] = '1-1.2.2'
        bad_configs.append(config)
        config = copy.deepcopy(self.config)
        config['devices'][1]['hub_port'] = '2'
        bad_configs.append(config)
        bad_configs += [{'devices': self.config['devices']}, {'hub': None, 'devices': []}]
        for config in bad_configs:
            with self.subTest(config=config), self.assertRaises(ValueError):
                arcade.validate_config(config)

    def test_legacy_config_remains_fixed_port(self):
        config = {'devices': [{'busid': '1-1.2.2', 'vid_pid': '0079:0006'}]}
        arcade.validate_config(config)
        self.assertEqual(arcade.resolve_devices(config, self.sysfs), config['devices'])

    def test_relocation_retires_old_exports_before_sharing_new(self):
        self.hub('1-1.2')
        manager = self.manager()
        self.cycle(manager)
        self.remove_hub('1-1.2')
        self.hub('1-1.1.2', '8')
        self.calls.clear()
        self.cycle(manager)
        self.assertEqual([call[:2] for call in self.calls], [
            ('unshare', '1-1.2.2'), ('unshare', '1-1.2.3'),
            ('share', '1-1.1.2.2'), ('share', '1-1.1.2.3')])
        self.assertEqual(set(manager.owned), {'1-1.1.2.2', '1-1.1.2.3'})

    def test_retained_missing_matches_do_not_block_move_or_return_after_restart(self):
        self.hub('1-1.2')
        manager = self.manager()
        self.cycle(manager)
        self.cleanup_fails.update(['1-1.2.2', '1-1.2.3'])
        self.remove_hub('1-1.2')
        self.hub('1-1.1.2', '8')
        self.cycle(self.manager())
        self.assertEqual(len(arcade.read_json(self.state)), 4)
        self.assertTrue(any('cleanup pending' in report for _, report in self.reports))
        self.remove_hub('1-1.1.2')
        self.hub('1-1.2', '12')
        self.cycle(self.manager())
        self.assertEqual(arcade.read_json(self.shares)['1-1.2.2']['devnum'], '12')
        self.assertEqual(arcade.read_json(self.state)['1-1.2.2'][0]['devnum'], '12')

    def test_ambiguous_hub_stops_existing_owned_exports(self):
        self.hub('1-1.2')
        manager = self.manager()
        self.cycle(manager)
        self.hub('1-1.3', '9')
        self.calls.clear()
        self.cycle(manager)
        self.assertEqual([call[0] for call in self.calls], ['unshare', 'unshare'])
        self.assertEqual(manager.owned, {})

    def test_replacement_at_old_port_is_never_unshared(self):
        self.hub('1-1.2')
        manager = self.manager()
        self.cycle(manager)
        self.remove_hub('1-1.2')
        self.device('1-1.2.2', '1234:5678', '50')
        self.hub('1-1.3', '9')
        self.calls.clear()
        self.cycle(manager)
        self.assertNotIn(('unshare', '1-1.2.2'), self.calls)
        self.assertIn('1-1.2.2', manager.owned)
        self.assertIn(('share', '1-1.3.2', '--expected', '0079:0006', '--allow-replug'), self.calls)

    def test_unrelated_manual_export_is_not_adopted_or_released(self):
        self.hub('1-1.2')
        before = arcade.fingerprint(self.sysfs / '1-1.2.2')
        self.shares.write_text(json.dumps({'1-1.2.2': before, '1-1.4': before}))
        manager = self.manager()
        self.cycle(manager)
        self.assertFalse(any(call[1] in ('1-1.2.2', '1-1.4') for call in self.calls))
        self.assertNotIn('1-1.2.2', manager.owned)
        self.assertNotIn('1-1.4', manager.owned)

    def test_changed_share_record_is_not_released(self):
        self.hub('1-1.2')
        manager = self.manager()
        self.cycle(manager)
        shares = arcade.read_json(self.shares)
        shares['1-1.2.2']['devnum'] = '99'
        self.shares.write_text(json.dumps(shares))
        self.remove_hub('1-1.2')
        self.calls.clear()
        self.cycle(manager)
        self.assertNotIn(('unshare', '1-1.2.2'), self.calls)
        self.assertIn('1-1.2.2', manager.owned)

    def test_interrupted_share_recovers_on_restart_and_same_port_replug(self):
        self.hub('1-1.2')
        self.fail_after_record = True
        self.cycle(self.manager())
        self.assertEqual(len(arcade.read_json(self.state)), 2)
        self.fail_after_record = False
        self.cycle(self.manager())
        self.remove_hub('1-1.2')
        self.hub('1-1.2', '20')
        self.cycle(self.manager())
        self.assertEqual(arcade.read_json(self.shares)['1-1.2.2']['devnum'], '20')

    def test_invalid_receipt_is_rejected(self):
        for state in [{'../bad': [{}]}, {'1-1.2.2': []}, {'1-1.2.2': [{'devnum': '5'}]}]:
            self.state.write_text(json.dumps(state))
            with self.assertRaises(ValueError):
                self.manager()


if __name__ == '__main__':
    unittest.main()
