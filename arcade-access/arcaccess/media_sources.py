"""Read-only preview and manual providers. Only fixed services and local files are used."""
from io import BytesIO
import hashlib
import json
from pathlib import Path
import re
import time
from urllib.parse import quote, urljoin, urlsplit
import urllib.request

from .library_media import LIMIT
from .scraper import title_key


def trusted(url, domain):
    parts = urlsplit(url)
    return (parts.scheme == 'https' and re.fullmatch(r'[a-z0-9.-]+', parts.netloc)
            and (parts.netloc == domain or parts.netloc.endswith('.' + domain)))


class ArchiveRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if trusted(req.full_url, 'archive.org') and trusted(newurl, 'archive.org'):
            return super().redirect_request(req, fp, code, msg, headers, newurl)
        return None


def copy_stream(source, out, limit, deadline):
    while block := source.read(256 * 1024):
        if out.tell() + len(block) > limit or time.monotonic() > deadline:
            raise ValueError('Media transfer exceeds the limit.')
        out.write(block)


def download(url, output, limit, deadline):
    if not any(trusted(url, domain) for domain in ('archive.org', 'steamstatic.com', 'steampowered.com')):
        raise ValueError('Unknown media provider.')
    req = urllib.request.Request(url, headers={'User-Agent':'ArcadeCompanion/1.0 (personal arcade metadata)'})
    with urllib.request.build_opener(ArchiveRedirect()).open(req, timeout=15) as response:
        if response.status != 200 or int(response.headers.get('Content-Length', 0)) > limit - output.tell():
            raise ValueError('Invalid media response.')
        copy_stream(response, output, limit, deadline)


def read(url, limit, deadline):
    buf = BytesIO()
    download(url, buf, limit, deadline)
    return buf.getvalue()


def steam_sources(app):
    if not re.fullmatch('[1-9][0-9]{0,9}', app):
        return {}
    url = 'https://store.steampowered.com/api/appdetails?appids=' + app + '&l=english'
    result = json.loads(read(url, 4_000_000, time.monotonic()+30)).get(app, {})
    data = result.get('data') or {}
    if not result.get('success') or str(data.get('steam_appid')) != app:
        return {}
    found = {}
    manual = data.get('manual_url') or ''
    if (trusted(manual, 'steamstatic.com') or trusted(manual, 'steampowered.com')) and (
            urlsplit(manual).path.lower().endswith('.pdf') and '/' + app + '/' in urlsplit(manual).path):
        found['manual'] = manual
    for movie in data.get('movies') or []:
        hls = movie.get('hls_h264') or ''
        if (trusted(hls, 'steamstatic.com') and urlsplit(hls).path.startswith('/store_trailers/'+app+'/')
                and urlsplit(hls).path.endswith('.m3u8')):
            found['video'] = hls
            break
        for key in ('mp4','webm'):
            clip = (movie.get(key) or {}).get('480') or ''
            if trusted(clip, 'steamstatic.com') and urlsplit(clip).path.endswith('.'+key):
                found['video'] = clip
                return found
    return found


def steam_clip(url, out, deadline):
    """Fetch at most 30 seconds of Steam's silent fragmented MP4 track.
    Neither remote URLs nor playlists ever reach the video decoder.
    """
    def playlist(link):
        content = read(link, 256_000, deadline).decode('utf8')
        if not content.startswith('#EXTM3U') or re.search('#EXT-X-(?:KEY|BYTERANGE|SESSION-KEY)', content):
            raise ValueError('Unsupported streaming format.')
        return content.splitlines()

    def part(base, name, ext):
        if (not re.fullmatch(r'(?:[a-zA-Z0-9_-]+/)*[a-zA-Z0-9_.-]+', name) or not name.endswith(ext)):
            raise ValueError('Invalid Steam segment.')
        return urljoin(base, name)

    lines = playlist(url)
    variants = []
    for spec, name in zip(lines, lines[1:]):
        res = re.search(r'RESOLUTION=(\d+)x(\d+)', spec)
        if spec.startswith('#EXT-X-STREAM-INF:') and res and int(res[1]) <= 1280 and int(res[2]) <= 720:
            variants.append((int(res[2]), part(url, name, '.m3u8')))
    if not variants:
        raise ValueError('No suitable preview.')
    link = max(variants)[1]
    lines = playlist(link)
    init = next((re.fullmatch(r'#EXT-X-MAP:URI="([^"]+)"', l) for l in lines if l.startswith('#EXT-X-MAP:')), None)
    if not init:
        raise ValueError('Missing video header.')
    parts = [part(link, init[1], '.m4s')]
    duration = 0
    for spec, name in zip(lines, lines[1:]):
        match = re.match(r'^#EXTINF:(\d+(?:\.\d+)?)', spec)
        if match:
            duration += float(match[1])
            if duration > 30 or len(parts) > 24:
                break
            parts.append(part(link, name, '.m4s'))
    if len(parts) < 2:
        raise ValueError('Missing video segments.')
    for segment in parts:
        download(segment, out, 32 * 1024**2, deadline)


