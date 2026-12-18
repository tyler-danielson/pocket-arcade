"""Bounded, game-specific video and manual transfers over the signed library RPC."""
import base64
import hashlib
import json
import math
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import tempfile
import threading
import time


CHUNK = 1024 * 1024
LIMIT = {'video': 256 * CHUNK, 'manual': 64 * CHUNK}
TYPES = {'.pdf':'application/pdf', '.mp4':'video/mp4', '.webm':'video/webm', '.m4v':'video/mp4'}


def prepare_video(source, output):
    """Use only a local video container. Produce a seekable, Pi-sized H.264 MP4."""
    with source.open('rb') as f:
        header = f.read(16)
    if header[4:8] == b'ftyp':
        container = 'mov'
    elif header.startswith(b'\x1aE\xdf\xa3'):
        container = 'matroska'
    else:
        raise ValueError('Choose an MP4, MOV or WebM video.')
    args = ['-v','error','-protocol_whitelist','file','-f',container,'-i',str(source)]
    try:
        probe = subprocess.run(['ffprobe','-select_streams','v:0','-show_entries',
                                'stream=width,height:stream_disposition=attached_pic:format=duration',
                                '-of','json',*args], check=True, capture_output=True, timeout=15)
        data = json.loads(probe.stdout)
        stream = data['streams'][0]
        duration = float(data['format']['duration'])
        pixels = int(stream['width']) * int(stream['height'])
    except (OSError, ValueError, IndexError, KeyError, TypeError, subprocess.SubprocessError):
        raise ValueError('Could not read this video. Choose an MP4, MOV or WebM clip with a duration.') from None
    if (not math.isfinite(duration) or not 0 < duration <= 300 or not 0 < pixels <= 4096*2160
            or stream.get('disposition', {}).get('attached_pic')):
        raise ValueError('Choose a video up to 5 minutes long and up to 4K resolution.')
    # Limit decoder and encoder threads so a long conversion leaves room for the cabinet.
    scale = "scale=w='min(1280,iw)':h='min(720,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2"
    try:
        subprocess.run(['ffmpeg','-nostdin','-xerror','-threads','2',*args,
                        '-map','0:v:0','-map','0:a:0?', '-map_metadata','-1','-map_chapters','-1',
                        '-vf',scale,'-pix_fmt','yuv420p','-fpsmax','30','-threads','2',
                        '-c:v','libx264','-preset','veryfast','-crf','21','-maxrate','4M','-bufsize','8M',
                        '-c:a','aac','-b:a','128k','-ac','2','-movflags','+faststart','-t','300',
                        '-f','mp4',str(output)], check=True, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=420)
        if not 0 < output.stat().st_size <= LIMIT['video']:
            raise ValueError('Converted video is too large. Try a shorter clip.')
    except (OSError, subprocess.SubprocessError):
        raise ValueError('Could not prepare this video for the marquee. Try a different clip.') from None


def check_pdf(path):
    with path.open('rb') as f:
        if not re.match(rb'%PDF-[12]\.\d', f.read(9)):
            raise ValueError('Choose a PDF manual.')
        f.seek(max(0, path.stat().st_size - 4096))
        if not f.read().rstrip().endswith(b'%%EOF'):
            raise ValueError('The PDF looks incomplete. Choose a complete manual.')


