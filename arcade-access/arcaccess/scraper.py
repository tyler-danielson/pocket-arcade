"""Local LaunchBox lookup for the NAS importer. No ROM names leave the PC."""
from contextlib import closing
from io import BytesIO
import json
import logging
import os
from pathlib import Path
import re
import shutil
import sqlite3
import tempfile
import threading
import time
import unicodedata
import urllib.parse
import urllib.request
import warnings
import xml.etree.ElementTree as ET
import zlib
from zipfile import ZipFile

from .artwork import cover_path, cover_url
from .ratings import catalog_rating

CATALOG = 'https://gamesdb.launchbox-app.com/Metadata.zip'
IMAGES = 'https://images.launchbox-app.com/'
INDEX = 'game-info-v1.sqlite'
ART_FILE = re.compile(r'[0-9a-f-]{36}\.(?:png|jpe?g|webp)', re.I)
PLATFORMS = {
    '3do':'3DO Interactive Multiplayer', '3ds':'Nintendo 3DS', 'atari2600':'Atari 2600',
    'atari5200':'Atari 5200', 'atari7800':'Atari 7800', 'colecovision':'ColecoVision',
    'dreamcast':'Sega Dreamcast', 'gb':'Nintendo Game Boy', 'gbc':'Nintendo Game Boy Color',
    'gba':'Nintendo Game Boy Advance', 'jaguar':'Atari Jaguar', 'lynx':'Atari Lynx',
    'mame':'Arcade', 'fbneo':'Arcade', 'megadrive':'Sega Genesis', 'mastersystem':'Sega Master System',
    'megacd':'Sega CD', 'gamegear':'Sega Game Gear', 'msx1':'Microsoft MSX', 'n64':'Nintendo 64',
    'nds':'Nintendo DS', 'neogeo':'SNK Neo Geo MVS', 'nes':'Nintendo Entertainment System',
    'ngp':'SNK Neo Geo Pocket', 'odyssey2':'Magnavox Odyssey 2', 'pcengine':'NEC TurboGrafx-16',
    'ps2':'Sony Playstation 2', 'psx':'Sony Playstation', 'saturn':'Sega Saturn', 'sega32x':'Sega 32X',
    'sg1000':'Sega SG-1000', 'snes':'Super Nintendo Entertainment System', 'switch':'Nintendo Switch',
    'vectrex':'GCE Vectrex', 'virtualboy':'Nintendo Virtual Boy', 'wswan':'WonderSwan', 'xbox':'Microsoft Xbox',
}
COVERS = ('Box - Front', 'Box - Front - Reconstructed', 'Advertisement Flyer - Front', 'Box - 3D',
          'Fanart - Box - Front', 'Clear Logo')
SCREENS = ('Screenshot - Gameplay', 'Screenshot - Game Title', 'Fanart - Background')
REGIONS = ('North America', 'United States', 'World', '', 'Europe', 'Japan')
CHECKSUMS = {
    'nes':'Nintendo - Nintendo Entertainment System', 'snes':'Nintendo - Super Nintendo Entertainment System',
    'n64':'Nintendo - Nintendo 64', 'gba':'Nintendo - Game Boy Advance', 'atari2600':'Atari - 2600',
    'megadrive':'Sega - Mega Drive - Genesis', 'mastersystem':'Sega - Master System - Mark III',
    'gb':'Nintendo - Game Boy', 'gbc':'Nintendo - Game Boy Color',
}
DAT = 'https://raw.githubusercontent.com/libretro/libretro-database/master/metadat/no-intro/'


def title_key(title):
    # Keep sequel numbers, subtitles and edition names. Never use a fuzzy best guess.
    text = unicodedata.normalize('NFKD', title).casefold().replace('&', ' and ')
    text = re.sub(r'\s*\[[^\]]+\]', '', text)
    text = re.sub(r'\s*\((?:usa|europe|world|japan|pal|ntsc|[jue]{1,3}|en|rev[\s._-]*\w+|v[\d.]+)(?:,[^)]*)?\)', '', text)
    text = re.sub(r'^(.+?),\s*(the|a|an)(?=\s*[-:]|$)', r'\2 \1', text.strip())
    return ''.join(c for c in text if c.isalnum())


