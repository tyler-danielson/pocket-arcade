"""Isolate optional lock-screen decoration from controller and launch safety."""
import json
import logging
import os
from pathlib import Path
import subprocess
import sys
import threading
import time


class LockscreenPlay:
    def __init__(self, source, clock=time.monotonic, spawn=subprocess.Popen):
        self.source, self.clock, self.spawn = source, clock, spawn
        self.lock = threading.Lock()
        self.process = None
        self.retired = []
        self.generation = 0
        self.retry_after = 0
        self.stopped = threading.Event()

    def _retire(self, process):
        if process is None:
            return
        # No wait/flush: the pipe is unbuffered and shutdown cannot delay input.
        try:
            process.stdin.close()
        except OSError:
            pass
        try:
            process.kill()
        except OSError:
            pass
        with self.lock:
            self.retired.append(process)

    def hide(self):
        """Invalidate any in-flight frame/spawn before controls are released."""
        with self.lock:
            self.generation += 1
            process, self.process = self.process, None
        self._retire(process)

    def step(self):
        with self.lock:
            generation = self.generation
            self.retired = [p for p in self.retired if p.poll() is None]
        # Never hold the process lock while asking the authoritative agent.
        state = self.source()
        with self.lock:
            if generation != self.generation:
                return
            process = self.process
        if not state.get('visible'):
            self.hide()
            return
        if process is not None and process.poll() is not None:
            self.hide()
            self.retry_after = self.clock() + 5
            return
        if process is None:
            if self.clock() < self.retry_after:
                return
            # Process creation is outside all locks, including the agent lock.
            process = self.spawn([sys.executable, str(Path(__file__).with_name('lockscreen_overlay.py'))],
                                 stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, bufsize=0,
                                 close_fds=True, env={**os.environ, 'DISPLAY': ':0'})
            try:
                os.set_blocking(process.stdin.fileno(), False)
            except OSError:
                self._retire(process)
                raise
            with self.lock:
                canceled = generation != self.generation or self.stopped.is_set()
                if not canceled:
                    self.process = process
            if canceled:
                self._retire(process)
                return
        raw = (json.dumps(state, separators=(',', ':')) + '\n').encode()
        if len(raw) > 256:
            raise ValueError('Oversized lock-screen frame')
        with self.lock:
            if generation != self.generation or process is not self.process:
                return
            # A sub-PIPE_BUF nonblocking write is atomic. Never queue old motion.
            if os.write(process.stdin.fileno(), raw) != len(raw):
                raise OSError('Partial lock-screen frame')

    def worker(self):
        try:
            while not self.stopped.is_set():
                try:
                    self.step()
                except (OSError, ValueError, TypeError) as error:
                    self.hide()
                    self.retry_after = self.clock() + 5
                    logging.warning('Lock-screen decoration unavailable: %s', error)
                self.stopped.wait(.05)
        finally:
            self.hide()

    def stop(self):
        self.stopped.set()
        self.hide()
