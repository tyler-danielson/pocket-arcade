"""Locked projections own their visual assets and restore screensaver settings."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arcaccess.views import Views, LOCKSCREEN, MARKER


class LockedThemeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.es = self.root/'emulationstation'
        self.es.mkdir()
        self.roms = self.root/'roms'
        self.roms.mkdir()
        self.rom = self.roms/'game.zip'
        self.rom.write_bytes(b'unchanged original ROM')
        self.original_theme = self.roms/'theme.xml'
        self.original_theme.write_text('<theme><formatVersion>7</formatVersion></theme>')
        self.gamelist = self.roms/'gamelist.xml'
        self.gamelist.write_text('<gameList><game><path>./game.zip</path><name>Original game</name></game></gameList>')
        self.settings_path = self.es/'es_settings.cfg'
        self.settings_path.write_text('<config><string name="ThemeSet" value="owners-theme"/>'
                                      '<string name="ScreenSaverBehavior" value="slideshow"/>'
                                      '<int name="ScreenSaverTime" value="45000"/>'
                                      '<bool name="ShowHelpPrompts" value="true"/></config>')
        self.base = self.root/'es_systems.cfg'
        root = ET.Element('systemList')
        system = ET.SubElement(root, 'system')
        for name, value in {'name': 'snes', 'fullname': 'SNES', 'path': str(self.roms),
                            'command': 'emulatorlauncher -system snes -rom %ROM%', 'extension': '.zip', 'theme': 'snes'}.items():
            ET.SubElement(system, name).text = value
        ET.ElementTree(root).write(self.base)
        self.view = Views(self.root/'access', self.es, self.base)
        self.view.games = {'testgame': {'id': 'testgame', 'system': 'snes', 'name': 'Original game',
                                      'path': str(self.rom), 'metadata': '<game><path>./game.zip</path><name>Original game</name></game>'}}
        self.view.manifest = {'configs': {}, 'settings': self.settings_path.read_text(), 'batocera': ''}
        self.before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in (self.rom, self.original_theme, self.gamelist, self.base)}

    def setting(self, name):
        return next((child.get('value') for child in ET.parse(self.settings_path).getroot()
                     if child.get('name') == name), None)

    def assert_originals_unchanged(self):
        self.assertEqual(self.before, {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in self.before})

    def install(self, folder, admin=False, login_destination='all_games'):
        with patch.object(self.view, 'backup'), patch.object(self.view, 'retroarch_restrictions'):
            self.view.install_view(folder, admin, login_destination)

    def test_locked_projection_contains_local_art_and_both_menu_views(self):
        folder = self.view.prepare([], 'Locked')
        status = folder/'arcade_access'
        self.assertEqual((status/'arcade-night.svg').read_bytes(), (LOCKSCREEN/'arcade-night.svg').read_bytes())
        self.assertEqual((status/'theme.xml').read_bytes(), (LOCKSCREEN/'theme.xml').read_bytes())
        theme = ET.parse(status/'theme.xml').getroot()
        view_names = {name.strip() for v in theme.findall('view') for name in v.get('name', '').split(',')}
        self.assertTrue({'system', 'basic', 'detailed', 'grid', 'video', 'gamecarousel'} <= view_names)
        self.assertEqual(theme.get('defaultView'), 'basic')
        self.assertIn('Enter your PIN on the touchscreen to play.', [x.text for x in theme.iter('text')])
        self.assertEqual({x.text for x in theme.iter('path')}, {'./arcade-night.svg'})
        self.assertTrue((status/'status.access').is_file())
        self.assertFalse((folder/'snes').exists())
        self.assert_originals_unchanged()

    def test_repeated_lock_preserves_original_screensaver_timeout(self):
        self.view.settings(False, locked=True)
        self.assertEqual(self.setting('ScreenSaverTime'), '0')
        self.assertEqual(self.setting('ThemeSet'), 'owners-theme')
        self.assertEqual(self.setting('ScreenSaverBehavior'), 'slideshow')
        self.assertEqual(self.setting('ShowHelpPrompts'), 'true')
        self.view.settings(False, locked=True)
        self.view.settings(False, locked=False)
        self.assertEqual(self.setting('ScreenSaverTime'), '45000')
        self.assertNotIn('lock_screen_settings', self.view.manifest)
        self.assertNotIn('lock_screen_settings', json.loads(self.view.manifest_path.read_text()))

    def test_absent_default_timeout_is_restored_as_absent(self):
        self.settings_path.write_text('<config><string name="ThemeSet" value="owners-theme"/></config>')
        self.view.settings(False, locked=True)
        self.assertEqual(self.setting('ScreenSaverTime'), '0')
        self.view.settings(True)
        self.assertIsNone(self.setting('ScreenSaverTime'))
        self.assertEqual(self.setting('ThemeSet'), 'owners-theme')

    def test_next_lock_captures_owner_changes_made_while_unlocked(self):
        self.view.settings(False, locked=True)
        self.view.settings(True)
        tree = ET.parse(self.settings_path)
        next(x for x in tree.getroot() if x.get('name') == 'ScreenSaverTime').set('value', '120000')
        tree.write(self.settings_path)
        self.view.settings(False, locked=True)
        self.view.settings(False)
        self.assertEqual(self.setting('ScreenSaverTime'), '120000')

    def test_startup_collection_changes_are_scoped_and_disable_restores_exact_values(self):
        original = ('<config><string name="ThemeSet" value="owners-theme"/>'
                    '<string name="CollectionSystemsAuto" value="favorites,recent"/>'
                    '<string name="CollectionSystemsCustom" value="hand-picked"/>'
                    '<string name="StartupSystem" value="snes"/>'
                    '<bool name="StartupOnGameList" value="false"/>'
                    '<string name="LastSystem" value="megadrive"/>'
                    '<bool name="MoveCarousel" value="false"/>'
                    '<string name="GamelistViewStyle" value="detailed"/></config>')
        self.settings_path.write_text(original)
        self.view.manifest['settings'] = original
        self.view.settings(False, locked=True)
        self.assertEqual(self.setting('CollectionSystemsAuto'), '')
        self.assertEqual(self.setting('StartupSystem'), 'arcade_access')
        self.assertEqual(self.setting('StartupOnGameList'), 'true')
        self.view.settings(False)
        self.assertEqual(self.setting('CollectionSystemsAuto'), 'all')
        self.assertEqual(self.setting('CollectionSystemsCustom'), '')
        self.assertEqual(self.setting('StartupSystem'), 'all')
        self.assertEqual(self.setting('StartupOnGameList'), 'true')
        self.assertEqual(self.setting('LastSystem'), 'all')
        for name, value in [('ThemeSet', 'owners-theme'), ('MoveCarousel', 'false'), ('GamelistViewStyle', 'detailed')]:
            self.assertEqual(self.setting(name), value)
        with patch.object(self.view, 'retroarch_restrictions'):
            self.view.restore()
        for node in ET.fromstring(original):
            self.assertEqual(self.setting(node.get('name')), node.get('value'))

    def test_disable_removes_startup_on_gamelist_if_owner_used_default(self):
        self.assertIsNone(self.setting('StartupOnGameList'))
        self.view.settings(False)
        self.assertEqual(self.setting('StartupOnGameList'), 'true')
        with patch.object(self.view, 'retroarch_restrictions'):
            self.view.restore()
        self.assertIsNone(self.setting('StartupOnGameList'))

    def test_systems_destination_uses_real_system_carousel_and_restores_on_disable(self):
        self.view.settings(False, login_destination='systems', first_system='snes')
        self.assertEqual(self.setting('StartupSystem'), 'snes')
        self.assertEqual(self.setting('LastSystem'), 'snes')
        self.assertEqual(self.setting('StartupOnGameList'), 'false')
        self.assertEqual(self.setting('CollectionSystemsAuto'), 'all')
        self.assertEqual(self.setting('ThemeSet'), 'owners-theme')
        self.assertEqual(self.setting('ScreenSaverTime'), '45000')
        with patch.object(self.view, 'retroarch_restrictions'):
            self.view.restore()
        self.assertIsNone(self.setting('StartupSystem'))
        self.assertIsNone(self.setting('StartupOnGameList'))
        self.assertIsNone(self.setting('CollectionSystemsAuto'))
        self.assertEqual(self.setting('ThemeSet'), 'owners-theme')

    def test_locked_destination_is_identical_for_both_preferences(self):
        all_games = self.view.prepare([], 'Locked', 'all_games')
        systems = self.view.prepare([], 'Locked', 'systems')
        self.assertEqual(all_games, systems)
        self.view.settings(False, locked=True, login_destination='systems')
        self.assertEqual(self.setting('StartupSystem'), 'arcade_access')
        self.assertEqual(self.setting('StartupOnGameList'), 'true')
        self.assertEqual(self.setting('CollectionSystemsAuto'), '')
        self.assertEqual(self.setting('ScreenSaverTime'), '0')

    def test_invalid_destination_or_missing_system_rejected_before_settings_change(self):
        before = self.settings_path.read_bytes()
        for destination, first_system in [('bad', 'snes'), ('systems', None), ('systems', 'arcade_access'), ('systems', 'steam')]:
            with self.subTest(destination=destination, first_system=first_system), self.assertRaises(ValueError):
                self.view.settings(False, login_destination=destination, first_system=first_system)
        self.assertEqual(self.settings_path.read_bytes(), before)
        with self.assertRaises(ValueError):
            self.view.prepare([], 'Locked', 'bad')

    @unittest.skipIf(sys.platform == 'win32', 'Actual projection symlinks are tested on Linux')
    def test_systems_startup_selects_first_projected_system_and_preserves_launchers(self):
        # An earlier-sorting installed system without allowed games cannot become startup.
        disallowed = ET.fromstring('<system><name>amiga</name><fullname>Amiga</fullname>'
                                  '<path>/missing/roms/amiga</path><command>emulatorlauncher -rom %ROM%</command></system>')
        self.view.systems['amiga'] = disallowed
        folder = self.view.prepare(['testgame'], 'Ready', 'systems')
        self.install(folder, login_destination='systems')
        self.assertEqual(self.setting('StartupSystem'), 'snes')
        self.assertEqual(self.setting('StartupOnGameList'), 'false')
        self.assertFalse((self.view.root/'active'/'amiga').exists())
        self.assertEqual((self.view.root/'active'/'snes'/'testgame.zip').resolve(), self.rom)
        self.assertFalse((self.view.root/'active'/'arcade_access'/'theme.xml').exists())
        overlay = ET.parse(self.es/MARKER).getroot()
        game = next(s for s in overlay.findall('system') if s.findtext('name') == 'snes')
        self.assertIn('gate.py --system-key snes', game.findtext('command'))
        self.assertEqual(self.setting('ThemeSet'), 'owners-theme')
        self.assert_originals_unchanged()

    def test_restart_keeps_saved_timeout_and_disable_restores_it(self):
        self.view.settings(False, locked=True)
        restarted = Views(self.view.root, self.es, self.base)
        restarted.settings(False, locked=True)
        with patch.object(restarted, 'retroarch_restrictions'):
            restarted.restore()
        self.assertEqual(self.setting('ScreenSaverTime'), '45000')
        self.assertEqual(self.setting('ThemeSet'), 'owners-theme')
        self.assertEqual(self.setting('ScreenSaverBehavior'), 'slideshow')
        self.assertNotIn('lock_screen_settings', restarted.manifest)

    def test_failed_xml_write_keeps_original_for_recovery(self):
        with patch.object(self.view, 'write_xml', side_effect=OSError('simulated disk failure')):
            with self.assertRaises(OSError):
                self.view.settings(False, locked=True)
        saved = json.loads(self.view.manifest_path.read_text())['lock_screen_settings']
        self.assertEqual(ET.fromstring(saved[0]).get('value'), '45000')
        self.assertEqual(self.setting('ScreenSaverTime'), '45000')
        self.view.settings(False, locked=True)
        with patch.object(self.view, 'write_xml', side_effect=OSError('simulated disk failure')):
            with self.assertRaises(OSError):
                self.view.settings(True)
        self.assertIn('lock_screen_settings', json.loads(self.view.manifest_path.read_text()))

    @unittest.skipIf(sys.platform == 'win32', 'Actual projection symlinks are tested on Linux')
    def test_lock_unlock_and_disable_keep_theme_scope_launch_guards_and_original_files(self):
        locked = self.view.prepare([], 'Locked')
        unlocked = self.view.prepare(['testgame'], 'Ready to play')
        self.assertNotEqual(locked, unlocked)
        self.assertFalse((unlocked/'arcade_access'/'theme.xml').exists())
        self.assertFalse((unlocked/'arcade_access'/'arcade-night.svg').exists())
        self.assertEqual((unlocked/'snes'/'testgame.zip').resolve(), self.rom)
        self.install(locked)
        self.assertEqual((self.view.root/'active').resolve(), locked)
        self.assertEqual(self.setting('ScreenSaverTime'), '0')
        overlay = ET.parse(self.es/MARKER).getroot()
        status = next(s for s in overlay.findall('system') if s.findtext('name') == 'arcade_access')
        self.assertEqual(status.findtext('command'), '/bin/false')
        # EmulationStation omits ignored platforms from its automatic All Games collection.
        self.assertEqual(status.findtext('platform'), 'ignore')
        game = next(s for s in overlay.findall('system') if s.findtext('name') == 'snes')
        self.assertIn('gate.py', game.findtext('command'))
        self.install(unlocked, admin=True)
        self.assertEqual((self.view.root/'active').resolve(), unlocked)
        self.assertFalse((self.view.root/'active'/'arcade_access'/'theme.xml').exists())
        self.assertEqual(self.setting('ScreenSaverTime'), '45000')
        self.assertEqual(self.setting('ThemeSet'), 'owners-theme')
        self.assertEqual(self.setting('CollectionSystemsAuto'), 'all')
        self.assertEqual(self.setting('StartupSystem'), 'all')
        self.assertEqual(self.setting('StartupOnGameList'), 'true')
        self.install(locked)
        with patch.object(self.view, 'retroarch_restrictions'):
            self.view.restore()
        self.assertFalse((self.es/MARKER).exists())
        self.assertEqual(self.setting('ScreenSaverTime'), '45000')
        self.assert_originals_unchanged()

    @unittest.skipIf(sys.platform == 'win32', 'Actual projection symlinks are tested on Linux')
    def test_locked_boot_includes_visual_without_losing_original_timeout(self):
        (self.view.root/'config.json').write_text('{"enabled": true}')
        with patch.object(self.view, 'backup'), patch.object(self.view, 'retroarch_restrictions'):
            self.view.boot_locked()
        self.assertTrue((self.view.root/'active'/'arcade_access'/'theme.xml').is_file())
        self.assertEqual(self.setting('ScreenSaverTime'), '0')
        saved = self.view.manifest['lock_screen_settings']
        self.assertEqual(ET.fromstring(saved[0]).get('value'), '45000')
        self.assert_originals_unchanged()


if __name__ == '__main__':
    unittest.main()
