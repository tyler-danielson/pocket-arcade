"""Per-game presentation edits layered over native, Steam and scraped gamelists."""
import base64
from datetime import date
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import re
import tempfile
import xml.etree.ElementTree as ET

from .artwork import cover_url, image_path

# Only descriptive fields belong here. Paths, profile grants, age classifications,
# emulator settings, favorites and play history have separate owners.
FIELDS = ('name', 'sortname', 'desc', 'genre', 'players', 'developer', 'publisher',
          'releasedate', 'rating', 'region', 'lang', 'tags', 'family', 'arcadesystemname')
IMAGES = ('boxart', 'image', 'marquee', 'fanart', 'thumbnail', 'titleshot',
          'boxback', 'cartridge', 'wheel', 'mix', 'map', 'bezel')
FILES = ('video', 'manual')


def field_value(tag, value):
    if not isinstance(value, str) or len(value) > (8000 if tag == 'desc' else 256):
        raise ValueError('Use up to 8,000 characters for descriptions and 256 for other fields.')
    if re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]', value):
        raise ValueError('Remove invalid characters from the metadata.')
    value = value.strip()
    if tag == 'name' and not value:
        raise ValueError('Enter a game title.')
    if tag != 'desc' and re.search(r'[\r\n\t]', value):
        raise ValueError('Only the description can use multiple lines.')
    if tag == 'releasedate' and value:
        try:
            value = date.fromisoformat(value).isoformat().replace('-', '') + 'T000000'
        except ValueError:
            raise ValueError('Choose a valid release date.') from None
    if tag == 'rating' and value and not re.fullmatch(r'(?:0(?:\.\d{1,6})?|1(?:\.0{1,6})?)', value):
        raise ValueError('Choose a review score between zero and five stars.')
    return value


def image_bytes(source):
    """Decode and re-encode a bounded still image, without metadata or trailing data."""
    from PIL import Image, ImageOps
    try:
        with Image.open(source, formats=('JPEG', 'PNG', 'WEBP')) as image:
            if image.width * image.height > 20_000_000 or getattr(image, 'is_animated', False):
                raise ValueError('Choose a still image up to 20 megapixels.')
            transparent = 'A' in image.getbands() or 'transparency' in image.info
            image.thumbnail((1920, 1920))
            bitmap = ImageOps.exif_transpose(image).convert('RGBA' if transparent else 'RGB')
            bitmap.info.clear()
            for size in (1920, 1280, 800):
                bitmap.thumbnail((size, size))
                out = BytesIO()
                bitmap.save(out, format='PNG' if transparent else 'JPEG', quality=92)
                if out.tell() <= 2_500_000:
                    return out.getvalue()
    except (Image.DecompressionBombError, OSError, SyntaxError, OverflowError):
        pass
    raise ValueError('Choose a readable PNG, JPEG or WebP image.')


def save_image(folder, gid, raw):
    # Immutable content names keep a failed manifest write from replacing live art.
    if not re.fullmatch(r'[a-f0-9]{32}', gid):
        raise ValueError('Unknown game.')
    directory = folder/'.arcade-library'/'custom'/gid
    filename = hashlib.sha256(raw).hexdigest() + ('.png' if raw.startswith(b'\x89PNG') else '.jpg')
    target = directory/filename
    if target.resolve() != target:
        raise ValueError('Invalid artwork folder.')
    directory.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        with tempfile.TemporaryDirectory(dir=directory) as staging:
            temp = Path(staging)/filename
            temp.write_bytes(raw)
            os.replace(temp, target)
    return './' + target.relative_to(folder).as_posix()


def update(previous, data, folder, gid):
    """Null restores a source field. An empty string explicitly clears it."""
    fields, images = data.get('fields', {}), data.get('images', {})
    files = data.get('files', {})
    if (not isinstance(fields, dict) or not isinstance(images, dict) or
            not isinstance(files, dict) or files.keys() - set(FILES) or
            not (fields or images or files) or fields.keys() - set(FIELDS) or images.keys() - set(IMAGES)):
        raise ValueError('Choose valid metadata fields or artwork.')
    changes = dict(previous)
    for tag, value in fields.items():
        if value is None:
            changes.pop(tag, None)
        else:
            changes[tag] = field_value(tag, value)
    pending = {}
    remaining = 3_600_000
    for tag, payload in images.items():
        if payload is None:
            changes.pop(tag, None)
        elif payload == '':
            changes[tag] = ''
        else:
            if not isinstance(payload, str) or len(payload) > remaining:
                raise ValueError('Save fewer images at once or use smaller files.')
            remaining -= len(payload)
            try:
                raw = base64.b64decode(payload, validate=True)
            except ValueError:
                raise ValueError('Invalid artwork upload.') from None
            pending[tag] = image_bytes(BytesIO(raw))
    for tag, raw in pending.items():
        changes[tag] = save_image(folder, gid, raw)
    return changes


def entry_for(game, changes=None):
    entry = ET.fromstring(game.get('metadata') or '<game/>')
    for tag, value in (changes or {}).items():
        if tag not in FIELDS and tag not in IMAGES and tag not in FILES:
            continue
        for child in entry.findall(tag):
            entry.remove(child)
        if value:
            ET.SubElement(entry, tag).text = value
    return entry


def editor(game, changes):
    original = entry_for(game)

    def fields(entry):
        result = {tag: entry.findtext(tag, '') for tag in FIELDS}
        result['name'] = result['name'] or game['name']
        raw = result['releasedate'].replace('-', '')[:8]
        result['releasedate'] = f'{raw[:4]}-{raw[4:6]}-{raw[6:]}' if len(raw) == 8 else ''
        return result

    def images(entry):
        return {tag: Path(entry.findtext(tag, '')).name for tag in IMAGES if entry.findtext(tag)}

    def files(entry):
        return {tag: Path(entry.findtext(tag)).name for tag in FILES if entry.findtext(tag)}

    current = entry_for(game, changes)
    return dict(fields=fields(current), original=fields(original), images=images(current),
                files=files(current), originalFiles=files(original),
                originalImages=images(original), edited=list(changes))


def project(game, changes, folder):
    """Apply edits last, keeping the original title's independent age classification."""
    entry = entry_for(game, changes)
    info = {tag: entry.findtext(tag) for tag in FIELDS if entry.findtext(tag)}
    name = info.get('name') or game['name']
    info['name'] = name
    info['year'] = info.get('releasedate', '')[:4]
    info['media'] = {tag: True for tag in IMAGES + ('video', 'manual', 'magazine') if entry.findtext(tag)}
    version = hashlib.sha256(json.dumps([game.get('media_version'), changes], sort_keys=True).encode()).hexdigest()[:16]
    return {**game, 'metadata': ET.tostring(entry, encoding='unicode'), 'name': name,
            'media_version': version, 'scraped': info, 'edited': list(changes),
            'cover_url': cover_url(game['id'], entry, folder)}


def display_image(game, folder, kinds):
    """Return the requested local artwork, never a path supplied by the client."""
    if any(kind not in IMAGES for kind in kinds):
        raise ValueError('Unknown artwork type.')
    path = image_path(entry_for(game), folder, kinds)
    if not path or path.stat().st_size > 20_000_000:
        return None
    if path.stat().st_size <= 2_500_000 and path.suffix.lower() in ('.jpg', '.jpeg', '.png'):
        raw = path.read_bytes()
        if raw.startswith((b'\xff\xd8\xff', b'\x89PNG\r\n\x1a\n')):
            return raw
    return image_bytes(path)
