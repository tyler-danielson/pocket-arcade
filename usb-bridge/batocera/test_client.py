import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

spec = importlib.util.spec_from_file_location('client', Path(__file__).with_name('client.py'))
client = importlib.util.module_from_spec(spec)
spec.loader.exec_module(client)


class OwnershipTests(unittest.TestCase):
    def setUp(self):
        self.config = {'host': '192.0.2.10', 'port': 3240, 'devices': [
            {'busid': '1-1.1.2.2', 'vid_pid': '0079:0006'}]}

    def test_release_does_not_claim_another_host_or_device(self):
        port = dict(host='192.0.2.10', service=3240, busid='1-1.1.2.2')
        self.assertTrue(client.owned(port, self.config))
        for key, value in [('host', '192.0.2.99'), ('service', 3241), ('busid', '1-2')]:
            self.assertFalse(client.owned(dict(port, **{key: value}), self.config))

    def test_stale_record_on_free_port_is_not_an_attachment(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            sysfs, runtime = root / 'sys', root / 'run'
            (sysfs / 'vhci_hcd.0').mkdir(parents=True)
            runtime.mkdir()
            (runtime / 'port0').write_text('192.0.2.10 3240 1-1.1.2.2\n')
            status = sysfs / 'vhci_hcd.0/status'
            status.write_text('hub port sta spd dev sockfd local_busid\n'
                              'hs 0000 004 000 00000000 000000 0-0\n')
            self.assertEqual(client.read_ports(sysfs, runtime), [])
            status.write_text('hub port sta spd dev sockfd local_busid\n'
                              'hs 0000 006 001 00010006 000003 3-1\n')
            self.assertEqual(client.read_ports(sysfs, runtime)[0]['busid'], '1-1.1.2.2')
            (runtime / 'port0').unlink()
            self.assertEqual(client.read_ports(sysfs, runtime), [])

    def test_remote_identity_does_not_match_different_usb_product(self):
        text = ' - 192.0.2.10\n  1-1.1.2.2: USB joystick (0079:0006)\n' \
               '  1-1.1.2.3: Other device (1234:5678)\n'
        found = client.exports(text)
        self.assertEqual(found['1-1.1.2.2'], '0079:0006')
        self.assertNotEqual(found['1-1.1.2.3'], '0079:0006')

    def test_reject_duplicate_or_unsafe_busid(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'config.json'
            for busid in ['../1-1', '--remote=other', '1-1.1.2.2']:
                config = dict(self.config, devices=self.config['devices'] + [
                    {'busid': busid, 'vid_pid': '0079:0006'}])
                path.write_text(json.dumps(config))
                with self.assertRaises(ValueError):
                    client.load_config(path)


class DiscoveryTests(unittest.TestCase):
    def config(self, kind):
        return {'host': '192.0.2.10', 'port': 3240, 'hub': {'vid_pid': '05e3:0610'},
                'devices': [{'hub_port': '2', 'vid_pid': '0079:0006'}],
                'discovery': {'client': kind, 'user': 'arcade', 'identity_file': '/keys/id_dropbear',
                              'known_hosts_file': '/keys/.ssh/known_hosts'}}

    def test_dropbear_uses_isolated_home_and_native_strict_options(self):
        reply = dict(schema_version=1, hub=dict(vid_pid='05e3:0610', busid=None), devices=[])
        result = mock.Mock(returncode=0, stdout=json.dumps(reply), stderr='')
        with mock.patch.object(client.subprocess, 'run', return_value=result) as run:
            with mock.patch.dict(client.os.environ, {'SSH_AUTH_SOCK': '/agent', 'DROPBEAR_PASSWORD': 'secret'}):
                self.assertEqual(client.discover(self.config('dropbear')), [])
        command = run.call_args.args[0]
        kwargs = run.call_args.kwargs
        self.assertNotIn('-F', command)
        self.assertNotIn('-y', command)
        self.assertIn('StrictHostKeyChecking=yes', command)
        self.assertIn('BatchMode=yes', command)
        self.assertIn('PasswordAuthentication=no', command)
        self.assertEqual(command[-1], '/usr/bin/python3 /usr/local/libexec/usb-free-arcade-autoshare.py --resolve')
        self.assertEqual(kwargs['env']['HOME'], '/keys')
        self.assertNotIn('SSH_AUTH_SOCK', kwargs['env'])
        self.assertNotIn('DROPBEAR_PASSWORD', kwargs['env'])
        self.assertEqual(kwargs['stdin'], client.subprocess.DEVNULL)
        self.assertEqual(kwargs['timeout'], 8)

    def test_openssh_uses_only_configured_key_and_host_pin(self):
        result = mock.Mock(returncode=0, stdout=json.dumps(dict(schema_version=1, devices=[])), stderr='')
        with mock.patch.object(client.subprocess, 'run', return_value=result) as run:
            self.assertEqual(client.discover(self.config('openssh')), [])
        command = run.call_args.args[0]
        self.assertIn('-F', command)
        self.assertIn('GlobalKnownHostsFile=/dev/null', command)
        self.assertIn('UserKnownHostsFile=/keys/.ssh/known_hosts', command)
        self.assertIn('IdentitiesOnly=yes', command)

    def test_ssh_failure_never_falls_back_to_device_name_matching(self):
        result = mock.Mock(returncode=1, stdout='', stderr='host key mismatch')
        with mock.patch.object(client.subprocess, 'run', return_value=result):
            with self.assertRaisesRegex(RuntimeError, 'discovery unavailable'):
                client.discover(self.config('dropbear'))


class HubTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.receipt = Path(self.temp.name) / 'selection.json'
        self.config = {'host': '192.0.2.10', 'port': 3240, 'hub': {'vid_pid': '05e3:0610'},
                       'discovery': {'user': 'arcade', 'identity_file': '/keys/id_ed25519',
                                     'known_hosts_file': '/keys/known_hosts'},
                       'devices': [{'hub_port': '2', 'vid_pid': '0079:0006'},
                                   {'hub_port': '3', 'vid_pid': '0079:0006'}]}
        self.manifest = self.manifest_for('1-1.2')
        self.available = self.layout('1-1.2')
        self.ports = []
        self.identities = {}
        self.calls = []
        self.fail_attach = None
        client.STOP.clear()
        for name, value in [('read_ports', lambda: list(self.ports)),
                            ('local_identity', lambda busid: self.identities.get(busid)),
                            ('discover', lambda config: client.validate_selection(config, self.manifest)),
                            ('usbip', self.usbip)]:
            patcher = mock.patch.object(client, name, side_effect=value)
            patcher.start()
            self.addCleanup(patcher.stop)

    @staticmethod
    def layout(parent):
        return {parent + '.2': '0079:0006', parent + '.3': '0079:0006'}

    def manifest_for(self, parent):
        return dict(schema_version=1, hub=dict(vid_pid='05e3:0610', busid=parent),
                    devices=[dict(d, busid=parent + '.' + d['hub_port']) for d in self.config['devices']])

    def usbip(self, *args):
        self.calls.append(args)
        if args[0] == 'list':
            # The real server hides devices while imported by a client.
            imported = {p['busid'] for p in self.ports if p['state'] == 6}
            return '\n'.join('  ' + busid + ': encoder (' + vid + ')'
                             for busid, vid in self.available.items() if busid not in imported)
        if args[0] == 'detach':
            port = int(args[1].split('=', 1)[1])
            self.ports[:] = [p for p in self.ports if p['port'] != port]
            return ''
        if args[0] == 'attach':
            busid = args[2].split('=', 1)[1]
            if busid == self.fail_attach:
                raise RuntimeError('test attach failed')
            port = next(i for i in range(16) if not any(p['port'] == i for p in self.ports))
            local_busid = '3-' + str(port + 1)
            self.ports.append(dict(host=self.config['host'], service=3240, busid=busid,
                                   port=port, state=6, local_busid=local_busid))
            self.identities[local_busid] = self.available[busid]
            return ''
        raise AssertionError(args)

    def attach_calls(self):
        return [args[2].split('=', 1)[1] for args in self.calls if args[0] == 'attach']

    def test_config_accepts_portable_and_rejects_mixed_duplicate_or_unsafe(self):
        path = Path(self.temp.name) / 'config.json'
        path.write_text(json.dumps(self.config))
        self.assertEqual(client.load_config(path), self.config)
        for change in [{'hub_port': '../2'}, {'hub_port': '0'}, {'hub_port': '2.3'},
                       {'hub_port': 2}, {'hub_port': '3'}, {'busid': '1-1.2.2'}]:
            changed = json.loads(json.dumps(self.config))
            changed['devices'][0].update(change)
            path.write_text(json.dumps(changed))
            with self.assertRaises(ValueError):
                client.load_config(path)

    def test_any_parent_path_preserves_configured_socket_order(self):
        for parent in ('1-1.2', '1-1.1.2', '1-1.3', '1-1.1.3'):
            self.assertEqual([d['busid'] for d in client.validate_selection(self.config, self.manifest_for(parent))],
                             [parent + '.2', parent + '.3'])

    def test_invalid_authoritative_selection_is_rejected(self):
        for field, value in [('busid', '../1-1'), ('vid_pid', '1234:5678')]:
            invalid = self.manifest_for('1-1.2')
            invalid['hub'][field] = value
            with self.assertRaises(ValueError):
                client.validate_selection(self.config, invalid)
        for change in [{'busid': '1-1.3.2'}, {'vid_pid': '1234:5678'}, {'extra': True}]:
            invalid = self.manifest_for('1-1.2')
            invalid['devices'][0].update(change)
            with self.assertRaises(ValueError):
                client.validate_selection(self.config, invalid)
        for devices in [self.manifest['devices'][:1], list(reversed(self.manifest['devices']))]:
            with self.assertRaises(ValueError):
                client.validate_selection(self.config, dict(self.manifest, devices=devices))

    def test_connected_pair_survives_empty_busy_export_list_and_restart(self):
        instance = client.HubClient(self.config, self.receipt)
        self.assertTrue(instance.step().startswith('attached'))
        self.assertTrue(instance.step().startswith('connected'))
        restarted = client.HubClient(self.config, self.receipt)
        self.assertTrue(restarted.step().startswith('connected'))
        self.assertEqual(self.attach_calls(), ['1-1.2.2', '1-1.2.3'])
        client.release(client.effective_config(self.config, self.receipt))
        self.assertEqual(self.ports, [])

    def test_move_cleans_old_failed_ports_and_attaches_new_pair(self):
        instance = client.HubClient(self.config, self.receipt)
        instance.step()
        self.available = self.layout('1-1.1.2')
        self.manifest = self.manifest_for('1-1.1.2')
        for port in self.ports:
            port['state'] = 7
        instance.step()
        self.assertEqual([p['busid'] for p in self.ports], ['1-1.1.2.2', '1-1.1.2.3'])
        self.assertTrue(instance.step().startswith('connected'))
        self.assertEqual(self.attach_calls()[-2:], ['1-1.1.2.2', '1-1.1.2.3'])

    def test_partial_reconnect_releases_survivor_and_restores_socket_order(self):
        instance = client.HubClient(self.config, self.receipt)
        instance.step()
        instance.step()
        self.ports.pop(0)
        instance.step()
        self.assertEqual([(p['port'], p['busid']) for p in self.ports],
                         [(0, '1-1.2.2'), (1, '1-1.2.3')])
        self.assertEqual(self.attach_calls(), ['1-1.2.2', '1-1.2.3'] * 2)

    def test_ambiguity_releases_only_receipt_owned_pair(self):
        instance = client.HubClient(self.config, self.receipt)
        instance.step()
        other = dict(host='192.0.2.99', service=3240, busid='1-1.2.2', port=5,
                     state=6, local_busid='3-6')
        self.ports.append(other)
        self.available.update(self.layout('1-1.3'))
        self.manifest = dict(schema_version=1, hub=dict(vid_pid='05e3:0610', busid=None),
                             devices=[], reason='ambiguous hubs')
        instance.step()
        self.assertEqual(self.ports, [other])
        self.assertEqual(client.effective_config(self.config, self.receipt)['devices'], [])

    def test_unknown_imports_are_neither_adopted_nor_released(self):
        self.usbip('attach', '--remote=192.0.2.10', '--busid=1-1.2.2')
        self.usbip('attach', '--remote=192.0.2.10', '--busid=1-1.2.3')
        before = list(self.ports)
        self.calls.clear()
        with self.assertRaisesRegex(RuntimeError, 'already owned'):
            client.HubClient(self.config, self.receipt).step()
        self.assertEqual(self.ports, before)
        self.assertEqual([c for c in self.calls if c[0] != 'list'], [])

    def test_detach_failure_retains_old_receipt_and_prevents_new_attach(self):
        instance = client.HubClient(self.config, self.receipt)
        instance.step()
        self.available = self.layout('1-1.3')
        self.manifest = self.manifest_for('1-1.3')
        for port in self.ports:
            port['state'] = 7
        with mock.patch.object(client, 'release', side_effect=RuntimeError('busy')):
            with self.assertRaises(RuntimeError):
                instance.step()
        self.assertEqual([d['busid'] for d in client.effective_config(self.config, self.receipt)['devices']],
                         ['1-1.2.2', '1-1.2.3'])
        self.assertEqual(len(self.attach_calls()), 2)

    def test_half_attach_failure_is_cleaned_before_retry(self):
        instance = client.HubClient(self.config, self.receipt)
        self.fail_attach = '1-1.2.3'
        with self.assertRaises(RuntimeError):
            instance.step()
        self.assertEqual(self.ports, [])
        self.fail_attach = None
        instance.step()
        self.assertEqual([(p['port'], p['busid']) for p in self.ports],
                         [(0, '1-1.2.2'), (1, '1-1.2.3')])

    def test_delayed_kernel_detach_keeps_receipt_until_ports_disappear(self):
        instance = client.HubClient(self.config, self.receipt)
        instance.step()
        self.available = self.layout('1-1.3')
        self.manifest = self.manifest_for('1-1.3')
        for port in self.ports:
            port['state'] = 7
        with mock.patch.object(client, 'release'):
            with self.assertRaisesRegex(RuntimeError, 'old controller imports'):
                instance.step()
        self.assertEqual([d['busid'] for d in client.effective_config(self.config, self.receipt)['devices']],
                         ['1-1.2.2', '1-1.2.3'])
        self.assertEqual(len(self.attach_calls()), 2)
        self.ports.clear()
        instance.step()
        self.assertEqual(self.attach_calls()[-2:], ['1-1.3.2', '1-1.3.3'])

    def test_receipt_does_not_cross_configurations(self):
        instance = client.HubClient(self.config, self.receipt)
        instance.step()
        changed = dict(self.config, host='192.0.2.99')
        with self.assertRaises(ValueError):
            client.effective_config(changed, self.receipt)

    def test_pending_enumeration_is_not_mistaken_for_missing_hub(self):
        instance = client.HubClient(self.config, self.receipt)
        instance.step()
        for port in self.ports:
            port['state'] = 6
            self.identities.pop(port['local_busid'])
        self.available = {}
        self.assertIn('enumeration', instance.step())
        self.assertEqual(len(self.ports), 2)
        with mock.patch.object(client.time, 'monotonic', return_value=instance.pending_since + 30):
            instance.step()
        self.assertEqual(self.ports, [])

    def test_manual_matching_pair_is_ignored_when_pi_selects_another_hub(self):
        self.available.update(self.layout('1-1.3'))
        instance = client.HubClient(self.config, self.receipt)
        instance.step()
        self.assertEqual(self.attach_calls(), ['1-1.2.2', '1-1.2.3'])

    def test_discovery_failure_does_not_drop_healthy_existing_pair(self):
        instance = client.HubClient(self.config, self.receipt)
        instance.step()
        before = list(self.ports)
        with mock.patch.object(client, 'discover', side_effect=RuntimeError('SSH unavailable')):
            with self.assertRaises(RuntimeError):
                instance.step()
        self.assertEqual(self.ports, before)
        self.assertTrue(instance.step().startswith('connected'))

    def test_reject_missing_or_unpinned_ssh_config(self):
        path = Path(self.temp.name) / 'config.json'
        for discovery in ({}, {'user': 'arcade', 'identity_file': 'relative',
                              'known_hosts_file': '/keys/hosts'},
                          {'client': 'dropbear', 'user': 'arcade', 'identity_file': '/keys/id_dropbear',
                           'known_hosts_file': '/keys/hosts'}):
            path.write_text(json.dumps(dict(self.config, discovery=discovery)))
            with self.assertRaises(ValueError):
                client.load_config(path)


if __name__ == '__main__':
    unittest.main()
