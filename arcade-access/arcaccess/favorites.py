"""Profile-owned favorites, harvested from disposable EmulationStation views.

Native favorite toggles write recovery XML immediately and flush gamelist.xml on
clean exit. Only the outgoing view's recorded owner may receive those changes.
"""
import copy
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import secrets
import threading
import xml.etree.ElementTree as ET

from .common import atomic_json


MARKER = 'favorites-view.json'
MAX_XML = 32 * 1024 * 1024
MAX_RECOVERY = 2 * 1024 * 1024
PROFILE = re.compile(r'[A-Za-z0-9_-]{1,48}')
GAME = re.compile(r'[a-f0-9]{32}')
SYSTEM = re.compile(r'[A-Za-z0-9_-]{1,64}')
DIGEST = re.compile(r'[a-f0-9]{64}')


def _profile(value):
    if not isinstance(value, str) or not PROFILE.fullmatch(value):
        raise ValueError('Invalid favorites profile')
    return value


def profile_owner(context):
    if context is None:
        return None
    if not isinstance(context, dict) or context.get('kind') not in ('profile', 'game'):
        raise ValueError('Invalid favorites context')
    if context['kind'] == 'game':
        return None
    return _profile(context.get('target'))


def projected_filename(gid, suffix, profile=None):
    if (not isinstance(gid, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,64}', gid)
            or not isinstance(suffix, str) or not re.fullmatch(r'(?:\.[A-Za-z0-9_-]{1,32})?', suffix)):
        raise ValueError('Invalid projected game filename')
    if profile is None:
        return gid + suffix
    _profile(profile)
    if not GAME.fullmatch(gid):
        raise ValueError('Invalid favorites game identity')
    return gid + '-' + hashlib.sha256(profile.encode()).hexdigest()[:16] + suffix


