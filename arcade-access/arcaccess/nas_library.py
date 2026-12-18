"""Admin-selected games. The agent owns paths, copies and the durable selection."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import threading
import time

from .common import atomic_json, game_id
from .game_library import is_library_game
from . import game_metadata
from .auto_media import automatic, MediaScan
from .library_media import Uploads, read_part
from .artwork import cover_path, image_path
from .nas_mount import connect, MOUNT, ROOT
from .ratings import catalog_rating
from .scraper import enrich, preview_jpeg
from .steam_library import SteamLibrary, install_state, project_steam, workshop_pending
from .steam_install import install_games

# Only data formats for these Batocera systems may enter the library. In
# particular never import executables, shell launchers, emulators or tools.
ALIASES = {
    '3do': ['3do'], '3ds': ['3ds'], 'atari2600': ['atari2600', 'Atari 2600'],
    'atari5200': ['atari5200'], 'atari7800': ['atari7800'], 'colecovision': ['colecovision'],
    'dreamcast': ['dreamcast', 'Sega Dreamcast'], 'gb': ['gb'], 'gba': ['gba'], 'gbc': ['gbc'],
    'jaguar': ['jaguar'], 'lynx': ['lynx'], 'mame': ['MAME', 'arcade'], 'fbneo': ['fbneo'],
    'megadrive': ['megadrive', 'segaMD', 'Sega Mega Drive (Sega Genesis)'],
    'mastersystem': ['mastersystem', 'segaMS', 'Sega Master System'], 'megacd': ['megacd', 'segaCD'],
    'gamegear': ['gamegear', 'segaGG'], 'msx1': ['msx', 'msx1'], 'n64': ['n64'], 'nds': ['nds'],
    'neogeo': ['Neo Geo', 'neogeo'], 'nes': ['nes'], 'ngp': ['ngp'], 'odyssey2': ['odyssey2'],
    'pcengine': ['pcengine', 'pce'], 'ps2': ['ps2'], 'psx': ['psx'], 'saturn': ['saturn', 'segaSaturn'],
    'sega32x': ['sega32x'], 'sg1000': ['sg1000', 'segaSG'], 'snes': ['snes'], 'switch': ['Switch'],
    'vectrex': ['vectrex'], 'virtualboy': ['virtualboy', 'vb'], 'wswan': ['ws', 'wswan'], 'xbox': ['xbox'],
}
DISC = {'psx','ps2','dreamcast','megacd','saturn','3do','xbox'}
SKIP = {'bios','assets','images','snap','snaps','samples','docs','media','manuals','videos','cheats',
        'dlc','updates','update','patches','saves','firmware','extras','screenshots','artwork','keys'}
# Individual tracks, playlists and installer packages need a verified complete set.
UNSUPPORTED = {'.cue','.m3u','.gdi','.ccd','.mds','.toc','.mdf','.img','.nro','.xci_config','.cia',
               '.nsp_config','.elf','.app','.axf','.zcia','.ogv','.openmsx','.dump','.squashfs'}
RESERVE = 2 * 1024**3
MANIFEST = 'game-library.json'
INDEX = 'nas-index.json'


def load_json(path, default):
    try:
        return json.loads(path.read_text(encoding='utf8'))
    except FileNotFoundError:
        return default


def local_file(folder, key, source):
    return folder/'.arcade-library'/key/Path(source).name


def installed(path, size):
    try:
        return path.is_file() and path.stat().st_size == size and path.resolve(strict=True) == path
    except (OSError, RuntimeError):
        return False


def library_catalog(root, systems, originals):
    """Only visible IDs enter the launch projection. Hidden copies stay intact."""
    state = load_json(root/MANIFEST, {})
    items = dict(originals)
    for key, record in state.get('entries', {}).items():
        system, source = record['system'], record['source']
        if system not in systems or not valid_source(source) or key != game_id(system, source):
            continue
        folder = Path(systems[system].findtext('path') or '')
        if not folder.is_absolute():
            continue
        location = local_file(folder, key, source)
        relative = location.relative_to(folder).as_posix()
        identity = record['id']
        if record['storage'] == 'nas':
            location = MOUNT/source
        elif identity in originals:
            continue
        elif record['storage'] == 'demand':
            if identity != game_id(system, relative):
                continue
        elif record['storage'] != 'local' or not installed(location, record['size']):
            continue
        game = originals.get(identity) or {
            'id':identity, 'system':system, 'system_name':systems[system].findtext('fullname') or system,
            'name':record['name'], 'relative':relative, 'cover_url':None, 'metadata':'',
            **catalog_rating(None, system, record['name']),
        }
        if record.get('scrape') and identity not in originals:
            try:
                game = enrich(game, record, folder)
            except (ValueError, OSError, RuntimeError):
                # A missing or inaccessible artwork cache must never block startup.
                pass
        if record['storage'] == 'demand':
            game.update(library_key=key, size=record['size'])
            if not installed(location, record['size']):
                # ES skips broken links. Give it a menu entry outside the ROM tree
                # until the actual game exists. The gate only ever returns location.
                game['launch_stub'] = str(root/'on-demand'/identity/location.name)
        items[identity] = {**game, 'path':str(location), 'storage':record['storage']}
    project_steam(items, systems.get('steam'), state.get('steam', {}))
    overrides = state.get('metadata', {})
    media = state.get('auto_media', {})
    for gid in overrides.keys() | media.keys():
        if gid in items:
            folder = Path(systems[items[gid]['system']].findtext('path', ''))
            changes = automatic(items[gid], folder, media.get(gid))
            changes.update(overrides.get(gid, {}))
            if changes:
                items[gid] = game_metadata.project(items[gid], changes, folder)
    hidden = set(state.get('hidden', []))
    return {key: game for key, game in items.items() if key not in hidden}, state.get('revision')


def valid_source(path):
    return (isinstance(path, str) and 0 < len(path) < 1024 and '\\' not in path and
            all(part and not part.startswith(('.', '!', '@')) for part in path.split('/')) and
            all(ord(c) >= 32 for c in path))


def switch_base(path):
    text = path.stem.lower()
    if re.search(r'(^|[\W_])(dlc|update|upd|patch)(?:[\W_\d]|$)|(?:\[|_)v[1-9]\d*', text):
        return False
    ids = re.findall(r'(?<![0-9a-f])01[0-9a-f]{14}(?![0-9a-f])', text)
    return all(title.endswith('000') for title in ids)


def title_for(system, path):
    if system == 'switch':
        title = re.split(r'\s*[\[(](?:01[0-9a-f]{14}|usa|eur|nsp|xci|base game|v\d)', path.stem, flags=re.I)[0]
        if title.startswith('v-') and path.parent.name.lower() not in ('rom','roms','switch'):
            title = path.parent.name
        return title.strip() or path.stem
    return path.stem


def scan(mount, systems, progress):
    """Scan only the system folders. Do not follow directory or file symlinks."""
    top = {p.name.casefold():p for p in mount.iterdir() if not p.is_symlink() and p.is_dir()}
    result, skipped = {}, 0
    for system, aliases in ALIASES.items():
        if system not in systems:
            continue
        allowed = set(systems[system].findtext('extension', '').lower().split()) - UNSUPPORTED
        if system in DISC:
            allowed -= {'.bin', '.7z', '.zip'}
        for alias in aliases:
            folder = top.get(alias.casefold())
            if not folder:
                continue
            progress(f'Reading {folder.name}', len(result), 0)
            roots = [p for p in folder.iterdir() if p.name.lower() in ('rom','roms') and not p.is_symlink() and p.is_dir()]
            def offline(error):
                raise error
            for start in roots or [folder]:
                for directory, dirs, files in os.walk(start, onerror=offline, followlinks=False):
                    here = Path(directory)
                    dirs[:] = [name for name in dirs if not name.startswith(('.', '!', '@'))
                               and name.lower() not in SKIP and not (here/name).is_symlink()]
                    if len(here.relative_to(start).parts) >= 6 or (not roots and here == folder):
                        dirs.clear()
                    for name in files:
                        path = here/name
                        if path.suffix.lower() not in allowed:
                            continue
                        source = path.relative_to(mount).as_posix()
                        if (not valid_source(source) or path.is_symlink() or
                                (system == 'switch' and not switch_base(path)) or
                                (system == 'neogeo' and path.stem.lower() == 'neogeo')):
                            skipped += 1
                            continue
                        size = path.stat().st_size
                        if not size:
                            continue
                        key = game_id(system, source)
                        result[key] = dict(source=source, system=system, name=title_for(system,path), size=size)
                        if len(result) % 150 == 0:
                            progress(f'Reading {folder.name}', len(result), 0)
    return {'games':result, 'scanned':int(time.time()), 'skipped':skipped}


def recommend(row, free):
    size, system = row['size'], row['system']
    if row.get('steamId'):
        return 'steam', {
            'installed':'Steam has this game installed on the arcade PC.',
            'incomplete':'Steam will resume or update this game on the arcade PC.',
            'unknown':'The Steam cache no longer lists this game. Check access in Steam on the arcade PC.',
        }.get(row['steamStatus'], 'Steam will download this game in the background on the arcade PC.')
    if not row.get('source'):
        return 'local', 'Already on the cabinet. No matching NAS file was found.'
    if row.get('native') or row.get('cached'):
        return 'local', 'A local copy is ready. You can play even when the NAS is offline.'
    if size + RESERVE > free:
        return 'nas', 'A local copy would leave less than 2 GB free. Keep this game on the NAS.'
    if system == 'switch' or system in DISC or size >= 256 * 1024**2:
        return 'local', 'Install locally to avoid network delays while the emulator reads game data.'
    if system in ('mame','fbneo','neogeo'):
        return 'nas', 'Use the NAS for small arcade sets. Some titles also need a matching parent set or BIOS.'
    return 'nas', 'This cartridge image is small. Play from the NAS to save cabinet space.'


def on_pc(row):
    if row.get('steamId'):
        return row['steamStatus'] == 'installed'
    return row.get('native') or row.get('cached')


def verify_source(mount, row):
    source = row['source']
    if not valid_source(source) or game_id(row['system'], source) != row['key']:
        raise ValueError('Invalid source. Scan the NAS again.')
    path = mount/source
    if path.resolve(strict=True) != path or not path.is_file() or path.stat().st_size != row['size']:
        raise ValueError('This file changed. Scan the NAS again.')
    return path


def destination_for(folder, row):
    target = local_file(folder, row['key'], row['source'])
    if target.resolve() != target or not target.is_relative_to(folder.resolve()):
        raise ValueError('Invalid local game destination.')
    return target


def install(source, target, size, report):
    """Publish a complete, verified copy or leave the old library untouched."""
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_symlink() or target.exists():
        raise ValueError('This destination already exists. No files were replaced.')
    if shutil.disk_usage(target.parent).free < size + RESERVE:
        raise ValueError('Not enough space. Leave 2 GB free or play from the NAS.')
    temporary = target.parent/('.copy-' + os.urandom(8).hex())
    try:
        digest = hashlib.sha256()
        with source.open('rb') as src, temporary.open('xb') as dst:
            before = os.fstat(src.fileno())
            count = 0
            while chunk := src.read(2**20):
                dst.write(chunk)
                digest.update(chunk)
                count += len(chunk)
                report(count)
            dst.flush()
            os.fsync(dst.fileno())
            if count != size or before.st_mtime_ns != os.fstat(src.fileno()).st_mtime_ns:
                raise ValueError('Source changed during the transfer. Scan again.')
        with temporary.open('rb') as copy:
            if hashlib.file_digest(copy, 'sha256').digest() != digest.digest():
                raise ValueError('Local copy verification failed.')
        report(count)  # Check cancellation again after verifying a large file.
        os.link(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)


class GameLibrary:
    def __init__(self, agent, connector=connect, scraper=None, steam=None, installer=install_games):
        self.agent = agent
        self.scraper = scraper
        self.steam = steam or SteamLibrary()
        self.installer = installer
        self.worker = None
        self.root = agent.views.root
        self.connector = connector
        self.lock = threading.RLock()
        self.state = load_json(self.root/MANIFEST, {'entries':{}, 'hidden':[]})
        self.index = load_json(self.root/INDEX, {'games':{}})
        self.online = False
        self.connection_error = ''
        self.job = {}
        self.transfer = None
        self.cancel = False
        self.cache = None
        self.uploads = Uploads()
        self.media = MediaScan(self)

    def reconnect(self):
        try:
            mount = self.connector(self.root)
            # A mounted path can outlive a network outage.
            with os.scandir(mount) as files:
                next(files, None)
            self.online, self.connection_error = True, ''
            return mount
        except (OSError, ValueError):
            self.online = False
            self.connection_error = 'NAS unavailable. Check the connection and rescan. Local games still work.'
            raise ValueError(self.connection_error) from None

    def work(self):
        """Connect away from boot and the player permission heartbeat."""
        backfill = True
        while True:
            self.uploads.expire()
            if (self.root/'nas-source.json').exists() and not self.job.get('running'):
                try:
                    self.reconnect()
                except ValueError:
                    pass
            if backfill and self.scraper and not self.job.get('running'):
                backfill = self.backfill()
            time.sleep(45)

    def backfill(self):
        """One-time migration of visible imports that predate artwork support."""
        with self.lock:
            if self.job.get('running') or self.pending:
                return True
            keys = [key for key, entry in self.state['entries'].items()
                    if 'scrape' not in entry and entry['id'] not in self.state['hidden']]
            if not keys:
                return False
            rows = self.rows()
            changes = [(rows[key],'retry') for key in keys if key in rows and not rows[key].get('native')]
            if not changes:
                return False
            self.cancel = False
            self.job = {'running':True, 'message':'Looking up existing games'}
        self.perform(changes[:100])
        return len(changes)>100 and not self.cancel and not self.job.get('error')

    @property
    def pending(self):
        return self.state.get('revision') != getattr(self.agent.views, 'library_revision', None)

    def rows(self):
        views = self.agent.views
        inventory, cache = views.games, self.cache
        if cache is not None and cache[0] is inventory:
            return cache[1]
        rows, native, taken = {}, {}, set()
        for gid, game in views.original_games.items():
            if not is_library_game(game):
                continue
            p = Path(game['path'])
            try:
                size = p.stat().st_size if p.is_file() else 0
            except OSError:
                size = 0
            row = dict(key=gid, id=gid, system=game['system'], name=game['name'], size=size, native=True,
                       localName=game['relative'], storage='local')
            rows[gid] = row
            if size:
                native[(game['system'], p.name.casefold(), size)] = row
                if game['system']=='switch':
                    native[('switch', game['name'].casefold(), size)] = row
        index = self.index['games']
        entries = self.state['entries']
        for key, source in {**index, **entries}.items():
            system = source['system']
            if system not in views.systems:
                continue
            saved = entries.get(key)
            file = Path(source['source'])
            folder = self.folder(system)
            target = local_file(folder, key, source['source'])
            original = native.get((system, file.name.casefold(), source['size']))
            if not original and system == 'switch':
                original = native.get((system, source['name'].casefold(), source['size']))
            if saved:
                original = rows.get(saved['id'])
            if original and original['id'] in taken:
                original = None
            gid = saved['id'] if saved else original['id'] if original else game_id(system, target.relative_to(folder).as_posix())
            if original:
                taken.add(gid)
                rows.pop(gid, None)
            cached = installed(target, source['size'])
            item = {**(original or {}), **source, 'id':gid, 'key':key, 'cached':cached,
                    'missing':key not in index or source['size'] != index[key]['size']}
            scrape = item.pop('scrape', {})
            if saved and not original:
                item['infoStatus'] = scrape.get('status', 'pending')
                item['matchedTitle'] = scrape.get('info', {}).get('name', '')
            if not original and not cached and item.get('storage') == 'local':
                item.pop('storage')
            if original:
                item['name'] = original['name']
            rows[key] = item
        if 'steam' in views.systems:
            if not self.steam.version and not self.steam.warning:
                self.steam.scan()
            self.steam.merge(rows, views.original_games, self.state.get('steam', {}), self.folder('steam'))
        hidden = set(self.state['hidden'])
        for row in rows.values():
            row['visible'] = bool(row.get('storage') and row['id'] not in hidden)
        self.cache = (inventory, rows)
        return rows

    def folder(self, system):
        folder = Path(self.agent.views.systems[system].findtext('path', ''))
        if not folder.is_absolute() or '..' in folder.parts or (self.root == ROOT and
                not folder.is_relative_to('/userdata/roms')):
            raise ValueError('Invalid local system folder.')
        return folder

    def media_roots(self, row, folder):
        roots = []
        source = row.get('source')
        if row.get('localName'):
            local = Path(row['localName'])
            roots.append((folder, local.stem))
            if not local.is_absolute() and '..' not in local.parts and local.parent != Path('.'):
                roots.append((folder/local.parent, local.stem))
        elif source:
            roots.append((folder, Path(source).stem))
        if (self.online and valid_source(source) and row['key'] == game_id(row['system'], source)
                and len(Path(source).parts) >= 2):
            path = Path(source)
            for parent in dict.fromkeys([path.parent, Path(path.parts[0])]):
                roots.append((MOUNT/parent, path.stem))
        return roots

    def save_media(self, additions, checked, result):
        """Commit one batch under the library lock, refreshing the menu only on changes."""
        state = {**self.state, 'media_result':result}
        for key, updates in [('auto_media', additions), ('media_checked', checked)]:
            records = dict(state.get(key, {}))
            for gid, fields in updates.items():
                records[gid] = {**records.get(gid, {}), **fields}
            state[key] = records
        if additions:
            state['revision'] = str(time.time_ns())
        atomic_json(self.root/MANIFEST, state)
        self.state = state

    def metadata_source(self, row, folder):
        game = self.base_game(row)
        fields = automatic(game, folder, self.state.get('auto_media', {}).get(row['id']))
        return game_metadata.project(game, fields, folder) if fields else game

    def base_game(self, row):
        """Read the source independently of visibility and any previous edits."""
        native = self.agent.views.original_games.get(row['id'])
        if native:
            return native
        if row.get('steamId'):
            app = row['steamId']
            record = self.state.get('steam', {}).get(app) or {'scrape': self.steam.games.get(app, {})}
        else:
            record = self.state['entries'].get(row['key'], {})
        folder = self.folder(row['system'])
        return enrich(row, record, folder) if record.get('scrape') else row

    def media_part(self, data):
        with self.lock:
            key, gid = data.get('key'), data.get('game')
            if isinstance(key, str):
                row = self.rows().get(key)
                if not row:
                    raise ValueError('Unknown library entry.')
                folder = self.folder(row['system'])
                original = self.metadata_source(row, folder)
                edits = self.state.get('metadata', {}).get(row['id'], {})
                entry = game_metadata.entry_for(original, edits)
            else:
                game = self.agent.views.games.get(gid) if isinstance(gid, str) else None
                if not game or data.get('version') != game.get('media_version'):
                    raise ValueError('Media changed or is unavailable.')
                folder = self.folder(game['system'])
                entry = game_metadata.entry_for(game)
        return read_part(entry, folder, data)

    def metadata(self, data):
        action, key = data['action'], data.get('key')
        with self.lock:
            row = self.rows().get(key) if isinstance(key, str) else None
            if not row:
                raise ValueError('Unknown game. Refresh the library.')
            gid = row['id']
            folder = self.folder(row['system'])
            current = self.state.get('metadata', {}).get(gid, {})
            if action == 'metadata':
                source = self.metadata_source(row, folder)
                return dict(ok=True, version=self.version(), **game_metadata.editor(source, current))
            if action == 'metadata-preview':
                kind = data.get('kind')
                if kind not in game_metadata.IMAGES:
                    raise ValueError('Unknown artwork type.')
                source = self.metadata_source(row, folder)
                entry = game_metadata.entry_for(source, None if data.get('original') is True else current)
                path = image_path(entry, folder, (kind,))
            elif action == 'cancel-media':
                return self.uploads.transfer(data, gid, folder)
            else:
                self.check_editable(data)

        if action in ('upload-media', 'media-status'):
            return self.uploads.transfer(data, gid, folder)
        # Image decoding may take time. Check the snapshot again before committing.
        if action == 'metadata-preview':
            raw = preview_jpeg(path) if path else None
            return dict(ok=True, image=base64.b64encode(raw).decode('ascii') if raw else None)

        edits = game_metadata.update(current, data, folder, gid)
        with self.lock:
            self.check_editable(data)
            files = data.get('files', {})
            self.uploads.publish(edits, files, gid, folder)
            records = dict(self.state.get('metadata', {}))
            if edits:
                records[gid] = edits
            else:
                records.pop(gid, None)
            state = {**self.state, 'metadata':records, 'revision':str(time.time_ns())}
            atomic_json(self.root/MANIFEST, state)
            self.state = state
            self.uploads.finish(files)
            self.cache = None
            self.job = {'running':False, 'message':'Game metadata saved.'}
            return dict(ok=True, pending=self.pending, job=dict(self.job), version=self.version())

    def check_editable(self, data):
        if self.job.get('running') or self.pending:
            raise ValueError('Wait for the current library update to finish, then try again.')
        if data.get('version') != self.version():
            raise ValueError('The library changed. Reopen the game before saving.')

    def preview(self, key):
        if not isinstance(key, str) or not re.fullmatch('[a-f0-9]{32}',key):
            raise ValueError('Unknown game')
        with self.lock:
            row = self.rows().get(key)
            if not row:
                raise ValueError('Unknown game')
            folder = self.folder(row['system'])
            native = self.agent.views.original_games.get(row['id'])
            edits = self.state.get('metadata', {}).get(row['id'], {})
            custom_cover = bool(edits.keys() & {'boxart', 'thumbnail', 'image'})
            if custom_cover:
                source_game = self.metadata_source(row, folder)
                path = cover_path(game_metadata.entry_for(source_game, edits), folder)

        def source():
            if row.get('cached'):
                return local_file(folder,key,row['source'])
            if self.online and not row.get('missing'):
                return verify_source(MOUNT,row)
            return None

        # Network and image work cannot hold the selection or player policy lock.
        try:
            if custom_cover:
                raw = preview_jpeg(path) if path else None
            else:
                raw = self.scraper.preview(row,folder,native,source) if self.scraper else None
            if not raw and not custom_cover and row.get('steamId'):
                raw = self.steam.preview(row['steamId'])
            return {'ok':True,'image':base64.b64encode(raw).decode('ascii') if raw else None}
        except Exception:
            # Offline, malformed or missing art still leaves the game selectable.
            return {'ok':True,'image':None}

    def browse(self, data):
        if data.get('refreshSteam') is True and 'steam' in self.agent.views.systems:
            if self.job.get('running'):
                raise ValueError('Finish the current library operation before refreshing Steam.')
            self.steam.scan()
            self.cache = None
        free = shutil.disk_usage(self.root).free
        # Keep the filenames and scraper inputs in rows() unchanged.
        edits = self.state.get('metadata', {})
        rows = []
        for item in self.rows().values():
            custom = edits.get(item['id'])
            if custom:
                item = {**item, 'name':custom.get('name', item['name']), 'edited':True, 'originalName':item['name'],
                        'artVersion':self.state.get('revision')}
                if item.get('steamId'):
                    for field in ('developer', 'genre'):
                        if field in custom:
                            item[field] = custom[field]
                    if 'releasedate' in custom:
                        item['year'] = custom['releasedate'][:4]
            rows.append(item)
        groups = {}
        counts = dict(all=len(rows), visible=0, hidden=0, local=0, nas=0)
        steam = dict(count=0, installed=0, shown=0, warning=self.steam.warning)
        for row in rows:
            group = groups.setdefault(row['system'], {'id':row['system'], 'count':0, 'shown':0,
                'name':self.agent.views.systems[row['system']].findtext('fullname') or row['system']})
            group['count'] += 1
            group['shown'] += row['visible']
            counts['visible' if row['visible'] else 'hidden'] += 1
            if row.get('source'):
                counts['nas'] += 1
            if row.get('steamId'):
                steam['count'] += 1
                steam['installed'] += on_pc(row)
                steam['shown'] += row['visible']
            if on_pc(row):
                counts['local'] += 1
        system = data.get('system','')
        query = str(data.get('query',''))[:150].strip().casefold()
        tab = data.get('filter','all')
        page = max(0, min(int(data.get('page',0)), 100000))
        if tab not in counts and tab not in ('download', 'demand', 'edited'):
            raise ValueError('Invalid library filter.')
        matches = [r for r in rows if (not system or r['system']==system) and
                   (tab=='all' or (tab=='visible' and r['visible']) or (tab=='hidden' and not r['visible'])
                    or (tab=='edited' and r.get('edited'))
                    or (tab=='nas' and r.get('source')) or (tab=='local' and on_pc(r))
                    or (tab=='demand' and r['visible'] and r.get('storage')=='demand' and not on_pc(r))
                    or (tab=='download' and r.get('steamStatus') in ('download','incomplete'))) and
                   (not query or query in (r['name']+' '+r.get('originalName','')+' '+r.get('source','')+' '+r.get('localName','')+' '+r.get('steamId','')).casefold())]
        matches.sort(key=lambda r:(not r['visible'], r['name'].casefold(), r['key']))
        page = min(page, max(0,(len(matches)-1)//40))
        games = []
        for row in matches[page*40:page*40+40]:
            mode, reason = recommend(row, free)
            games.append({**row, 'recommended':mode, 'reason':reason})
        return dict(games=games, systems=sorted(groups.values(),key=lambda g:g['name'].casefold()),
                    counts=counts, total=len(matches), page=page, free=free, scanned=self.index.get('scanned'),
                    steam=steam, version=self.version())

    def version(self):
        return str(self.state.get('revision',0))+'-'+str(self.index.get('scanned',0))+'-'+self.steam.version

    def progress(self, message, done, total):
        with self.lock:
            if self.cancel:
                raise InterruptedError()
            self.job.update(message=message, done=done, total=total)

    def stop(self):
        self.media.stopping = True
        self.media.wake.set()
        with self.lock:
            self.cancel = True
            worker = self.worker
        if worker and worker.is_alive():
            worker.join(timeout=65)

    def start_download(self, game, policy, check, launch):
        """Reserve the existing library worker without holding up the launch RPC."""
        with self.lock:
            if self.job.get('running') or self.pending:
                raise ValueError('Wait for the library update to finish, then try again.')
            key = game['library_key']
            record = self.state['entries'].get(key)
            if (not record or record['id'] != game['id'] or record['storage'] != 'demand'
                    or record['id'] in self.state['hidden']):
                raise ValueError('This game is no longer available. Refresh the library.')
            self.cancel = False
            self.job = {'running':True, 'message':'Connecting to the NAS'}
            self.transfer = {'game':game['id'], 'policy':policy, 'message':self.job['message']}
            self.worker = threading.Thread(target=self._download, daemon=True,
                args=(dict(record, key=key), Path(game['path']), check, launch))
            self.worker.start()

    def _download(self, row, target, check, launch):
        total, name = row['size'], row['name']
        def report(done):
            check()
            verifying = done == total
            title = ('Verifying ' if verifying else 'Downloading ') + name
            self.progress(title, done, total)
            self.transfer = {**self.transfer, 'message':title if verifying else f'{title} · {done*100//total}%'}

        error = None
        try:
            check()
            if destination_for(self.folder(row['system']), row) != target:
                raise ValueError('Game location changed. Refresh the library.')
            if not installed(target, total):
                source = verify_source(self.reconnect(), row)
                install(source, target, total, report)
            self.progress('Starting '+name, total, total)
            check()
            if not installed(target, total):
                raise ValueError('The local game file is unavailable. Try again.')
            self.transfer = {**self.transfer, 'message':'Starting '+name}
            launch()
        except InterruptedError:
            error = 'Download cancelled. Select the game again to retry.'
        except ValueError as exc:
            error = str(exc)[:180]
        except OSError:
            error = 'Could not prepare the game. Check the NAS and free space, then try again.'
        except Exception:
            error = 'Could not start the game. Please try again.'
        finally:
            with self.lock:
                self.cache = None
                if error:
                    self.transfer = {**self.transfer, 'error':error, 'until':time.monotonic()+15}
                    self.job = {'running':False, 'error':error}
                else:
                    self.transfer = None
                    self.job = {'running':False, 'message':name+' is installed on the arcade PC.'}

    def prepare_steam(self, games, local_bytes):
        root = self.steam.root
        missing = []
        needed = local_bytes
        for game in games:
            app = game['steamId']
            if not install_state(root, app).get('ready'):
                needed += game.get('installSize',0)
                missing.append(game)
            elif workshop_pending(root, app):
                missing.append(game)
        if (needed or missing) and shutil.disk_usage(self.root).free < needed + RESERVE:
            raise ValueError('Not enough space for this selection. Leave 2 GB free.')
        if missing:
            try:
                self.installer(self.agent, root, missing, self.progress)
            finally:
                self.steam.scan()
        for game in games:
            if not install_state(root, game['steamId']).get('ready') or workshop_pending(root, game['steamId']):
                raise ValueError('Steam did not finish installing '+game['name']+'. Retry from the library.')

    def apply(self, changes):
        entries = dict(self.state['entries'])
        steam = dict(self.state.get('steam', {}))
        hidden = set(self.state['hidden'])
        total = sum(row['size'] for row, storage in changes if storage=='local' and
                    not row.get('native') and not row.get('cached'))
        self.prepare_steam([row for row, mode in changes if mode == 'steam'], total)
        copied = 0
        mount = None
        lookups, verified = [], {}
        for row, mode in changes:
            key, gid = row['key'], row['id']
            self.progress(row['name'], copied, total)
            if mode == 'retry':
                if key not in entries or row.get('native') or not self.scraper:
                    raise ValueError('Only imported games can refresh artwork.')
                entries[key] = dict(entries[key])
                if entries[key]['storage'] in ('nas','demand') and self.online and not row.get('missing'):
                    try:
                        mount = mount or self.reconnect()
                        verified[key] = verify_source(mount, row)
                    except (OSError, ValueError):
                        pass  # A title match still works while the NAS is offline.
                lookups.append(row)
                continue
            if mode == 'hide':
                hidden.add(gid)
                continue
            hidden.discard(gid)
            if mode == 'steam':
                if not row.get('native'):
                    app = row['steamId']
                    steam[app] = self.steam.add(self.folder('steam'), app)
                continue
            if mode == 'local' and row.get('native'):
                entries.pop(key, None)
                continue
            if not row.get('source'):
                raise ValueError('No NAS source is linked to this local game.')
            if mode in ('local','demand') and row.get('cached') and not installed(
                    local_file(self.folder(row['system']), key, row['source']), row['size']):
                raise ValueError('Local copy changed. Refresh the library before saving.')
            if mode=='nas' or not row.get('cached'):
                if row.get('missing'):
                    raise ValueError('File missing or changed. Check the NAS and scan again.')
                mount = mount or self.reconnect()
                source = verify_source(mount, row)
                verified[key] = source
                if mode=='local':
                    destination = destination_for(self.folder(row['system']), row)
                    install(source, destination, row['size'],
                            lambda n:self.progress('Copying '+row['name'], copied+n, total))
                    copied += row['size']
            previous = entries.get(key, {}).get('scrape')
            entries[key] = {name:row[name] for name in ('source', 'id', 'size', 'system', 'name')}
            entries[key]['storage'] = mode
            if previous:
                entries[key]['scrape'] = previous
            if self.scraper and not row.get('native') and (previous or {}).get('status') != 'ready':
                lookups.append(row)
        incomplete = 0
        for i, row in enumerate(lookups):
            def report(message):
                self.progress(message, i, 0)
            entry = entries[row['key']]
            folder = self.folder(row['system'])
            path = (local_file(folder, row['key'], row['source']) if entry['storage']=='local' or row.get('cached')
                    else verified.get(row['key']))
            result = self.scraper.fetch(row, folder, report, path)
            if result.get('info') or not entry.get('scrape', {}).get('info'):
                entry['scrape'] = result
            if result['status'] != 'ready':
                incomplete += 1
        state = {**self.state, 'entries':entries, 'hidden':sorted(hidden), 'revision':str(time.time_ns())}
        if steam:
            state['steam'] = steam
        with self.lock:
            self.progress('Saving selection', total, total)
            atomic_json(self.root/MANIFEST, state)
            self.state = state
        return incomplete

    def perform(self, changes):
        try:
            if changes is None:
                new = scan(self.reconnect(), self.agent.views.systems, self.progress)
                if not new['games'] and self.index['games']:
                    raise ValueError('No game folders found. Kept the previous NAS list.')
                with self.lock:
                    self.progress('Saving NAS list', len(new['games']), 0)
                    atomic_json(self.root/INDEX, new)
                    self.index = new
                message = f"Found {len(new['games']):,} NAS games."
            else:
                incomplete = self.apply(changes)
                message = 'Selection saved. The arcade updates when you return to the menu.'
                if incomplete:
                    message += f' Artwork or details missing for {incomplete} game(s). Open a game to retry.'
            result = {'message':message}
        except InterruptedError:
            result = {'message':'Cancelled. Your arcade selection is unchanged.'}
        except ValueError as exc:
            result = {'error':str(exc)[:180]}
        except OSError:
            result = {'error':'Could not prepare the game files. Check the source and free space. Selection unchanged.'}
        except Exception:
            result = {'error':'Library operation failed. Refresh and try again.'}
        finally:
            with self.lock:
                self.cache = None
                self.job = {'running':False, **result}
                if changes and self.scraper and not self.cancel and not result.get('error'):
                    self.media.request(force=False)

    def handle(self, data):
        if data.get('action') == 'media-read':
            return self.media_part(data)
        if data.get('action') in ('metadata', 'metadata-preview', 'save-metadata',
                                  'upload-media', 'media-status', 'cancel-media'):
            return self.metadata(data)
        with self.lock:
            action = data.get('action')
            result = {}
            if action == 'browse':
                result = self.browse(data)
            elif action == 'find-media':
                self.media.request()
            elif action == 'cancel':
                self.cancel = True
            elif action in ('scan','apply'):
                if self.job.get('running'):
                    raise ValueError('Another library operation is running.')
                changes = None
                if action == 'apply':
                    if self.pending:
                        raise ValueError('Waiting for the arcade to finish updating.')
                    if data.get('version') != self.version():
                        raise ValueError('Library changed. Refresh before saving.')
                    values = data.get('changes')
                    if not isinstance(values,dict) or not 1 <= len(values) <= 100:
                        raise ValueError('Choose between 1 and 100 games.')
                    rows = self.rows()
                    changes = []
                    for key, mode in values.items():
                        row = rows.get(key)
                        if not row or mode not in ('local','nas','demand','hide','retry','steam'):
                            raise ValueError('Unknown game or storage option.')
                        if mode != 'hide' and bool(row.get('steamId')) != (mode == 'steam'):
                            raise ValueError('Choose a valid game source.')
                        if mode == 'steam' and row['steamId'] not in self.steam.games:
                            raise ValueError('Refresh Steam and check this game is in your library.')
                        if mode in ('nas','demand') and not row.get('source'):
                            raise ValueError('No matching NAS copy.')
                        if mode == 'demand' and row.get('native'):
                            raise ValueError('This game is already installed on the PC. Use the local copy.')
                        changes.append((row,mode))
                self.cancel = False
                self.job = {'running':True,'message':'Reading NAS folders' if changes is None else 'Preparing selection'}
                self.worker = threading.Thread(target=self.perform,args=(changes,),daemon=True)
                self.worker.start()
            elif action != 'status':
                raise ValueError('Unknown library operation.')
            return dict(ok=True, online=self.online, warning=self.connection_error, pending=self.pending,
                        job=dict(self.job), mediaJob=dict(self.media.job), **result)

