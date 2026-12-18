"""Read the cabinet's Steam catalog and prepare individual Batocera shortcuts."""
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import re
import struct
import tempfile
import time

from .common import game_id
from .scraper import enrich, media_path, preview_jpeg


STEAM = Path('/userdata/saves/flatpak/data/.var/app/com.valvesoftware.Steam/.local/share/Steam')
APP_ID = re.compile(r'[1-9][0-9]{0,9}')
EXTRAS = re.compile(r'\b(dedicated server|test server|playtest|beta|demo|benchmark|soundtrack|sdk)\b', re.I)


def _read(path, limit):
    with path.open('rb') as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError('Steam cache exceeds the supported size.')
    return raw


def _section(data, pos, names=None, depth=0):
    """Binary KeyValues. Steam appinfo v29 indexes keys in a trailing string table."""
    if depth > 32:
        raise ValueError('Invalid Steam key nesting.')
    result = {}
    while True:
        kind = data[pos]
        pos += 1
        if kind == 8:
            return result, pos
        if names is not None:
            key = names[struct.unpack_from('<I', data, pos)[0]]
            pos += 4
        else:
            end = data.index(0, pos)
            key = data[pos:end].decode('utf-8', 'replace')
            pos = end + 1
        if kind == 0:
            value, pos = _section(data, pos, names, depth+1)
        elif kind == 1:
            end = data.index(0, pos)
            value = data[pos:end].decode('utf-8', 'replace')
            pos = end + 1
        elif kind in (2, 3, 4, 6):
            value = struct.unpack_from('<I', data, pos)[0]
            pos += 4
        elif kind in (7, 10):
            value = None
            pos += 8
        else:
            raise ValueError('Unsupported Steam data type.')
        result[key.lower()] = value


def _package_apps(cache):
    data = _read(cache/'packageinfo.vdf', 32*1024**2)
    header = {0x06565528: 36, 0x06565527: 28}.get(struct.unpack_from('<I', data)[0])
    if not header:
        raise ValueError('Unsupported Steam package format.')
    pos, apps = 8, set()
    while True:
        package = struct.unpack_from('<I', data, pos)[0]
        if package == 0xffffffff:
            return apps
        obj, pos = _section(data, pos+header)
        # Package zero includes public Steam tools and unrelated free titles.
        if package:
            apps.update(int(v) for v in obj[str(package)].get('appids', {}).values())


def _legacy_records(cache, ids):
    data = _read(cache/'appinfo.vdf', 128*1024**2)
    version = struct.unpack_from('<I', data)[0]
    if version == 0x07564429:
        offset = struct.unpack_from('<Q', data, 8)[0]
        names = data[offset+4:].decode('utf-8', 'replace').split('\0')
        pos = 16
    elif version == 0x07564428:
        names, pos = None, 8
    else:
        raise ValueError('Unsupported Steam app format.')
    while True:
        app = struct.unpack_from('<I', data, pos)[0]
        if not app:
            return
        size = struct.unpack_from('<I', data, pos+4)[0]
        end = pos + 8 + size
        if size < 60 or end > len(data):
            raise ValueError('Invalid Steam record.')
        if app in ids:
            fields, _ = _section(data[pos+68:end], 0, names)
            yield app, fields['appinfo']
        pos = end


def _shard_records(files, ids):
    # Appinfo v30 stores an index, a key table, then the hashed records in each shard.
    for file in files:
        data = _read(file, 32*1024**2)
        magic, _, _, _, count, index_size, keys, key_size, body_size = struct.unpack_from('<9I',data)
        table = 44 + index_size
        body = table + key_size
        if magic != 0x0756442a or body + body_size != len(data):
            raise ValueError('Invalid Steam shard.')
        names = data[table:body].decode('utf-8', 'replace').split('\0')
        if len(names) != keys + 1:
            raise ValueError('Invalid Steam keys.')
        # Index entries vary in size. Each body entry is a SHA-1 and one KeyValues document.
        pos = body
        for _ in range(count):
            fields, pos = _section(data, pos + 20, names)
            app = int(fields['appinfo']['appid'])
            if app in ids:
                yield app, fields['appinfo']
        if pos != len(data):
            raise ValueError('Invalid Steam record.')


def _games(cache, ids):
    files = sorted((cache/'appinfo').glob('appinfo_[0-9a-f][0-9a-f].vdf'))
    records = _shard_records(files, ids) if files else _legacy_records(cache, ids)
    for app, data in records:
        common = data.get('common', {})
        title = common.get('name', '').strip()
        systems = common.get('oslist', '').lower().split(',')
        if (common.get('type', '').lower() == 'game' and title and not EXTRAS.search(title)
                and common.get('releasestate', 'released') == 'released'
                and (not systems[0] or {'linux','windows'}.intersection(systems))):
            yield str(app), common, _install_size(data, systems)