def records(archive, name):
    member = archive.getinfo(name)
    if member.file_size > 1_000_000_000:
        raise ValueError('Oversize metadata file')
    # Stream only the expected XML. Never extract names from the remote archive.
    with archive.open(member) as stream:
        parser = ET.iterparse(stream, events=('start','end'))
        _, root = next(parser)
        for event, item in parser:
            if event == 'end' and len(item):
                yield item
                root.clear()


def game_info(item):
    def field(tag, limit=220):
        return item.findtext(tag, '').strip()[:limit]
    released = field('ReleaseDate') or field('ReleaseYear')
    year = released[:4] if re.match(r'^\d{4}', released) else ''
    return dict(name=field('Name'), year=year, genre=field('Genres').replace('; ', ', '),
                publisher=field('Publisher'), developer=field('Developer'),
                players=field('MaxPlayers'), desc=field('Overview', 4000))


def build_index(archive, destination, progress=lambda _:None):
    """Construct the search index off to the side, preserving the last good one."""
    supported = set(PLATFORMS.values()) | {'SNK Neo Geo AES'}
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        pending = Path(temp)/INDEX
        with ZipFile(archive) as z, closing(sqlite3.connect(pending)) as db:
            db.executescript("""
                PRAGMA journal_mode=OFF;
                PRAGMA synchronous=OFF;
                CREATE TABLE games (id INTEGER PRIMARY KEY, info TEXT);
                CREATE TABLE names (platform TEXT, key TEXT, id INTEGER, rank INTEGER);
                CREATE TABLE images (id INTEGER, kind TEXT, file TEXT, rank INTEGER);
                CREATE TABLE mame (code TEXT PRIMARY KEY, title TEXT);
            """)
            platforms = {}
            for num, item in enumerate(records(z, 'Metadata.xml')):
                if num % 20000 == 0:
                    progress('Indexing game information')
                tag = item.tag
                if tag not in ('Game', 'GameAlternateName', 'GameImage'):
                    continue
                identity = item.findtext('DatabaseID', '')
                if not identity.isdecimal():
                    continue
                gid = int(identity)
                if tag == 'Game':
                    platform = item.findtext('Platform')
                    if platform not in supported:
                        continue
                    info = game_info(item)
                    if not info['name']:
                        continue
                    platforms[gid] = platform
                    db.execute('INSERT INTO games VALUES(?,?)', (gid,json.dumps(info,ensure_ascii=False)))
                    rank = 0 if item.findtext('ReleaseType') == 'Released' else 1
                    db.execute('INSERT INTO names VALUES(?,?,?,?)', (platform,title_key(info['name']),gid,rank))
                elif gid in platforms:
                    if tag == 'GameAlternateName':
                        key = title_key(item.findtext('AlternateName', ''))
                        if key:
                            db.execute('INSERT INTO names VALUES(?,?,?,2)', (platforms[gid],key,gid))
                    else:
                        kind = item.findtext('Type')
                        kinds = SCREENS if kind in SCREENS else COVERS
                        file = item.findtext('FileName', '')
                        if kind not in kinds or not ART_FILE.fullmatch(file):
                            continue
                        region = item.findtext('Region', '')
                        rank = kinds.index(kind)*10 + (REGIONS.index(region) if region in REGIONS else 8)
                        db.execute('INSERT INTO images VALUES(?,?,?,?)',
                                   (gid, 'image' if kinds is SCREENS else 'boxart', file, rank))
            if not platforms:
                raise ValueError('No supported platforms in the catalog')
            if 'Mame.xml' in z.namelist():
                for item in records(z, 'Mame.xml'):
                    if item.tag == 'MameFile' and item.findtext('Name'):
                        db.execute('INSERT OR IGNORE INTO mame VALUES(?,?)',
                                   (item.findtext('FileName','').casefold(), title_key(item.findtext('Name'))))
            db.execute('CREATE INDEX titles ON names(platform,key,rank)')
            db.execute('CREATE INDEX art ON images(id,kind,rank)')
            db.commit()
        pending.chmod(0o600)
        os.replace(pending, destination)