# Public, per-platform collections. Only original video and PDF entries qualify.
VIDEOS = {
    'mame':'mamearcade-video-snaps', 'fbneo':'mamearcade-video-snaps',
    'neogeo':'mamearcade-video-snaps', 'naomi':'seganaominaomi2videosnaps',
    'n64':'Nintendo64VideoSnaps', 'snes':'super-nintendo-entertainment-system-video-snaps',
    'nes':'nintendo-entertainment-system-video-snaps', 'nds':'NintendoDSVideoSnaps',
    'gb':'nintendo-game-boy-video-snaps', 'gba':'nintendo-game-boy-advance-video-sanps-sq',
    'gamegear':'SegaGameGearVideoSnaps', 'mastersystem':'SegaMasterSystemVideoSnaps',
    'megadrive':'sega-genesis-video-snaps', 'dreamcast':'SegaDreamcastVideoSnaps',
}
MANUALS = {
    'n64':'Nintendo64Manuals_201812', 'snes':'SNESManuals', 'nes':'NESManuals',
    'gba':'NintendoGameBoyAdvanceManuals', 'gb':'NintendoGameBoyManuals',
    'gbc':'NintendoGameBoyColorManuals', 'megadrive':'SEGAGenesisMegaDriveManuals',
    'gamecube':'NintendoGameCubeManuals',
}
ARCADE = {'mame','fbneo','neogeo','naomi'}
SUFFIXES = {'video':{'.mp4','.m4v','.mov','.webm'}, 'manual':{'.pdf'}}
FOLDERS = {'video':('videos','video','video snaps','previews'), 'manual':('manuals','manual','docs')}


def regions(stem):
    codes = {'usa':'u', 'europe':'e', 'japan':'j'}
    matches = re.findall(r'(?:\(|, )(usa|europe|japan|[uje])(?=[,)])', stem.casefold())
    return {codes.get(x, x) for x in matches}


def media_key(stem):
    # Ignore language and revision tags. Keep subtitles, editions and sequel numbers.
    name = re.sub(r' \((?:[Ee]n(?:,[A-Za-z]{2})*|M[0-9]+)\)', '', stem)
    return title_key(name)


def match(files, rom, arcade=False):
    """Use an exact basename first, then a unique, region-compatible title."""
    literal = [name for name in files if name.casefold() == rom.casefold()]
    if literal or arcade:
        return files[literal[0]] if len(literal) == 1 else None
    key, region = media_key(rom), regions(rom)
    if not key:
        return None
    matches = [name for name in files if media_key(name) == key and
               (not region or not regions(name) or region & regions(name))]
    if len(matches) == 1:
        return files[matches[0]]
    return None


# Individually catalogued scans with verified platform, set and language.
SINGLE_MANUALS = {
    ('mame','tmnt'):'arcademanual_Teenage_Mutant_Ninja_Turtles__1989__Konami',
    ('mame','simpsons'):'arcademanual_simpsons_manual',
    ('mame','mspacman'):'ms_pac-man_general_instructions_ptm',
    ('mame','nbajam'):'nba_jam_kit_operations_manual_16-43123-101_april_1993_ptm',
    ('n64','paperboy'):'paperboy-u-nype-usa-1',
}


def sega_manuals(collection):
    # Request the catalog only. Never send a ROM path or custom title to a search service.
    url = ('https://archive.org/advancedsearch.php?q=collection%3A' + collection +
           '%20AND%20mediatype%3Atexts&rows=3000&output=json&fl%5B%5D=identifier%2Ctitle')
    data = json.loads(read(url, 4_000_000, time.monotonic()+45))
    files = {}
    for item in data['response']['docs']:
        name = re.fullmatch(r'(.+) \(\d{4}\)\(([UJE])\)(?:\(color\))?', item.get('title',''))
        if name and re.fullmatch('[A-Za-z0-9_.-]+', item['identifier']):
            key = name[1] + ' (' + name[2] + ')'
            files[key] = item['identifier'] if key not in files else None
    return files