def _install_size(data, systems):
    """Estimate the default Linux or Proton files. Steam determines the final size."""
    platform = 'linux' if 'linux' in systems else 'windows'
    total = 0
    for key, depot in data.get('depots', {}).items():
        if not key.isdigit() or not isinstance(depot, dict) or depot.get('dlcappid'):
            continue
        config = depot.get('config', {})
        if config.get('oslist') and platform not in config['oslist'].split(','):
            continue
        if config.get('language', 'english') != 'english':
            continue
        public = depot.get('manifests', {}).get('public')
        if isinstance(public,dict) and str(public.get('size','')).isdigit():
            total += int(public['size'])
    return total


def _metadata(common):
    info = {'name': re.sub(r'[\x00-\x1f]', ' ', common['name']).strip()[:240]}
    for group in common.get('associations', {}).values():
        role = group.get('type')
        if role in ('developer', 'publisher') and group.get('name'):
            info.setdefault(role, re.sub(r'[\x00-\x1f]', ' ', group['name'])[:180])
    timestamp = str(common.get('steam_release_date', ''))
    if timestamp.isdigit() and 0 < int(timestamp) < 4102444800:
        info['year'] = str(datetime.fromtimestamp(int(timestamp), timezone.utc).year)
    genres = {'1':'Action', '2':'Strategy', '3':'RPG', '4':'Casual', '9':'Racing',
              '18':'Sports', '23':'Indie', '25':'Adventure', '28':'Simulation'}
    for code in [common.get('primary_genre'), *common.get('genres', {}).values()]:
        genre = genres.get(str(code))
        if genre:
            info['genre'] = genre
            if genre != 'Indie':
                break
    return info


def install_state(root, app):
    if not isinstance(app, str) or not APP_ID.fullmatch(app):
        raise ValueError('Invalid Steam game.')
    file = root/'steamapps'/f'appmanifest_{app}.acf'
    if file.is_symlink():
        return {}
    try:
        data = _read(file, 1024**2).decode('utf8', 'replace')
        fields = dict(re.findall(r'"(appid|StateFlags|SizeOnDisk|installdir|BytesToDownload|BytesDownloaded|BytesToStage|BytesStaged)"\s+"([^"]*)"', data))
        if fields.get('appid') != app:
            return {}
        folder = fields.get('installdir', '')
        ready = (int(fields['StateFlags']) == 4 and folder not in ('', '.', '..')
                 and Path(folder).name == folder and (file.parent/'common'/folder).is_dir())
        return dict(ready=ready, size=int(fields.get('SizeOnDisk',0)),
                    downloaded=int(fields.get('BytesDownloaded',0)), download=int(fields.get('BytesToDownload',0)),
                    staged=int(fields.get('BytesStaged',0)), stage=int(fields.get('BytesToStage',0)))
    except (ValueError, OSError, KeyError):
        return {}


def workshop_pending(root, app):
    """Steam can schedule subscribed content just after the base game is ready."""
    if not APP_ID.fullmatch(app):
        raise ValueError('Invalid Steam game.')
    path = root/'steamapps'/'workshop'/f'appworkshop_{app}.acf'
    if path.is_symlink():
        return False
    try:
        with path.open('rb') as stream:
            header = stream.read(4096)
        return bool(re.search(rb'"(?:NeedsDownload|NeedsUpdate)"\s+"1"', header))
    except OSError:
        return False


def _manifests(root):
    """Use the Steam library on the arcade PC, never installations on the admin's computer."""
    result = {}
    for file in (root/'steamapps').glob('appmanifest_*.acf'):
        app = file.stem.removeprefix('appmanifest_')
        if not APP_ID.fullmatch(app) or file.is_symlink():
            continue
        state = install_state(root, app)
        if state:
            ready = state['ready'] and not workshop_pending(root, app)
            result[app] = ('installed' if ready else 'incomplete', state['size'])
    return result


def app_for_launcher(path):
    try:
        data = _read(Path(path), 128).strip().decode('ascii')
        match = re.fullmatch(r'steam://(?:rungameid|run)/([1-9][0-9]{0,9})/?', data)
        return match[1] if match else None
    except (ValueError, OSError):
        return None