def match(index, system, name):
    name = re.sub(r'\s*\((?:US|!|M\d+|Ver [\d.]+|JUE|Brazil|Canada|Australia|En|Fr|De|Ja|Es|[0-9]{4,5})\)', '', name, flags=re.I)
    if system == 'megadrive':
        name = re.sub(r'\s*\([0-9]\)', '', name)
    if system == 'switch':
        name = re.sub(r'(?<=\d) plus (?=\d)', ' + ', name, flags=re.I)
    title = title_key(name)
    if not title or system not in PLATFORMS:
        return None
    platforms = [PLATFORMS[system]]
    if system == 'neogeo':
        platforms.extend(['SNK Neo Geo AES','Arcade'])
    if system == 'atari2600':
        title = title_key(re.sub(r'\s*\((?:\d+|32 in 1)\)', '', name, flags=re.I))
    if system == 'dreamcast':
        title = title_key(re.sub(r'-RDC$', '', re.sub(r'^Sega_DreamCast_', '', name, flags=re.I), flags=re.I))
    with closing(sqlite3.connect(index.as_uri()+'?mode=ro',uri=True)) as db:
        if system in ('mame','fbneo','neogeo'):
            code = db.execute('SELECT title FROM mame WHERE code=?', (name.casefold(),)).fetchone()
            if code:
                title = code[0]
        for platform in platforms:
            hits = db.execute('SELECT DISTINCT rank,id FROM names WHERE platform=? AND key=? ORDER BY rank LIMIT 2',
                              (platform, title)).fetchall()
            if not hits:
                continue
            if len(hits)>1 and hits[0][0] == hits[1][0]:
                return None
            identity = hits[0][1]
            info = json.loads(db.execute('SELECT info FROM games WHERE id=?', (identity,)).fetchone()[0])
            files = {}
            for kind in ('boxart','image'):
                files[kind] = [r[0] for r in db.execute(
                    'SELECT file FROM images WHERE id=? AND kind=? ORDER BY rank LIMIT 2', (identity,kind))]
            return {'id':identity, 'info':info, 'files':files}
    return None


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def download(url, output, limit, timeout, tick=lambda:None):
    req = urllib.request.Request(url, headers={'User-Agent':'ArcadeCompanion/1.0 (personal arcade metadata)'})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=timeout) as response:
        while block := response.read(256*1024):
            if output.tell()+len(block)>limit:
                raise ValueError('Media download too large')
            output.write(block)
            tick()


def fingerprint(source):
    """Compare an individual small cartridge or a single ZIP member locally."""
    if not source or source.stat().st_size > 64*1024**2 or source.resolve(strict=True) != source:
        return None
    if source.suffix.lower() == '.zip':
        with ZipFile(source) as archive:
            members = [f for f in archive.infolist() if not f.is_dir() and
                       Path(f.filename).suffix.lower() not in ('.txt','.nfo','.jpg','.png')]
            if len(members)==1:
                return members[0].file_size, members[0].CRC
        return None
    if source.suffix.lower() == '.7z':
        return None
    crc = size = 0
    with source.open('rb') as stream:
        while chunk := stream.read(2**20):
            size += len(chunk)
            if size > 64*1024**2:
                return None
            crc = zlib.crc32(chunk,crc)
    return size,crc


def checksum_table(text):
    table = {}
    name = ''
    for line in text.splitlines():
        line = line.strip()
        if line.startswith('name "'):
            name = line[6:-1]
        if name and line.startswith('rom ('):
            fields = re.search(r' size (\d+) crc ([a-fA-F\d]{8})\b', line)
            if fields:
                key = int(fields[1]), int(fields[2],16)
                if table.setdefault(key,name) != name:
                    table[key] = None
    return table


def save_image(file, path):
    from PIL import Image, ImageOps
    if not ART_FILE.fullmatch(file):
        raise ValueError('Invalid image name')
    raw = BytesIO()
    download(IMAGES+file, raw, 18_000_000, 7)
    raw.seek(0)
    with warnings.catch_warnings(), Image.open(raw, formats=('PNG','JPEG','WEBP')) as img:
        warnings.simplefilter('error', Image.DecompressionBombWarning)
        if img.width*img.height>22_000_000 or min(img.size)<32:
            raise ValueError('Invalid image dimensions')
        img.thumbnail((880,900))
        image = ImageOps.exif_transpose(img).convert('RGB')
        path.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
            temp = Path(f.name)
        try:
            image.save(temp, format='JPEG', quality=88)
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def preview_jpeg(path):
    """Send a display-sized JPEG to the admin browser, including for native box art."""
    from PIL import Image, ImageOps
    if path.stat().st_size > 20_000_000:
        return None
    with Image.open(path, formats=('PNG','JPEG','WEBP')) as image:
        if image.width*image.height > 22_000_000:
            return None
        image.thumbnail((400,460))
        output = BytesIO()
        ImageOps.exif_transpose(image).convert('RGB').save(output,format='JPEG',quality=85)
        return output.getvalue()