class Uploads:
    """Stage parts privately. Only Save metadata publishes an attachment."""
    def __init__(self):
        self.lock = threading.Lock()
        self.items = {}
        self.encoder = threading.BoundedSemaphore(1)

    def expire(self):
        with self.lock:
            for token, item in list(self.items.items()):
                if time.monotonic() - item['at'] > 1800 and item['status'] != 'processing':
                    self.items.pop(token)['dir'].cleanup()

    def _item(self, token, gid, kind):
        item = self.items.get(token) if isinstance(token, str) else None
        if not item or item['game'] != gid or item['kind'] != kind:
            raise ValueError('Upload expired. Select the file again.')
        item['at'] = time.monotonic()
        return item

    def _prepare(self, item):
        status = 'error'
        try:
            if item['kind'] == 'video':
                with self.encoder:
                    if item.get('cancelled'):
                        return
                    prepare_video(item['path'], item['file'])
            else:
                check_pdf(item['file'])
            with item['file'].open('rb') as source:
                item['hash'] = hashlib.file_digest(source, 'sha256').hexdigest()
            status = 'ready'
        except ValueError as error:
            item['error'] = str(error)
            status = 'error'
        except Exception:
            item['error'] = 'Could not prepare the file. Check the space on the arcade PC.'
            status = 'error'
        finally:
            with self.lock:
                if item.get('cancelled'):
                    item['dir'].cleanup()
                else:
                    item['status'] = status

    def transfer(self, data, gid, folder):
        kind, token = data.get('kind'), data.get('token')
        if kind not in ('video', 'manual') or not re.fullmatch('[a-f0-9]{32}', gid):
            raise ValueError('Choose a video or manual for this game.')
        action = data['action']
        with self.lock:
            if action != 'upload-media':
                item = self._item(token, gid, kind)
                if action == 'cancel-media':
                    self.items.pop(token)
                    item['cancelled'] = True
                    if item['status'] != 'processing':
                        item['dir'].cleanup()
                    return {'ok':True}
                if item.get('error'):
                    raise ValueError(item['error'])
                return {'ok':True,'status':item['status']}

            total, offset, chunk = data.get('total'), data.get('offset'), data.get('chunk')
            if (type(total) != int or not 0 < total <= LIMIT[kind] or type(offset) != int
                    or not 0 <= offset < total or not isinstance(chunk, str) or len(chunk) > 1_400_000):
                raise ValueError('Invalid file size or upload position.')
            raw = base64.b64decode(chunk, validate=True)
            if len(raw) != min(total-offset, CHUNK):
                raise ValueError('Incomplete file transfer. Try again.')
            if token is None and not offset:
                if len(self.items) >= 6:
                    raise ValueError('Too many pending uploads. Finish the other edits first.')
                stage = folder/'.arcade-library'/'custom'/gid
                if stage.resolve() != stage:
                    raise ValueError('Invalid media folder.')
                stage.mkdir(parents=True, exist_ok=True)
                if shutil.disk_usage(stage).free < 2*1024**3 + total + LIMIT[kind]:
                    raise ValueError('Free up space on the arcade PC before uploading.')
                tmp = tempfile.TemporaryDirectory(prefix='.upload-', dir=stage)
                path = Path(tmp.name)/'input'
                token = secrets.token_hex(24)
                self.items[token] = dict(dir=tmp, path=path, game=gid, kind=kind, total=total,
                                         file=path if kind == 'manual' else Path(tmp.name)/'output.mp4',
                                         status='uploading', offset=0)
            item = self._item(token, gid, kind)
            if item['total'] != total or item['offset'] != offset or item['status'] != 'uploading':
                raise ValueError('Unexpected file chunk. Try again.')
            with item['path'].open('ab' if offset else 'xb') as out:
                out.write(raw)
            item['offset'] += len(raw)
            if item['offset'] == total:
                item['status'] = 'processing'
                threading.Thread(target=self._prepare, args=(item,), daemon=True).start()
            return {'ok':True,'token':token,'status':item['status'],'offset':item['offset']}

    def publish(self, edits, files, gid, folder):
        with self.lock:
            for kind, token in files.items():
                if token is None:
                    edits.pop(kind, None)
                elif token == '':
                    edits[kind] = ''
                else:
                    item = self._item(token, gid, kind)
                    if item['status'] != 'ready':
                        raise ValueError('Wait for the file to finish processing.')
                    name = item['hash'] + ('.mp4' if kind == 'video' else '.pdf')
                    target = folder/'.arcade-library'/'custom'/gid/name
                    if target.resolve() != target or target.parent != item['file'].parent.parent:
                        raise ValueError('Invalid media folder.')
                    if not target.exists():
                        os.replace(item['file'], target)
                    edits[kind] = './' + target.relative_to(folder).as_posix()

    def finish(self, files):
        with self.lock:
            for token in files.values():
                if token in self.items:
                    self.items.pop(token)['dir'].cleanup()


def read_part(entry, folder, data):
    """Serve a bounded portion of a file referenced by this game's own XML."""
    kind = data.get('kind')
    if kind not in ('video', 'manual'):
        raise ValueError('Unknown media type.')
    path = folder/entry.findtext(kind, '')
    suffix = path.suffix.lower()
    if (not path.is_relative_to(folder) or '..' in path.parts or path.resolve() != path or
            suffix not in TYPES or (suffix == '.pdf') != (kind == 'manual') or not path.is_file()):
        return {'ok': True, 'size': 0}
    with path.open('rb') as f:
        stat = os.fstat(f.fileno())
        size = stat.st_size
        stamp = hashlib.sha256(f'{path}:{size}:{stat.st_mtime_ns}:{stat.st_ino}'.encode()).hexdigest()[:24]
        if data.get('stamp', stamp) != stamp:
            raise ValueError('The media file changed. Open it again.')
        result = dict(ok=True, size=size, stamp=stamp, mime=TYPES[suffix])
        if 'offset' in data:
            offset, length = data['offset'], data.get('length')
            if type(offset) != int or type(length) != int or not 0 <= offset < size or not 1 <= length <= CHUNK:
                raise ValueError('Invalid media range.')
            f.seek(offset)
            result['chunk'] = base64.b64encode(f.read(length)).decode('ascii')
        return result
