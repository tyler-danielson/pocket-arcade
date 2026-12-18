"""Original Pi touchscreen backlight, leased only by its local panel page."""
import argparse
from pathlib import Path
import threading
import time


BACKLIGHT = Path('/sys/class/backlight/10-0045')
DRIVER = 'rpi_touchscreen_attiny'
HEARTBEAT_TIMEOUT = 5.0


class Backlight:
    """No caller-supplied path or brightness: only the verified original panel."""
    def read(self):
        if ((BACKLIGHT/'device/driver').resolve(strict=True).name != DRIVER
                or (BACKLIGHT/'type').read_text().strip() != 'raw'):
            raise OSError('Unsupported touchscreen backlight')
        maximum = int((BACKLIGHT/'max_brightness').read_text())
        value = int((BACKLIGHT/'brightness').read_text())
        if not 1 <= maximum <= 65535 or not 0 <= value <= maximum:
            raise ValueError('Invalid touchscreen brightness range')
        return maximum, value

    def write(self, value):
        maximum, current = self.read()  # Recheck identity immediately before writing.
        if type(value) is not int or not 0 <= value <= maximum:
            raise ValueError('Invalid touchscreen brightness')
        if value != current:
            (BACKLIGHT/'brightness').write_text(str(value) + '\n')


class TouchDisplay:
    """Missing/stale page heartbeats fail awake; requests never affect game policy."""
    def __init__(self, backend=None, clock=time.monotonic):
        self.backend, self.clock = backend or Backlight(), clock
        self.lock = threading.RLock()
        self.available = False
        self.awake = True
        self.restore_level = None
        self.maximum = None
        self.heartbeat = None
        self.started = False
        self.closed = False
        self.stopped = threading.Event()

    def _wake(self):
        maximum, current = self.backend.read()
        self.maximum = maximum
        if current:
            self.restore_level = current
        if self.restore_level is None:
            self.restore_level = maximum
        self.restore_level = max(1, min(maximum, self.restore_level))
        if not current:
            self.backend.write(self.restore_level)
        self.available, self.awake = True, True

    def _recover(self):
        try:
            self._wake()
        except (OSError, ValueError):
            # No repeated logging on Windows, Batocera, or a missing Pi panel.
            self.available, self.awake = False, True

    def start(self):
        with self.lock:
            if not self.started and not self.closed:
                self.started = True
                self._recover()
            return self.status()

    def request(self, awake):
        if type(awake) is not bool:
            raise ValueError('Choose whether the touchscreen is awake.')
        with self.lock:
            if self.closed:
                return self.status()
            self.start()
            self.heartbeat = self.clock()
            if not self.available:
                self._recover()
            if self.available and awake != self.awake:
                try:
                    if awake:
                        self._wake()
                    else:
                        maximum, current = self.backend.read()
                        self.maximum = maximum
                        if current:
                            self.restore_level = current
                        self.backend.write(0)
                        self.awake = False
                except (OSError, ValueError):
                    self._recover()
            return self.status()

    def tick(self):
        with self.lock:
            if self.closed:
                return
            if not self.available:
                self._recover()
            elif not self.awake and (self.heartbeat is None
                                    or self.clock() - self.heartbeat > HEARTBEAT_TIMEOUT):
                self._recover()

    def status(self):
        with self.lock:
            return {'available': self.available, 'awake': self.awake}

    def worker(self):
        self.start()
        try:
            while not self.stopped.wait(.5):
                self.tick()
        finally:
            self.stop()

    def stop(self):
        self.stopped.set()
        with self.lock:
            self.closed = True
            self._recover()


def main():
    parser = argparse.ArgumentParser(description='Restore the physical Pi touchscreen backlight.')
    parser.add_argument('--wake', action='store_true', required=True)
    parser.parse_args()
    # Also safe after a killed service: zero brightness falls back to the panel's
    # own maximum. Missing/unsupported hardware is deliberately a successful no-op.
    TouchDisplay().start()


if __name__ == '__main__':
    main()