def media_path(folder, gid, kind):
    if not re.fullmatch('[0-9a-f]{32}', gid) or kind not in ('boxart','image'):
        raise ValueError('Invalid media target')
    path = folder/'.arcade-library'/'media'/gid/(kind+'.jpg')
    if path.resolve() != path:
        raise ValueError('Invalid media folder')
    return path


def media_file(game, folder, preferred):
    if not game.get('scraped'):
        return None
    for kind in dict.fromkeys((preferred, 'boxart', 'image')):
        path = media_path(folder, game['id'], kind)
        if path.is_file() and path.stat().st_size<=2_500_000:
            return path
    return None


def enrich(game, record, folder):
    """Embed in the disposable EmulationStation view. Keep the native gamelist intact."""
    result = record.get('scrape', {})
    if not result.get('info'):
        return game
    info = dict(result['info'])
    entry = ET.fromstring(game['metadata']) if game.get('metadata') else ET.Element('game')
    for tag, value in info.items():
        if not value:
            continue
        if tag=='year':
            tag, value = 'releasedate', value+'0101T000000'
        if not entry.findtext(tag):
            ET.SubElement(entry, tag).text = value
    media = {}
    for kind in ('boxart','image'):
        path = media_path(folder, game['id'], kind)
        if path.is_file():
            media[kind] = True
            if not entry.findtext(kind):
                ET.SubElement(entry, kind).text = './'+path.relative_to(folder).as_posix()
    title = entry.findtext('name') or game['name']
    return {**game, 'name':title, 'metadata':ET.tostring(entry,encoding='unicode'),
            'media_version':result.get('version','1'),
            'scraped':{**info,'media':media}, 'cover_url':cover_url(game['id'],entry,folder),
            **catalog_rating(entry, game['system'], title)}


