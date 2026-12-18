"""Favorites survive native ES writes without crossing profile or ROM boundaries."""
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arcaccess.favorites import Favorites, MARKER, profile_owner, projected_filename


FIRST, SECOND, THIRD = 'a' * 32, 'b' * 32, 'c' * 32


class IdentityTests(unittest.TestCase):
    def test_profile_owner_uses_only_actual_profile_context(self):
        self.assertEqual(profile_owner({'kind': 'profile', 'target': 'kid', 'profile': 'admin'}), 'kid')
        self.assertIsNone(profile_owner({'kind': 'game', 'target': FIRST, 'profile': 'admin'}))
        self.assertIsNone(profile_owner(None))
        for value in ([], '', 3, {}, {'kind': 'other'}, {'kind': 'profile'},
                      {'kind': 'profile', 'target': '../admin'}, {'kind': 'profile', 'target': False}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                profile_owner(value)

    def test_scoped_filenames_are_stable_and_distinct(self):
        self.assertEqual(projected_filename('legacy', '.zip'), 'legacy.zip')
        kid = projected_filename(FIRST, '.zip', 'kid')
        admin = projected_filename(FIRST, '.zip', 'admin')
        self.assertNotEqual(kid, admin)
        self.assertEqual(kid, FIRST + '-' + hashlib.sha256(b'kid').hexdigest()[:16] + '.zip')
        for args in ((FIRST, '/../x', 'kid'), ('../x', '.zip', None), ('legacy', '.zip', 'kid'),
                     (FIRST, '.zip', '../admin'), (FIRST, '.zip', True)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                projected_filename(*args)


class FavoritesTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root, self.es = self.base / 'access', self.base / 'es'
        (self.root / 'views').mkdir(parents=True)
        self.es.mkdir()
        self.favorites = Favorites(self.root, self.es)
        self.active = None
        self.active_patch = patch.object(self.favorites, '_active_folder', side_effect=lambda: self.active)
        self.active_patch.start()
        self.addCleanup(self.active_patch.stop)
        self.games = {
            FIRST: {'metadata': '<game><favorite>true</favorite></game>'},
            SECOND: {'metadata': '<game><favorite>false</favorite></game>'},
            THIRD: {'metadata': ''},
        }
        self.original = self.base / 'original-gamelist.xml'
        self.original.write_text('<gameList><game><path>./original.zip</path><favorite>true</favorite></game></gameList>')
        self.original_bytes = self.original.read_bytes()

    def projection(self, profile='kid', games=(FIRST, SECOND), system='snes', name=None):
        folder = self.root / 'views' / (name or profile)
        folder.mkdir(exist_ok=True)
        chosen = self.favorites.selected(profile, self.games)
        records = [{'id': gid, 'system': system, 'file': projected_filename(gid, '.zip', profile)} for gid in games]
        self.xml(folder, records, {gid: gid in chosen for gid in games})
        self.favorites.record(folder, profile, records)
        self.active = folder
        return folder, records

    def xml(self, folder, records, values, omit=(), missing_tag=()):
        for system in {row['system'] for row in records}:
            tree = ET.Element('gameList')
            for row in records:
                if row['system'] != system or row['id'] in omit:
                    continue
                entry = ET.SubElement(tree, 'game')
                ET.SubElement(entry, 'path').text = './' + row['file']
                ET.SubElement(entry, 'name').text = row['id']
                if row['id'] not in missing_tag:
                    ET.SubElement(entry, 'favorite').text = 'true' if values.get(row['id']) else 'false'
            path = folder / system / 'gamelist.xml'
            path.parent.mkdir(exist_ok=True)
            ET.ElementTree(tree).write(path, encoding='utf-8', xml_declaration=True)
        return path

    def recovery(self, folder, row, favorite=True, newer=True, path=None, parent_size=None):
        metadata = json.loads((folder / MARKER).read_text())
        system = row['system']
        size = metadata['xml'][system]['size'] if parent_size is None else parent_size
        tree = ET.Element('gameList', parentHash=str(size))
        entry = ET.SubElement(tree, 'game')
        ET.SubElement(entry, 'path').text = path or './' + row['file']
        ET.SubElement(entry, 'favorite').text = 'true' if favorite else 'false'
        target = self.es / 'recovery' / system / (Path(row['file']).stem + '.xml')
        target.parent.mkdir(parents=True, exist_ok=True)
        ET.ElementTree(tree).write(target, encoding='utf-8', xml_declaration=True)
        xml = folder / system / 'gamelist.xml'
        stamp = xml.stat().st_mtime_ns if xml.exists() else 1_000_000_000
        stamp += 1_000_000_000 if newer else -1_000_000_000
        os.utime(target, ns=(max(stamp, 0), max(stamp, 0)))
        return target

    def state(self):
        return json.loads(self.favorites.path.read_text())

    def assert_original_unchanged(self):
        self.assertEqual(self.original.read_bytes(), self.original_bytes)

    def test_admin_seeds_once_from_originals_child_starts_empty(self):
        before = copy.deepcopy(self.games)
        self.assertEqual(self.favorites.selected('admin', self.games), {FIRST})
        self.assertEqual(self.favorites.selected('kid', self.games), set())
        self.games[SECOND]['metadata'] = '<game><favorite>true</favorite></game>'
        restarted = Favorites(self.root, self.es)
        self.assertEqual(restarted.selected('admin', self.games), {FIRST})
        self.assertEqual(restarted.selected('kid', self.games), set())
        self.assertEqual(self.favorites.selected('admin', {SECOND: self.games[SECOND]}), set())
        self.assertEqual(self.state()['profiles']['admin'], [FIRST])
        self.assertEqual(before[FIRST], self.games[FIRST])
        self.assert_original_unchanged()

    def test_identical_permissions_keep_separate_add_remove_and_restart(self):
        kid, kid_rows = self.projection()
        self.xml(kid, kid_rows, {SECOND: True})
        self.favorites.capture_active()
        admin, admin_rows = self.projection('admin')
        self.assertEqual(self.favorites.selected('admin', self.games), {FIRST})
        self.xml(admin, admin_rows, {}, missing_tag=(FIRST, SECOND))
        self.favorites.capture_active()
        restarted = Favorites(self.root, self.es)
        self.assertEqual(restarted.selected('kid', self.games), {SECOND})
        self.assertEqual(restarted.selected('admin', self.games), set())
        self.assertNotEqual(kid_rows[0]['file'], admin_rows[0]['file'])
        self.assert_original_unchanged()

    def test_missing_entries_and_entire_xml_preserve_existing_values(self):
        folder, rows = self.projection()
        self.xml(folder, rows, {FIRST: True, SECOND: True})
        self.favorites.capture_active()
        self.xml(folder, rows, {FIRST: False}, omit=(SECOND,))
        self.favorites.capture_active()
        self.assertEqual(self.favorites.selected('kid', self.games), {SECOND})
        (folder / 'snes' / 'gamelist.xml').unlink()
        self.favorites.capture_active()
        self.assertEqual(self.favorites.selected('kid', self.games), {SECOND})

    def test_out_of_scope_favorites_survive_permission_changes(self):
        folder, rows = self.projection()
        self.xml(folder, rows, {FIRST: True, SECOND: True})
        self.favorites.capture_active()
        smaller, small_rows = self.projection(games=(FIRST,), name='kid-smaller')
        self.xml(smaller, small_rows, {FIRST: False})
        self.favorites.capture_active()
        self.assertEqual(self.favorites.selected('kid', self.games), {SECOND})

    def test_recovery_overrides_stale_xml_and_is_not_reapplied_after_restart(self):
        folder, rows = self.projection()
        recovery = self.recovery(folder, rows[0], True)
        self.favorites.capture_active()
        self.assertEqual(self.favorites.selected('kid', self.games), {FIRST})
        self.assertFalse(recovery.exists())
        self.assertEqual(len(list((self.root / 'favorites-recovery').rglob('*.xml'))), 1)
        restarted = Favorites(self.root, self.es)
        with patch.object(restarted, '_active_folder', return_value=folder):
            restarted.capture_active()
        self.assertEqual(restarted.selected('kid', self.games), {FIRST})
        self.assert_original_unchanged()

    def test_newer_recovery_unfavorite_wins_and_missing_xml_is_supported(self):
        folder, rows = self.projection('admin')
        self.recovery(folder, rows[0], False)
        (folder / 'snes' / 'gamelist.xml').unlink()
        self.favorites.capture_active()
        self.assertEqual(self.favorites.selected('admin', self.games), set())

    def test_old_recovery_does_not_override_newer_clean_exit_xml(self):
        folder, rows = self.projection()
        self.xml(folder, rows, {FIRST: True})
        recovery = self.recovery(folder, rows[0], False, newer=False)
        self.favorites.capture_active()
        self.assertEqual(self.favorites.selected('kid', self.games), {FIRST})
        self.assertFalse(recovery.exists())

    def test_other_profiles_recovery_is_untouched(self):
        admin, admin_rows = self.projection('admin')
        foreign = self.recovery(admin, admin_rows[1], True)
        self.projection('kid')
        self.favorites.capture_active()
        self.assertTrue(foreign.exists())
        self.assertEqual(self.favorites.selected('kid', self.games), set())

    def test_invalid_owned_xml_does_not_partially_save_or_archive(self):
        folder, rows = self.projection()
        recovery = self.recovery(folder, rows[0])
        before = self.favorites.path.read_bytes()
        for content in ('<broken', '<gameList><game><path>../escape.zip</path></game></gameList>',
                        '<gameList><game><path>./' + rows[0]['file'] + '</path><favorite>maybe</favorite></game></gameList>'):
            with self.subTest(content=content[:30]):
                (folder / 'snes' / 'gamelist.xml').write_text(content)
                with self.assertRaises(ValueError):
                    self.favorites.capture_active()
                self.assertEqual(self.favorites.path.read_bytes(), before)
                self.assertTrue(recovery.exists())

    def test_wrong_recovery_path_or_parent_size_is_not_consumed(self):
        folder, rows = self.projection()
        for changes in ({'path': '../original.zip'}, {'path': './' + projected_filename(FIRST, '.zip', 'admin')},
                        {'parent_size': 12345678}):
            with self.subTest(changes=changes):
                recovery = self.recovery(folder, rows[0], **changes)
                before = self.favorites.path.read_bytes()
                with self.assertRaises(ValueError):
                    self.favorites.capture_active()
                self.assertEqual(self.favorites.path.read_bytes(), before)
                self.assertTrue(recovery.exists())

    def test_absolute_projected_recovery_path_is_accepted_without_following_roms(self):
        folder, rows = self.projection()
        path = (self.favorites.root / 'active' / 'snes' / rows[0]['file']).as_posix()
        recovery = self.recovery(folder, rows[0], path=path)
        self.favorites.capture_active()
        self.assertEqual(self.favorites.selected('kid', self.games), {FIRST})
        self.assertFalse(recovery.exists())
        self.assert_original_unchanged()

    def test_second_invalid_system_rolls_back_first_system_observations(self):
        folder, rows = self.projection()
        rows[1]['system'] = 'steam'
        self.xml(folder, rows, {})
        self.favorites.record(folder, 'kid', rows)
        self.xml(folder, rows, {FIRST: True})
        (folder / 'steam' / 'gamelist.xml').write_text('<damaged')
        before = self.favorites.path.read_bytes()
        with self.assertRaises(ValueError):
            self.favorites.capture_active()
        self.assertEqual(self.favorites.path.read_bytes(), before)

    def test_duplicate_owned_game_and_invalid_recovery_xml_preserve_state(self):
        folder, rows = self.projection()
        xml = folder / 'snes' / 'gamelist.xml'
        tree = ET.parse(xml).getroot()
        tree.append(copy.deepcopy(tree.find('game')))
        ET.ElementTree(tree).write(xml)
        before = self.favorites.path.read_bytes()
        with self.assertRaises(ValueError):
            self.favorites.capture_active()
        self.assertEqual(self.favorites.path.read_bytes(), before)
        self.xml(folder, rows, {FIRST: True})
        recovery = self.recovery(folder, rows[0])
        recovery.write_text('<damaged')
        with self.assertRaises(ValueError):
            self.favorites.capture_active()
        self.assertEqual(self.favorites.path.read_bytes(), before)
        self.assertTrue(recovery.exists())

    def test_failed_durable_save_leaves_recovery_and_previous_state_intact(self):
        folder, rows = self.projection()
        recovery = self.recovery(folder, rows[0])
        before = self.favorites.path.read_bytes()
        with patch('arcaccess.favorites.atomic_json', side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                self.favorites.capture_active()
        self.assertEqual(self.favorites.path.read_bytes(), before)
        self.assertTrue(recovery.exists())
        self.favorites.capture_active()
        self.assertEqual(self.favorites.selected('kid', self.games), {FIRST})

    def test_failed_archive_can_retry_without_reverting_saved_recovery(self):
        folder, rows = self.projection()
        recovery = self.recovery(folder, rows[0])
        replace = os.replace
        def fail_archive(source, target):
            if Path(source) == recovery:
                raise OSError('archive unavailable')
            return replace(source, target)
        with patch('arcaccess.favorites.os.replace', side_effect=fail_archive):
            with self.assertRaises(OSError):
                self.favorites.capture_active()
        self.assertEqual(self.favorites.selected('kid', self.games), {FIRST})
        self.assertTrue(recovery.exists())
        self.favorites.capture_active()
        self.assertEqual(self.favorites.selected('kid', self.games), {FIRST})
        self.assertFalse(recovery.exists())

    def test_deferred_capture_survives_boot_lock_until_metadata_is_repaired(self):
        folder, rows = self.projection()
        recovery = self.recovery(folder, rows[0])
        xml = folder / 'snes' / 'gamelist.xml'
        valid = xml.read_bytes()
        xml.write_text('<damaged')
        with self.assertRaises(ValueError):
            self.favorites.capture_active()
        self.favorites.defer_active('damaged XML')
        locked = self.root / 'views' / 'locked'
        locked.mkdir()
        self.active = locked
        with self.assertRaises(ValueError):
            self.favorites.capture_active()
        xml.write_bytes(valid)
        stamp = recovery.stat().st_mtime_ns - 1_000_000
        os.utime(xml, ns=(stamp, stamp))
        restarted = Favorites(self.root, self.es)
        with patch.object(restarted, '_active_folder', return_value=locked):
            restarted.capture_active()
        self.assertEqual(restarted.selected('kid', self.games), {FIRST})
        self.assertEqual(json.loads((self.root / 'favorites-pending.json').read_text())['folders'], [])

    def test_marker_and_store_corruption_fail_without_reset(self):
        folder, rows = self.projection()
        before = self.favorites.path.read_bytes()
        marker = folder / MARKER
        good = marker.read_bytes()
        malformed = json.loads(good)
        malformed['records'][0]['file'] = '../original.zip'
        marker.write_text(json.dumps(malformed))
        with self.assertRaises(ValueError):
            self.favorites.capture_active()
        self.assertEqual(self.favorites.path.read_bytes(), before)
        marker.write_bytes(good)
        self.favorites.path.write_text('{bad')
        with self.assertRaises(ValueError):
            self.favorites.selected('kid', self.games)
        self.assertEqual(self.favorites.path.read_text(), '{bad')

    def test_legacy_ownerless_views_do_not_import_shared_favorites(self):
        folder = self.root / 'views' / 'legacy'
        folder.mkdir()
        self.active = folder
        self.favorites.capture_active()
        self.assertFalse(self.favorites.path.exists())
        self.assertEqual(self.favorites.selected(None, self.games), set())
        self.assertFalse(self.favorites.path.exists())

    def test_deferred_missing_marker_cannot_discard_pending_ownership(self):
        folder, _ = self.projection()
        self.favorites.defer_active()
        before = (self.root / 'favorites-pending.json').read_bytes()
        (folder / MARKER).unlink()
        for active in (folder, None):
            self.active = active
            with self.subTest(active=active), self.assertRaises(ValueError):
                self.favorites.capture_active()
            self.assertEqual((self.root / 'favorites-pending.json').read_bytes(), before)

    @unittest.skipIf(os.name == 'nt', 'Actual projection symlinks are tested on Linux')
    def test_active_target_and_metadata_symlinks_cannot_escape_managed_roots(self):
        self.active_patch.stop()
        folder, rows = self.projection()
        active = self.root / 'active'
        active.symlink_to(folder, target_is_directory=True)
        self.xml(folder, rows, {FIRST: True})
        self.favorites.capture_active()
        self.assertEqual(self.favorites.selected('kid', self.games), {FIRST})
        active.unlink()
        active.symlink_to(self.base, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.favorites.capture_active()
        active.unlink()
        active.symlink_to(folder, target_is_directory=True)
        xml = folder / 'snes' / 'gamelist.xml'
        xml.unlink()
        xml.symlink_to(self.original)
        with self.assertRaises(ValueError):
            self.favorites.capture_active()
        self.assert_original_unchanged()


if __name__ == '__main__':
    unittest.main()