def archive_files(collection, kind, single=False):
    url = 'https://archive.org/metadata/' + collection
    data = json.loads(read(url, 16_000_000, time.monotonic()+60))
    if data.get('is_dark') or data.get('metadata', {}).get('access-restricted-item'):
        return {}
    files = {}
    for item in data.get('files', []):
        name = item.get('name', '')
        path = Path(name)
        scan = single and kind == 'manual' and item.get('format') == 'Text PDF' and name == collection + '.pdf'
        if ((item.get('source') != 'original' and not scan) or item.get('private') or path.name != name
                or '\\' in name or path.suffix.lower() not in SUFFIXES[kind]
                or not 0 < int(item.get('size') or 0) <= LIMIT[kind]
                or not re.fullmatch('[0-9a-f]{40}', item.get('sha1') or '')):
            continue
        url = 'https://archive.org/download/' + collection + '/' + quote(name, safe='')
        files[path.stem] = (url, item['sha1']) if path.stem not in files else None
    return files


def local_files(root, kind):
    """Index only direct siblings and conventional media folders, never links."""
    if not root.is_dir() or root.resolve() != root:
        return {}
    folders = FOLDERS[kind]
    files = {}
    def index(folder, nested):
        for path in folder.iterdir():
            if path.suffix.lower() in SUFFIXES[kind]:
                stem = re.sub(r'[-_ ]'+kind+'$', '', path.stem, flags=re.I)
                files[stem] = path if stem not in files else None
            elif not nested and path.name.casefold() in folders + ('media',) and not path.is_symlink() and path.is_dir():
                if path.name.casefold() == 'media':
                    for child in path.iterdir():
                        if child.name.casefold() in folders and not child.is_symlink() and child.is_dir():
                            index(child, True)
                else:
                    index(path, True)
    index(root, False)
    return files


class Sources:
    """Per-pass caches avoid requesting a platform index for each game."""
    def __init__(self):
        self.local = {}
        self.remote = {}
        self.steam = {}

    def find(self, row, folders, kind):
        system = row['system']
        for root, stem in folders:
            cache = (root, kind)
            if cache not in self.local:
                try:
                    self.local[cache] = local_files(root, kind)
                except OSError:
                    self.local[cache] = {}
            path = match(self.local[cache], stem, system in ARCADE)
            if path and path.is_file() and path.resolve() == path and 0 < path.stat().st_size <= LIMIT[kind]:
                yield path, None
        app = row.get('steamId')
        if app:
            if app not in self.steam:
                self.steam[app] = {}
                self.steam[app] = steam_sources(app)
            if kind in self.steam[app]:
                yield self.steam[app][kind], None
            return
        stem = Path(row.get('localName') or row.get('source', '')).stem
        if system == 'megadrive':
            # GoodGen uses (4) for a US cartridge.
            stem = re.sub(r' \(4\)(?= \[[a-z!]\d*\]$)', ' (USA)', stem)
        if system in ARCADE and re.fullmatch(
                r'Street Fighter III 3rd Strike - Fight for the Future \(US\) \[CP3000U0G - CAP-33S0A0\] \[N\.A\.\](?: \(\d+\))?', stem, re.I):
            stem = 'sfiii3u'
        if kind == 'manual':
            key = stem.casefold() if system in ARCADE else media_key(stem)
            single = SINGLE_MANUALS.get((system, key)) if regions(stem) <= {'u'} else None
            if system in ('dreamcast','saturn'):
                index = 'sega' + system + 'manuals'
                if index not in self.remote:
                    self.remote[index] = sega_manuals(index)
                single = match(self.remote[index], stem if regions(stem) else stem+' (U)')
            if single:
                files = archive_files(single, kind, single=True)
                if len(files) == 1 and (result := next(iter(files.values()))):
                    yield result
                    return
        collection = (VIDEOS if kind == 'video' else MANUALS).get(system)
        if collection:
            if collection not in self.remote:
                self.remote[collection] = None
                self.remote[collection] = archive_files(collection, kind)
            if self.remote[collection] is None:
                raise ValueError('Collection unavailable.')
            result = match(self.remote[collection], stem, system in ARCADE)
            if result:
                yield result


def fetch(source, checksum, path, kind):
    deadline = time.monotonic() + 120
    with path.open('wb') as out:
        if isinstance(source, Path):
            with source.open('rb') as src:
                copy_stream(src, out, LIMIT[kind], deadline)
        elif kind == 'video' and urlsplit(source).path.endswith('.m3u8'):
            steam_clip(source, out, deadline)
        else:
            download(source, out, LIMIT[kind], deadline)
    if checksum:
        with path.open('rb') as src:
            if hashlib.file_digest(src, 'sha1').hexdigest() != checksum:
                raise ValueError('Incomplete media download.')