class Scraper:
    def __init__(self, root):
        self.index = root/INDEX
        self.retry_after = 0
        self.tables = {}
        self.recheck = {}
        self.preview_dir = root/'cover-previews'
        self.preview_slots = threading.BoundedSemaphore(3)
        self.preview_lock = threading.Lock()
        self.preview_downloads = [threading.Lock() for _ in range(16)]
        self.preview_trim_at = 0
        self.catalog_lock = threading.Lock()

    def ensure_index(self, progress):
        with self.catalog_lock:
            self._ensure_index(progress)

    def _ensure_index(self, progress):
        if self.index.exists() and time.time()-self.index.stat().st_mtime < 45*86400:
            return
        if time.monotonic()<self.retry_after or shutil.disk_usage(self.index.parent).free<3*1024**3:
            if self.index.exists():
                return
            raise ValueError('Metadata unavailable')
        self.retry_after = time.monotonic()+900
        try:
            with tempfile.TemporaryFile(dir=self.index.parent) as tmp:
                download(CATALOG, tmp, 220_000_000, 25, lambda:progress('Getting the game information catalog'))
                build_index(tmp, self.index, progress)
        except InterruptedError:
            raise
        except Exception:
            if not self.index.exists():
                raise

    def identify(self, system, source):
        if system not in CHECKSUMS:
            return None
        key = fingerprint(source)
        if not key or self.recheck.get(system,0)>time.monotonic():
            return None
        if system not in self.tables:
            cache = self.index.parent/(system+'-no-intro.dat')
            if not cache.is_file():
                self.recheck[system] = time.monotonic()+900
                data = BytesIO()
                download(DAT+urllib.parse.quote(CHECKSUMS[system])+'.dat', data, 18_000_000, 8)
                if not data.getvalue().startswith(b'clrmamepro'):
                    raise ValueError('Invalid checksum list')
                with tempfile.NamedTemporaryFile(dir=cache.parent, delete=False) as tmp:
                    tmp.write(data.getvalue())
                os.replace(tmp.name,cache)
                self.recheck.pop(system, None)
            self.tables[system] = checksum_table(cache.read_text(encoding='utf-8-sig'))
        return self.tables[system].get(key)

    def lookup(self, row, source=None):
        result = match(self.index, row['system'], row['name'])
        if not result and source:
            name = self.identify(row['system'], source)
            if name:
                result = match(self.index, row['system'], name)
        return result

    def trim_previews(self):
        # This cache is separate from permanent media for selected games.
        with self.preview_lock:
            if time.monotonic()<self.preview_trim_at:
                return
            self.preview_trim_at = time.monotonic()+30
            files = [(p.stat().st_mtime_ns,p) for p in self.preview_dir.iterdir()
                     if ART_FILE.fullmatch(p.name) and not p.is_symlink() and p.is_file()]
            total = 0
            for i, (_,p) in enumerate(sorted(files,reverse=True)):
                total += p.stat().st_size
                if i >= 512 or total>96*1024**2:
                    p.unlink(missing_ok=True)

    def preview(self, row, folder, native, source):
        """Look up only the requested cover. Never publish a game or change its selection."""
        with self.preview_slots:
            if native and native.get('metadata'):
                path = cover_path(ET.fromstring(native['metadata']), folder)
                if path:
                    return preview_jpeg(path)
            if not row.get('source'):
                return None
            saved = media_file({'scraped':True,'id':row['id']},folder,'boxart')
            if saved:
                return preview_jpeg(saved)
            if not self.index.is_file():
                self.ensure_index(lambda _:None)
            result = self.lookup(row)
            if not result and row['system'] in CHECKSUMS:
                # Resolve the NAS source only for a checksum fallback. Never read
                # large disc images or decompress game archives while browsing.
                if row['source'].lower().endswith('.zip') or row['size']<=8*1024**2:
                    result = self.lookup(row, source())
            if not result:
                return None
            files = result['files']
            for name in (files['boxart'] or files['image']):
                if not ART_FILE.fullmatch(name):
                    continue
                path = self.preview_dir/name
                if path.resolve() != path:
                    continue
                with self.preview_downloads[hash(name)%len(self.preview_downloads)]:
                    try:
                        if not path.is_file():
                            if shutil.disk_usage(self.index.parent).free < 2*1024**3:
                                return None
                            save_image(name,path)
                        else:
                            path.touch()
                        data = preview_jpeg(path)
                        self.trim_previews()
                        return data
                    except (OSError,ValueError):
                        continue
            return None

    def save_art(self, name, path):
        cached = self.preview_dir/name
        if ART_FILE.fullmatch(name) and cached.is_file() and cached.resolve()==cached:
            path.parent.mkdir(parents=True, exist_ok=True)
            try:
                # Reuse a browsed cover even if the internet went offline.
                with tempfile.TemporaryDirectory(dir=path.parent) as temp:
                    copy = Path(temp)/'cover.jpg'
                    shutil.copyfile(cached,copy)
                    os.replace(copy,path)
                return
            except OSError:
                pass  # The preview may have expired while this import was queued.
        save_image(name,path)

    def fetch(self, row, folder, progress, source=None):
        """Metadata is best effort. An unavailable server must not block a game."""
        try:
            progress('Looking up '+row['name'])
            self.ensure_index(progress)
            result = self.lookup(row,source)
            if not result:
                return {'status':'unmatched'}
            files = result.pop('files')
            for kind, candidates in files.items():
                path = media_path(folder, row['id'], kind)
                if path.is_file():
                    continue
                progress('Getting artwork for '+row['name'])
                for file in candidates:
                    try:
                        self.save_art(file, path)
                        break
                    except Exception as exc:
                        logging.warning('Artwork request failed (%s)', type(exc).__name__)
            present = [k for k in files if media_path(folder,row['id'],k).is_file()]
            result['status'] = ('text' if not present else
                                'partial' if any(files[k] and k not in present for k in files) else 'ready')
            result['version'] = str(time.time_ns())
            return result
        except InterruptedError:
            raise
        except Exception as exc:
            logging.warning('Game information unavailable (%s)', type(exc).__name__)
            return {'status':'unavailable'}
