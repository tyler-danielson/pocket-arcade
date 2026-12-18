"""Automatic, non-destructive media for the playable library only."""
from pathlib import Path
import os
import re
import shutil
import tempfile
import threading
import time

from .game_metadata import entry_for, FILES
from .library_media import check_pdf, prepare_video, LIMIT
from .media_sources import Sources, fetch


def exists(folder, name):
    if not name:
        return False
    path = folder/name
    try:
        return (path.is_relative_to(folder) and '..' not in path.parts and path.is_file()
                and path.resolve() == path and path.stat().st_size > 0)
    except (OSError, RuntimeError):
        return False


def automatic(game, folder, media):
    """Real Batocera attachments win if they arrive after a scrape."""
    if not media:
        return {}
    entry = entry_for(game)
    return {kind: media[kind] for kind in FILES if kind in media
            and not exists(folder, entry.findtext(kind)) and exists(folder, media[kind])}


def prepare(folder, row, kind, sources, roots, encoder):
    gid = row['id']
    if not re.fullmatch('[a-f0-9]{32}', gid):
        raise ValueError('Invalid media destination.')
    stage = folder/'.arcade-library'/'previews'/gid
    target = stage/('preview.mp4' if kind == 'video' else 'manual.pdf')
    if target.resolve() != target:
        raise ValueError('Invalid media destination.')
    relative = './' + target.relative_to(folder).as_posix()
    # A completed download may have outlived an interrupted catalog refresh.
    if exists(folder, relative):
        return relative
    error = None
    for source, checksum in sources.find(row, roots, kind):
        try:
            stage.mkdir(parents=True, exist_ok=True)
            if shutil.disk_usage(stage).free < 2*1024**3 + 2*LIMIT[kind]:
                raise ValueError('Insufficient disk space.')
            with tempfile.TemporaryDirectory(prefix='.fetch-', dir=stage) as tmp:
                raw = Path(tmp)/'input'
                fetch(source, checksum, raw, kind)
                if kind == 'video':
                    ready = Path(tmp)/'ready.mp4'
                    with encoder:
                        prepare_video(raw, ready)
                else:
                    check_pdf(raw)
                    ready = raw
                os.replace(ready, target)
            return relative
        except (OSError, ValueError) as exc:
            error = exc
    if error:
        raise error
    return None


class MediaScan:
    """Network and conversion work never owns the launch or library job lock."""
    def __init__(self, library):
        self.library = library
        self.job = dict(library.state.get('media_result', {}))
        self.wake = threading.Event()
        self.stopping = False
        self.retry = False

    def request(self, force=True):
        if not self.job.get('running'):
            self.retry = force
            self.job = dict(running=True, message='Waiting for the arcade menu…')
            self.wake.set()

    def busy(self):
        lib = self.library
        return (lib.job.get('running') or lib.pending or lib.uploads.items or
                any(getattr(lib.agent, k, None) for k in ('playing','registered','transitioning')))

    def work(self):
        # Allow the initial arcade view and NAS mount to settle.
        delay = 25
        while not self.stopping:
            self.wake.wait(delay)
            if self.stopping:
                break
            with self.library.lock:
                force, self.retry = self.retry, False
                self.wake.clear()
            try:
                self.run(force)
                delay = 45
            except Exception:
                # Importing artwork, showing the menu and playing games remain independent.
                self.job = dict(message='Media search interrupted. Retry from Game Library.')
                delay = 300

    def wait_for_menu(self):
        while not self.stopping:
            with self.library.lock:
                if not self.busy():
                    return True
            if self.job.get('running'):
                self.job = {**self.job, 'message':'Paused until the arcade and editor are idle.'}
            time.sleep(2)
        return False

    def tasks(self, force):
        lib = self.library
        checked = lib.state.get('media_checked', {})
        edits = lib.state.get('metadata', {})
        tasks = []
        now = time.time()
        for row in lib.rows().values():
            gid = row['id']
            game = lib.agent.views.games.get(gid)
            if not row['visible'] or not game:
                continue
            candidates = [kind for kind in FILES if kind not in edits.get(gid, {})
                          and (force or checked.get(gid, {}).get(kind, 0) <= now)]
            if not candidates:
                continue
            entry = entry_for(game)
            folder = lib.folder(row['system'])
            missing = [kind for kind in candidates if not exists(folder, entry.findtext(kind))]
            if missing:
                tasks.append((row, folder, missing))
        return tasks

    def run(self, force=False):
        lib = self.library
        if not self.wait_for_menu():
            return
        with lib.lock:
            revision = lib.state.get('revision')
            tasks = self.tasks(force)
            if not tasks and not force:
                self.job = dict(lib.state.get('media_result', {}))
                return
            self.job = dict(running=True, message='Checking for missing previews and manuals…')
        sources = Sources()
        checked, additions = {}, {}
        failures = 0
        for number, (row, folder, missing) in enumerate(tasks, 1):
            gid = row['id']
            roots = lib.media_roots(row, folder)
            for kind in missing:
                if not self.wait_for_menu():
                    return
                self.job = dict(running=True, message=f'Finding media · Game {number} of {len(tasks)}')
                try:
                    path = prepare(folder, row, kind, sources, roots, lib.uploads.encoder)
                    if path:
                        additions.setdefault(gid, {})[kind] = path
                    retry = 30 * 86400
                except Exception:
                    # A broken source must never prevent the other slot or game.
                    failures += 1
                    retry = 6 * 3600
                checked.setdefault(gid, {})[kind] = int(time.time()) + retry
        if not self.wait_for_menu():
            return
        with lib.lock:
            if self.busy() or lib.state.get('revision') != revision:
                # A selection or metadata edit won the race. Re-evaluate visibility,
                # reusing completed files without publishing a stale attachment.
                self.retry = self.retry or force
                self.wake.set()
                self.job = dict(running=True, message='Rechecking your updated library…')
                return
            counts = {kind:sum(kind in fields for fields in additions.values()) for kind in FILES}
            result = dict(checked=len(tasks), failed=failures, **counts)
            lib.save_media(additions, checked, result)
            self.job = result