class SteamLibrary:
    """Steam remains the authority for installation, ownership and launch."""
    def __init__(self, root=STEAM):
        self.root = Path(root)
        self.games = {}
        self.warning = ''
        self.version = ''

    def scan(self):
        cache = self.root/'appcache'
        try:
            installs = _manifests(self.root)
            ids = _package_apps(cache) | {int(k) for k in installs}
            games = {}
            for app, common, estimate in _games(cache, ids):
                status, size = installs.get(app, ('download', 0))
                games[app] = dict(info=_metadata(common), size=size, status=status, estimate=estimate,
                                  controller=common.get('controller_support', ''),
                                  linux='linux' in common.get('oslist','').split(','))
            if not games:
                raise ValueError('No cached Steam games.')
        except (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError, struct.error):
            self.warning = ('Steam’s library cache is unavailable. Open Steam on the arcade PC, '
                            'let it sync, then refresh Steam here.')
            return
        self.warning = ''
        self.games = games
        self.version = hashlib.sha256(repr(games).encode()).hexdigest()[:16]

    def artwork(self, app, wide=False):
        if not APP_ID.fullmatch(app):
            return None
        cache = self.root/'appcache'/'librarycache'
        folder = cache/app
        names = ('library_header.jpg','header.jpg','library_hero.jpg') if wide else (
            'library_600x900.jpg','library_capsule.jpg','header.jpg','library_header.jpg','library_hero.jpg')
        # Steam keeps both legacy filenames and newer per-image hash directories.
        for name in names:
            for file in (folder/name, cache/(app+'_'+name), *folder.glob('*/'+name)):
                if file.is_file() and file.resolve() == file and file.stat().st_size <= 20_000_000:
                    return file
        return None

    def preview(self, app):
        file = self.artwork(app)
        return preview_jpeg(file) if file else None

    def add(self, folder, app):
        """Write only an ID-based launcher and images in the managed game folder."""
        if app not in self.games:
            raise ValueError('Refresh Steam before adding this title.')
        path, gid = shortcut(folder, app)
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            if _read(path, 128) != launch_uri(app):
                raise ValueError('This Steam shortcut has changed. Check the arcade PC.')
        else:
            with tempfile.TemporaryDirectory(dir=path.parent) as scratch:
                tmp = Path(scratch)/'launcher'
                tmp.write_bytes(launch_uri(app))
                os.replace(tmp, path)
        for kind in ('boxart', 'image'):
            try:
                file = self.artwork(app, wide=kind=='image')
                if file:
                    _save_image(file, media_path(folder, gid, kind))
            except (OSError, ImportError, ValueError):
                pass
        return {'scrape':{'info':self.games[app]['info'], 'version':str(time.time_ns())}}

    def merge(self, rows, originals, saved, folder):
        """Preserve the IDs of existing arcade games and deduplicate by Steam app ID."""
        native = launcher_ids(originals)
        for app in self.games.keys() | saved.keys():
            if not APP_ID.fullmatch(app):
                continue
            item = self.games.get(app, {})
            info = item.get('info') or saved[app]['scrape']['info']
            row = rows.get(native.get(app))
            if app in saved or row is None:
                if row:
                    rows.pop(row['key'])
                path, gid = shortcut(folder, app)
                row = dict(id=gid, key=gid, name=info['name'], system='steam')
                if app in saved and app_for_launcher(path) == app:
                    row['storage'] = 'steam'
                rows[gid] = row
            else:
                row['storage'] = 'steam'
            row.update(steamId=app, steamStatus=item.get('status','unknown'), size=item.get('size',0),
                       installSize=item.get('estimate',0),
                       controller=item.get('controller',''), linux=item.get('linux',False),
                       developer=info.get('developer',''), year=info.get('year',''), genre=info.get('genre',''))


def _save_image(source, target):
    from PIL import Image, ImageOps
    try:
        with Image.open(source, formats=('PNG','JPEG','WEBP')) as image:
            if image.width * image.height > 22_000_000:
                return
            image.thumbnail((1200, 900))
            target.parent.mkdir(exist_ok=True, parents=True)
            with tempfile.TemporaryDirectory(dir=target.parent) as scratch:
                tmp = Path(scratch)/'image.jpg'
                ImageOps.exif_transpose(image).convert('RGB').save(tmp, format='JPEG', quality=90)
                os.replace(tmp, target)
    except Image.DecompressionBombError:
        return


def launcher_ids(originals):
    result = {}
    for gid, game in originals.items():
        if game['system'] == 'steam':
            app = app_for_launcher(game['path'])
            if app:
                result[app] = gid
    return result


def shortcut(folder, app):
    if not APP_ID.fullmatch(app):
        raise ValueError('Invalid Steam game.')
    relative = f'.arcade-library/steam/{app}.steam'
    path = folder/relative
    if not folder.is_absolute() or path.resolve() != path:
        raise ValueError('Invalid Steam game folder.')
    return path, game_id('steam', relative)


def launch_uri(app):
    return f'steam://rungameid/{app}\n'.encode('ascii')


def project_steam(items, system, saved):
    """Rebuild the selection even when Steam is offline. Never rewrite the native gamelist."""
    if system is None or not saved:
        return
    folder = Path(system.findtext('path',''))
    native = launcher_ids(items)
    for app, record in saved.items():
        try:
            path, gid = shortcut(folder, app)
            if _read(path, 128) != launch_uri(app):
                continue
            game = dict(id=gid, name=record['scrape']['info']['name'], system='steam',
                        system_name=system.findtext('fullname') or 'Steam', storage='steam',
                        path=str(path), relative=path.relative_to(folder).as_posix(), metadata='')
            items[gid] = enrich(game, record, folder)
            # Batocera can generate a second launcher after a first-time install.
            if app in native:
                items.pop(native[app], None)
        except (OSError, ValueError, KeyError, RuntimeError):
            continue