class Favorites:
    def __init__(self, root, es):
        self.root, self.es = Path(root).resolve(), Path(es).resolve()
        self.path = self.root / 'profile-favorites.json'
        self.lock = threading.RLock()

    @staticmethod
    def _contained(path, parent):
        resolved, base = path.resolve(), parent.resolve()
        if resolved == base or base not in resolved.parents:
            raise ValueError('Favorites path is outside its managed directory')
        return resolved

    @staticmethod
    def _read(path, limit):
        if path.is_symlink():
            raise ValueError('Favorites metadata must not be a symlink')
        try:
            with path.open('rb') as handle:
                data = handle.read(limit + 1)
        except FileNotFoundError:
            return None
        if len(data) > limit:
            raise ValueError('Favorites metadata is too large')
        return data

    @staticmethod
    def _xml(raw):
        if b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper():
            raise ValueError('Invalid favorites XML')
        try:
            tree = ET.fromstring(raw)
        except ET.ParseError as error:
            raise ValueError('Invalid favorites XML') from error
        if tree.tag != 'gameList':
            raise ValueError('Invalid favorites XML root')
        return tree

    def _load(self):
        raw = self._read(self.path, MAX_XML)
        if raw is None:
            return {'schema': 1, 'profiles': {}, 'captures': {}}
        try:
            state = json.loads(raw)
            if (not isinstance(state, dict) or type(state.get('schema')) is not int or state['schema'] != 1
                    or not isinstance(state.get('profiles'), dict) or not isinstance(state.get('captures'), dict)):
                raise ValueError('Invalid favorites store')
            for profile, games in state['profiles'].items():
                _profile(profile)
                if not isinstance(games, list) or any(not isinstance(g, str) or not GAME.fullmatch(g) for g in games):
                    raise ValueError('Invalid favorites store')
            for generation, captured in state['captures'].items():
                if (not isinstance(generation, str) or not GAME.fullmatch(generation)
                        or not isinstance(captured, dict) or set(captured) != {'xml', 'recovery'}):
                    raise ValueError('Invalid favorites capture state')
                for values in captured.values():
                    if (not isinstance(values, dict) or any(not isinstance(k, str) or not isinstance(v, str)
                            or not DIGEST.fullmatch(v) for k, v in values.items())):
                        raise ValueError('Invalid favorites capture state')
            return state
        except (UnicodeError, TypeError, json.JSONDecodeError) as error:
            raise ValueError('Invalid favorites store') from error

    def selected(self, profile, games):
        if profile is None:
            return set()
        _profile(profile)
        with self.lock:
            state = self._load()
            if profile not in state['profiles']:
                selected = set()
                if profile == 'admin':
                    for gid, game in games.items():
                        if not isinstance(gid, str) or not GAME.fullmatch(gid):
                            raise ValueError('Invalid favorites game identity')
                        metadata = game.get('metadata', '')
                        if metadata:
                            try:
                                entry = ET.fromstring(metadata)
                            except ET.ParseError as error:
                                raise ValueError('Invalid original favorite metadata') from error
                            if entry.findtext('favorite', '').strip().lower() == 'true':
                                selected.add(gid)
                state['profiles'][profile] = sorted(selected)
                atomic_json(self.path, state)
            return set(state['profiles'][profile]) & games.keys()

    def _records(self, records, profile):
        if not isinstance(records, list) or len(records) > 100000:
            raise ValueError('Invalid favorites projection records')
        seen, result = set(), []
        for row in records:
            if not isinstance(row, dict) or set(row) != {'id', 'system', 'file'}:
                raise ValueError('Invalid favorites projection record')
            gid, system, filename = row['id'], row['system'], row['file']
            if (not isinstance(gid, str) or not GAME.fullmatch(gid) or gid in seen
                    or not isinstance(system, str) or not SYSTEM.fullmatch(system)
                    or not isinstance(filename, str)
                    or filename != projected_filename(gid, Path(filename).suffix, profile)):
                raise ValueError('Invalid favorites projection record')
            seen.add(gid)
            result.append(dict(row))
        return result

    def record(self, folder, profile, records):
        with self.lock:
            self._contained(self.root / 'views', self.root)
            folder = self._contained(Path(folder), self.root / 'views')
            marker = folder / MARKER
            if marker.is_symlink():
                raise ValueError('Favorites marker must not be a symlink')
            if profile is None:
                if marker.exists():
                    marker.unlink()
                return
            _profile(profile)
            records = self._records(records, profile)
            xml = {}
            for system in {row['system'] for row in records}:
                path = folder / system / 'gamelist.xml'
                self._contained(path, folder)
                raw = self._read(path, MAX_XML)
                if raw is None:
                    raise ValueError('Favorites projection gamelist is missing')
                self._xml(raw)
                xml[system] = {'sha256': hashlib.sha256(raw).hexdigest(), 'size': len(raw)}
            atomic_json(marker, {'schema': 1, 'profile': profile, 'generation': secrets.token_hex(16),
                                 'records': records, 'xml': xml})

    def _active_folder(self):
        active = self.root / 'active'
        if not active.exists() and not active.is_symlink():
            return None
        self._contained(self.root / 'views', self.root)
        return self._contained(active, self.root / 'views')

    def _pending(self):
        raw = self._read(self.root / 'favorites-pending.json', MAX_RECOVERY)
        if raw is None:
            return []
        try:
            state = json.loads(raw)
            if (not isinstance(state, dict) or type(state.get('schema')) is not int or state['schema'] != 1
                    or not isinstance(state.get('folders'), list) or len(state['folders']) > 128):
                raise ValueError('Invalid pending favorites captures')
            folders = []
            self._contained(self.root / 'views', self.root)
            for value in state['folders']:
                if (not isinstance(value, str) or not re.fullmatch(r'views/[A-Za-z0-9_-]{1,160}', value)):
                    raise ValueError('Invalid pending favorites capture path')
                folders.append(self._contained(self.root / value, self.root / 'views'))
            return folders
        except (UnicodeError, TypeError, json.JSONDecodeError) as error:
            raise ValueError('Invalid pending favorites captures') from error

    def _save_pending(self, folders):
        atomic_json(self.root / 'favorites-pending.json', {
            'schema': 1, 'folders': [folder.relative_to(self.root).as_posix() for folder in folders]})

    def defer_active(self, error=None):
        """Remember an unreadable outgoing view so boot can still install the lock."""
        with self.lock:
            folder = self._active_folder()
            if folder is None:
                return
            pending = self._pending()
            if folder not in pending:
                if len(pending) >= 128:
                    raise ValueError('Too many pending favorites captures')
                pending.append(folder)
                self._save_pending(pending)

    def _marker(self, folder):
        raw = self._read(folder / MARKER, MAX_XML)
        if raw is None:
            return None
        try:
            marker = json.loads(raw)
            if (not isinstance(marker, dict) or type(marker.get('schema')) is not int or marker['schema'] != 1
                    or not isinstance(marker.get('generation'), str) or not GAME.fullmatch(marker['generation'])):
                raise ValueError('Invalid favorites owner marker')
            _profile(marker.get('profile'))
            marker['records'] = self._records(marker.get('records'), marker['profile'])
            systems = {row['system'] for row in marker['records']}
            if not isinstance(marker.get('xml'), dict) or set(marker['xml']) != systems:
                raise ValueError('Invalid favorites owner marker')
            for item in marker['xml'].values():
                if (not isinstance(item, dict) or not isinstance(item.get('sha256'), str)
                        or not DIGEST.fullmatch(item['sha256']) or type(item.get('size')) is not int
                        or not 0 <= item['size'] <= MAX_XML):
                    raise ValueError('Invalid favorites owner marker')
            return marker
        except (UnicodeError, TypeError, json.JSONDecodeError) as error:
            raise ValueError('Invalid favorites owner marker') from error

    def _entry_file(self, entry, folder, system):
        paths = entry.findall('path')
        if len(paths) != 1 or not paths[0].text:
            raise ValueError('Invalid favorite game path')
        value = paths[0].text
        if '\\' in value or '\0' in value or '..' in PurePosixPath(value).parts:
            raise ValueError('Invalid favorite game path')
        for base in ((self.root / 'active' / system).as_posix(), (folder / system).as_posix()):
            if value.startswith(base + '/'):
                value = value[len(base) + 1:]
                break
        if value.startswith('./'):
            value = value[2:]
        if not value or '/' in value or ':' in value:
            raise ValueError('Invalid favorite game path')
        return value

    @staticmethod
    def _favorite(entry):
        values = entry.findall('favorite')
        if len(values) > 1:
            raise ValueError('Duplicate favorite metadata')
        value = (values[0].text or '').strip().lower() if values else 'false'
        if value not in ('true', 'false'):
            raise ValueError('Invalid favorite value')
        return value == 'true'

    def capture_active(self):
        with self.lock:
            pending = self._pending()
            active = self._active_folder()
            # Capture the current view first, even if an older deferred capture
            # still needs repair. Pending references survive every failed attempt.
            if active is not None:
                self._capture_folder(active, required=active in pending)
            for folder in list(pending):
                if folder != active:
                    self._capture_folder(folder, required=True)
                pending.remove(folder)
                self._save_pending(pending)

    def _capture_folder(self, folder, required=False):
        with self.lock:
            marker = self._marker(folder)
            if marker is None:
                if required:
                    raise ValueError('Deferred favorites owner marker is missing')
                return  # Legacy and locked projections have no favorites owner.
            state = self._load()
            before = copy.deepcopy(state)
            profile, generation = marker['profile'], marker['generation']
            selected = set(state['profiles'].get(profile, []))
            captured = state['captures'].setdefault(generation, {
                'xml': {system: item['sha256'] for system, item in marker['xml'].items()}, 'recovery': {}})
            archives = []
            for system, original in marker['xml'].items():
                records = {row['file']: row['id'] for row in marker['records'] if row['system'] == system}
                path = folder / system / 'gamelist.xml'
                self._contained(path, folder)
                raw = self._read(path, MAX_XML)
                xml_mtime, sizes = None, {original['size']}
                if raw is not None:
                    sizes.add(len(raw))
                    xml_mtime = path.stat().st_mtime_ns
                    tree = self._xml(raw)
                    digest = hashlib.sha256(raw).hexdigest()
                    observed = {}
                    for entry in tree.findall('game'):
                        filename = self._entry_file(entry, folder, system)
                        if filename in records:
                            gid = records[filename]
                            if gid in observed:
                                raise ValueError('Duplicate projected favorite game')
                            observed[gid] = self._favorite(entry)
                    if digest != captured['xml'].get(system):
                        for gid, favorite in observed.items():
                            selected.add(gid) if favorite else selected.discard(gid)
                    captured['xml'][system] = digest
                for filename, gid in records.items():
                    recovery = self.es / 'recovery' / system / (Path(filename).stem + '.xml')
                    self._contained(self.es / 'recovery', self.es)
                    self._contained(recovery, self.es / 'recovery')
                    recovery_raw = self._read(recovery, MAX_RECOVERY)
                    if recovery_raw is None:
                        continue
                    tree = self._xml(recovery_raw)
                    entries = tree.findall('game')
                    parent_size = tree.get('parentHash', '')
                    if (len(entries) != 1 or not parent_size.isascii() or not parent_size.isdigit()
                            or int(parent_size) not in sizes
                            or self._entry_file(entries[0], folder, system) != filename):
                        raise ValueError('Recovery does not match the outgoing favorites view')
                    favorite = self._favorite(entries[0])
                    digest = hashlib.sha256(recovery_raw).hexdigest()
                    key = system + '/' + recovery.name
                    if (digest != captured['recovery'].get(key)
                            and (xml_mtime is None or recovery.stat().st_mtime_ns >= xml_mtime)):
                        selected.add(gid) if favorite else selected.discard(gid)
                    captured['recovery'][key] = digest
                    archives.append((recovery, digest, system))
            state['profiles'][profile] = sorted(selected)
            while len(state['captures']) > 128:
                oldest = next(key for key in state['captures'] if key != generation)
                del state['captures'][oldest]
            if state != before:
                atomic_json(self.path, state)
            # Move only exact, validated files after their effects are durable. A
            # failed move can be retried without applying stale XML/recovery twice.
            for source, digest, system in archives:
                raw = self._read(source, MAX_RECOVERY)
                if raw is None:
                    continue
                if hashlib.sha256(raw).hexdigest() != digest:
                    raise ValueError('Favorites recovery changed during capture')
                archive = self.root / 'favorites-recovery' / generation / (system + '-' + source.stem + '-' + digest[:16] + '.xml')
                self._contained(archive, self.root)
                archive.parent.mkdir(parents=True, exist_ok=True)
                if archive.is_symlink():
                    raise ValueError('Favorites recovery archive must not be a symlink')
                os.replace(source, archive)
