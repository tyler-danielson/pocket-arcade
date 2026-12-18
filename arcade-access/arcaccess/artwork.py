"""Small local cover thumbnails; callers supply catalog games, never file paths."""
import base64
from collections import OrderedDict
import hashlib
from io import BytesIO
from pathlib import Path
import threading
import warnings
import xml.etree.ElementTree as ET


def cover_path(entry, folder):
    return image_path(entry, folder, ('boxart', 'thumbnail', 'image'))


def image_path(entry, folder, kinds):
    if entry is None:
        return None
    root = Path(folder).resolve()
    for tag in kinds:
        value = entry.findtext(tag, '').strip()
        if not value or '://' in value:
            continue
        try:
            candidate = (root / value).resolve()
            candidate.relative_to(root)
            if candidate.is_file() and candidate.suffix.lower() in ('.png', '.jpg', '.jpeg', '.webp'):
                return candidate
        except (OSError, ValueError, RuntimeError):
            continue
    return None


def cover_url(identity, entry, folder):
    path = cover_path(entry, folder)
    if path is None:
        return ''
    try:
        stat = path.stat()
        version = hashlib.sha256(f'{path}:{stat.st_mtime_ns}:{stat.st_size}'.encode()).hexdigest()[:16]
        return f'/api/admin/cover/{identity}?v={version}'
    except OSError:
        return ''


class Covers:
    def __init__(self):
        self.cache = OrderedDict()
        self.lock = threading.Lock()

    def get(self, game, folder):
        try:
            entry = ET.fromstring(game.get('metadata') or '<game/>')
            path = cover_path(entry, folder)
            if path is None:
                return {'ok': True, 'image': None}
            stat = path.stat()
            if stat.st_size > 20_000_000:
                return {'ok': True, 'image': None}
            key = (str(path), stat.st_mtime_ns, stat.st_size)
            with self.lock:
                if key in self.cache:
                    self.cache.move_to_end(key)
                    return self.cache[key]
                # Pillow is available on Batocera. No image libraries run on the Pi.
                from PIL import Image, ImageOps
                with warnings.catch_warnings():
                    warnings.simplefilter('error', Image.DecompressionBombWarning)
                    try:
                        with Image.open(path) as source:
                            if source.width * source.height > 20_000_000:
                                return {'ok': True, 'image': None}
                            source.thumbnail((160, 200))
                            thumb = ImageOps.exif_transpose(source).convert('RGB')
                            output = BytesIO()
                            thumb.save(output, format='JPEG', quality=82, optimize=True)
                    except Image.DecompressionBombError:
                        return {'ok': True, 'image': None}
                result = {'ok': True, 'image': base64.b64encode(output.getvalue()).decode('ascii')}
                self.cache[key] = result
                while len(self.cache) > 256:
                    self.cache.popitem(last=False)
                return result
        except (OSError, ValueError, ET.ParseError, ImportError, Warning):
            return {'ok': True, 'image': None}
