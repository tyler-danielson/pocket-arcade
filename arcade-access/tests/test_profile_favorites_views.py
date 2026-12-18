"""Profile menu ownership, outgoing captures, and reversible ES preferences."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arcaccess.favorites import projected_filename
from arcaccess.views import Views, MARKER


class FavoriteViewsFixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.es = self.root / 'es'
        self.es.mkdir()
        self.roms = self.root / 'roms'
        self.roms.mkdir()
        self.settings_path = self.es / 'es_settings.cfg'
        self.settings_path.write_text('<config><string name="ThemeSet" value="owner-theme"/>'
                                      '<bool name="SaveGamelistsOnExit" value="false"/></config>')
        self.base = self.root / 'systems.cfg'
        systems = ET.Element('systemList')
        system = ET.SubElement(systems, 'system')
        for tag, value in {'name': 'snes', 'fullname': 'SNES', 'path': str(self.roms),
                           'extension': '.zip', 'command': 'emulatorlauncher -system snes -rom %ROM%'}.items():
            ET.SubElement(system, tag).text = value
        ET.ElementTree(systems).write(self.base)
        self.first, self.second = 'a' * 32, 'b' * 32
        self.games = {}
        originals = ET.Element('gameList')
        for gid, name, favorite in [(self.first, 'First', True), (self.second, 'Second', False)]:
            rom = self.roms / (name + '.zip')
            rom.write_bytes(b'unchanged game')
            entry = ET.SubElement(originals, 'game')
            for tag, value in {'path': './' + rom.name, 'name': name,
                               'favorite': str(favorite).lower(), 'image': './images/' + name + '.png'}.items():
                ET.SubElement(entry, tag).text = value
            self.games[gid] = {'id': gid, 'system': 'snes', 'path': str(rom), 'name': name,
                               'metadata': ET.tostring(entry, encoding='unicode')}
        ET.ElementTree(originals).write(self.roms / 'gamelist.xml')
        self.view = Views(self.root / 'access', self.es, self.base)
        self.view.games = self.games
        self.view.manifest = {'configs': {}, 'settings': self.settings_path.read_text(), 'batocera': ''}
        self.before = {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in self.roms.iterdir()}

    def setting_nodes(self, name):
        return [ET.tostring(child, encoding='unicode') for child in ET.parse(self.settings_path).getroot()
                if child.get('name') == name]

    def setting(self, name):
        return next((child.get('value') for child in ET.parse(self.settings_path).getroot()
                     if child.get('name') == name), None)

    def originals_unchanged(self):
        self.assertEqual(self.before, {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in self.before})

    def activate(self, folder):
        active = self.view.root / 'active'
        if active.is_symlink():
            active.unlink()
        active.symlink_to(folder, target_is_directory=True)

    def flags(self, folder):
        return {entry.findtext('name'): entry.findtext('favorite')
                for entry in ET.parse(folder / 'snes' / 'gamelist.xml').getroot().findall('game')}

    def toggle(self, folder, name, value):
        path = folder / 'snes' / 'gamelist.xml'
        tree = ET.parse(path)
        entry = next(item for item in tree.getroot().findall('game') if item.findtext('name') == name)
        entry.find('favorite').text = str(value).lower()
        tree.write(path)


class FavoriteProjectionTests(FavoriteViewsFixture):
    @unittest.skipIf(sys.platform == 'win32', 'Actual owned projection symlinks are tested on Linux')
    def test_admin_seed_kid_isolation_and_ownerless_projection(self):
        admin = self.view.prepare(list(self.games), 'Admin', favorite_profile='admin')
        kid = self.view.prepare(list(self.games), 'Kid', favorite_profile='kid')
        direct = self.view.prepare(list(self.games), 'Direct game')
        self.assertEqual(len({admin, kid, direct}), 3)
        self.assertEqual(self.flags(admin), {'First': 'true', 'Second': 'false'})
        self.assertEqual(self.flags(kid), {'First': 'false', 'Second': 'false'})
        self.assertEqual(self.flags(direct), {'First': 'false', 'Second': 'false'})
        for profile, folder in [('admin', admin), ('kid', kid), (None, direct)]:
            for gid, game in self.games.items():
                filename = projected_filename(gid, '.zip', profile)
                self.assertEqual((folder / 'snes' / filename).resolve(), Path(game['path']))
        self.assertNotEqual(projected_filename(self.first, '.zip', 'admin'), projected_filename(self.first, '.zip', 'kid'))
        self.originals_unchanged()

    @unittest.skipIf(sys.platform == 'win32', 'Actual owned projection symlinks are tested on Linux')
    def test_native_changes_survive_rebuild_and_do_not_leak_or_expand_allowlist(self):
        kid = self.view.prepare(list(self.games), 'Kid', favorite_profile='kid')
        self.activate(kid)
        self.toggle(kid, 'Second', True)
        self.view.favorites.capture_active()
        rebuilt = self.view.prepare(list(self.games), 'Kid', favorite_profile='kid')
        self.assertEqual(self.flags(rebuilt), {'First': 'false', 'Second': 'true'})
        admin = self.view.prepare(list(self.games), 'Admin', favorite_profile='admin')
        self.assertEqual(self.flags(admin), {'First': 'true', 'Second': 'false'})
        reduced = self.view.prepare([self.first], 'Kid', favorite_profile='kid')
        self.assertEqual(self.flags(reduced), {'First': 'false'})
        self.assertIn(self.second, self.view.favorites.selected('kid', self.games))
        self.assertFalse((reduced / 'snes' / projected_filename(self.second, '.zip', 'kid')).exists())
        self.originals_unchanged()

    @unittest.skipIf(sys.platform == 'win32', 'Actual owned projection symlinks are tested on Linux')
    def test_duplicate_original_favorite_tags_are_replaced_with_one_owned_value(self):
        entry = ET.fromstring(self.games[self.first]['metadata'])
        ET.SubElement(entry, 'favorite').text = 'true'
        self.games[self.first]['metadata'] = ET.tostring(entry, encoding='unicode')
        folder = self.view.prepare([self.first], 'Kid', favorite_profile='kid')
        projected = ET.parse(folder / 'snes' / 'gamelist.xml').find('game')
        self.assertEqual([child.text for child in projected.findall('favorite')], ['false'])
        self.assertEqual(projected.findtext('image'), str(self.roms / 'images' / 'First.png'))
        self.originals_unchanged()

    @unittest.skipIf(sys.platform == 'win32', 'Actual owned projection symlinks are tested on Linux')
    def test_owned_install_keeps_guarded_launchers_and_favorites_collection(self):
        folder = self.view.prepare([self.first], 'Kid', favorite_profile='kid')
        with patch.object(self.view, 'backup'), patch.object(self.view, 'retroarch_restrictions'):
            self.view.install_view(folder, favorite_profile='kid')
        self.assertEqual(self.setting('CollectionSystemsAuto'), 'all,favorites')
        self.assertEqual(self.setting('SaveGamelistsOnExit'), 'true')
        self.assertEqual(self.setting('StartupSystem'), 'all')
        projected = ET.parse(self.es / MARKER).getroot()
        system = next(item for item in projected if item.findtext('name') == 'snes')
        self.assertIn('gate.py --system-key snes', system.findtext('command'))
        self.assertEqual(Path(system.findtext('path')), self.view.root / 'active' / 'snes')
        self.originals_unchanged()

    @unittest.skipIf(sys.platform == 'win32', 'Actual owned projection symlinks are tested on Linux')
    def test_boot_locks_after_failed_capture_and_keeps_outgoing_data_for_retry(self):
        folder = self.view.prepare(list(self.games), 'Kid', favorite_profile='kid')
        self.activate(folder)
        xml = folder / 'snes' / 'gamelist.xml'
        original = xml.read_bytes()
        xml.write_bytes(b'<broken')
        (self.view.root / 'config.json').write_text('{"enabled": true}')
        with patch.object(self.view, 'backup'), patch.object(self.view, 'retroarch_restrictions'), self.assertLogs(level='WARNING'):
            self.view.boot_locked()
        self.assertNotEqual((self.view.root / 'active').resolve(), folder)
        self.assertTrue((self.view.root / 'active' / 'arcade_access' / 'theme.xml').is_file())
        self.assertEqual(xml.read_bytes(), b'<broken')
        pending = json.loads((self.view.root / 'favorites-pending.json').read_text())
        self.assertIn(folder.relative_to(self.view.root).as_posix(), pending['folders'])
        xml.write_bytes(original)
        self.toggle(folder, 'Second', True)
        self.view.favorites.capture_active()
        self.assertIn(self.second, self.view.favorites.selected('kid', self.games))
        self.assertEqual(json.loads((self.view.root / 'favorites-pending.json').read_text())['folders'], [])
        self.originals_unchanged()


class FavoriteSettingTests(FavoriteViewsFixture):
    def test_collections_are_scoped_to_owned_profiles_only(self):
        self.view.settings(False, favorite_profile='kid')
        self.assertEqual(self.setting('CollectionSystemsAuto'), 'all,favorites')
        self.view.settings(True, login_destination='systems', first_system='snes', favorite_profile='admin')
        self.assertEqual(self.setting('CollectionSystemsAuto'), 'all,favorites')
        self.assertEqual(self.setting('StartupSystem'), 'snes')
        self.view.settings(False)
        self.assertEqual(self.setting('CollectionSystemsAuto'), 'all')
        self.view.settings(False, locked=True)
        self.assertEqual(self.setting('CollectionSystemsAuto'), '')
        self.assertEqual(self.setting('SaveGamelistsOnExit'), 'true')

    def test_save_on_exit_restores_actual_first_change_value_not_stale_baseline(self):
        for original in ('', '<bool name="SaveGamelistsOnExit" value="true"/>',
                         '<bool name="SaveGamelistsOnExit" value="false" custom="keep"/>'):
            with self.subTest(original=original):
                self.view.manifest = {'configs': {}, 'settings': '<config/>', 'batocera': ''}
                self.settings_path.write_text('<config><string name="ThemeSet" value="owner-theme"/>' + original + '</config>')
                before = self.setting_nodes('SaveGamelistsOnExit')
                self.view.settings(False, favorite_profile='kid')
                self.view.settings(False, locked=True)
                self.view.settings(True, favorite_profile='admin')
                self.assertEqual(self.setting('SaveGamelistsOnExit'), 'true')
                restarted = Views(self.view.root, self.es, self.base)
                with patch.object(restarted, 'retroarch_restrictions'):
                    restarted.restore()
                self.assertEqual(self.setting_nodes('SaveGamelistsOnExit'), before)
                self.assertEqual(self.setting('ThemeSet'), 'owner-theme')
                self.assertNotIn('favorites_settings', restarted.manifest)

    def test_disable_failure_retains_saved_setting_until_successful_restore(self):
        before = self.setting_nodes('SaveGamelistsOnExit')
        self.view.settings(False, favorite_profile='kid')
        with patch.object(self.view, 'write_xml', side_effect=OSError('disk failure')):
            with self.assertRaises(OSError):
                self.view.restore()
        self.assertEqual(json.loads(self.view.manifest_path.read_text())['favorites_settings'], before)
        with patch.object(self.view, 'retroarch_restrictions'):
            self.view.restore()
        self.assertEqual(self.setting_nodes('SaveGamelistsOnExit'), before)

    def test_write_failure_preserves_first_change_setting_for_recovery(self):
        before = self.setting_nodes('SaveGamelistsOnExit')
        with patch.object(self.view, 'write_xml', side_effect=OSError('disk failure')):
            with self.assertRaises(OSError):
                self.view.settings(False, favorite_profile='kid')
        self.assertEqual(self.setting_nodes('SaveGamelistsOnExit'), before)
        self.assertEqual(json.loads(self.view.manifest_path.read_text())['favorites_settings'], before)


class FavoriteTransitionTests(FavoriteViewsFixture):
    def run_process(self, events, command, **kwargs):
        action = 'exit' if command[0] == 'pidof' else command[-1]
        events.append(action)
        return SimpleNamespace(returncode=1 if action == 'exit' else 0)

    def test_capture_happens_after_exit_before_prepare_and_install(self):
        events = []
        with patch('arcaccess.views.subprocess.run', side_effect=lambda cmd, **kw: self.run_process(events, cmd, **kw)), \
             patch.object(self.view.favorites, 'capture_active', side_effect=lambda: events.append('capture')), \
             patch.object(self.view, 'prepare', side_effect=lambda *args: events.append('prepare') or self.root / 'prepared') as prepare, \
             patch.object(self.view, 'install_view', side_effect=lambda *args: events.append('install')) as install:
            self.view.transition([self.first], False, True, favorite_profile='kid')
        self.assertEqual(events, ['suspend', 'exit', 'capture', 'prepare', 'install', 'resume'])
        self.assertEqual(prepare.call_args.args[-1], 'kid')
        self.assertEqual(install.call_args.args[-1], 'kid')

    def test_capture_failure_resumes_old_view_without_prepare_install_or_restore(self):
        events = []
        with patch('arcaccess.views.subprocess.run', side_effect=lambda cmd, **kw: self.run_process(events, cmd, **kw)), \
             patch.object(self.view.favorites, 'capture_active', side_effect=ValueError('Unreadable outgoing favorites')), \
             patch.object(self.view, 'prepare') as prepare, patch.object(self.view, 'install_view') as install, \
             patch.object(self.view, 'restore') as restore:
            with self.assertRaisesRegex(ValueError, 'Unreadable'):
                self.view.transition([self.first], False, True, favorite_profile='kid')
        self.assertEqual(events, ['suspend', 'exit', 'resume'])
        prepare.assert_not_called()
        install.assert_not_called()
        restore.assert_not_called()

    def test_prepare_failure_still_resumes_after_successful_capture(self):
        events = []
        with patch('arcaccess.views.subprocess.run', side_effect=lambda cmd, **kw: self.run_process(events, cmd, **kw)), \
             patch.object(self.view.favorites, 'capture_active', side_effect=lambda: events.append('capture')), \
             patch.object(self.view, 'prepare', side_effect=OSError('disk full')), patch.object(self.view, 'install_view') as install:
            with self.assertRaisesRegex(OSError, 'disk full'):
                self.view.transition([self.first], False, True, favorite_profile='kid')
        self.assertEqual(events, ['suspend', 'exit', 'capture', 'resume'])
        install.assert_not_called()

    def test_disable_captures_outgoing_profile_before_restoring_original_menu(self):
        events = []
        with patch('arcaccess.views.subprocess.run', side_effect=lambda cmd, **kw: self.run_process(events, cmd, **kw)), \
             patch.object(self.view.favorites, 'capture_active', side_effect=lambda: events.append('capture')), \
             patch.object(self.view, 'prepare') as prepare, \
             patch.object(self.view, 'restore', side_effect=lambda: events.append('restore')):
            self.view.transition([], False, False)
        self.assertEqual(events, ['suspend', 'exit', 'capture', 'restore', 'resume'])
        prepare.assert_not_called()

    def test_failed_suspend_never_captures_or_prepares(self):
        with patch('arcaccess.views.subprocess.run', side_effect=subprocess.CalledProcessError(1, 'suspend')) as run, \
             patch.object(self.view.favorites, 'capture_active') as capture, patch.object(self.view, 'prepare') as prepare:
            with self.assertRaises(subprocess.CalledProcessError):
                self.view.transition([self.first], False, True, favorite_profile='kid')
        run.assert_called_once()
        capture.assert_not_called()
        prepare.assert_not_called()

    def test_missing_exit_confirmation_never_captures_or_prepares(self):
        with patch('arcaccess.views.subprocess.run', return_value=SimpleNamespace(returncode=0)) as run, \
             patch('arcaccess.views.time.sleep'), patch.object(self.view.favorites, 'capture_active') as capture, \
             patch.object(self.view, 'prepare') as prepare:
            with self.assertRaisesRegex(ValueError, 'did not suspend'):
                self.view.transition([self.first], False, True, favorite_profile='kid')
        self.assertEqual(run.call_args.args[0][-1], 'resume')
        capture.assert_not_called()
        prepare.assert_not_called()

    def test_boot_captures_outgoing_profile_before_preparing_lock(self):
        (self.view.root / 'config.json').write_text('{"enabled": true}')
        events = []
        with patch.object(self.view.favorites, 'capture_active', side_effect=lambda: events.append('capture')), \
             patch.object(self.view, 'prepare', side_effect=lambda *args: events.append('prepare') or self.root / 'locked'), \
             patch.object(self.view, 'install_view', side_effect=lambda *args: events.append('install')):
            self.view.boot_locked()
        self.assertEqual(events, ['capture', 'prepare', 'install'])

    def test_boot_capture_failure_defers_data_but_still_installs_locked_view(self):
        (self.view.root / 'config.json').write_text('{"enabled": true}')
        events = []
        with patch.object(self.view.favorites, 'capture_active', side_effect=ValueError('corrupt outgoing XML')), \
             patch.object(self.view.favorites, 'defer_active', side_effect=lambda error: events.append('defer')), \
             patch.object(self.view, 'prepare', side_effect=lambda *args: events.append('prepare') or self.root / 'locked'), \
             patch.object(self.view, 'install_view', side_effect=lambda *args: events.append('install')), self.assertLogs(level='WARNING'):
            self.view.boot_locked()
        self.assertEqual(events, ['defer', 'prepare', 'install'])
        self.assertIn('corrupt outgoing XML', self.view.error)

    def test_boot_still_locks_if_pending_pointer_cannot_be_saved(self):
        (self.view.root / 'config.json').write_text('{"enabled": true}')
        with patch.object(self.view.favorites, 'capture_active', side_effect=ValueError('corrupt outgoing XML')), \
             patch.object(self.view.favorites, 'defer_active', side_effect=OSError('pending write failed')), \
             patch.object(self.view, 'prepare', return_value=self.root / 'locked'), \
             patch.object(self.view, 'install_view') as install, self.assertLogs(level='WARNING'):
            self.view.boot_locked()
        install.assert_called_once_with(self.root / 'locked', False)
        self.assertIn('pending write failed', self.view.error)


if __name__ == '__main__':
    unittest.main()
