"""Physical controls for the Batocera browser home only.

joydev can hold a stale direction across an exclusive menu grab. Read the
current evdev state of the two configured gamepads, in USB Free order. No
event injection, device grabs or changes to emulator controls.
"""
import json
import time

from .input_guard import CLIENT, LinuxInput


class HomePads:
    def __init__(self, backend=None, clock=time.monotonic):
        self.backend = backend or LinuxInput()
        self.clock = clock
        self.next_scan = 0
        self.handles = {}
        self.ready = set()

    def _drop(self, index):
        handle, _ = self.handles.pop(index)
        self.ready.discard(index)
        self.backend.release(handle)

    def close(self):
        for index in list(self.handles):
            self._drop(index)
        self.next_scan = 0

    def _refresh(self):
        self.next_scan = self.clock() + 1
        targets = self.backend.targets().values()
        for index in (0, 1):
            matches = [item for item in targets if item['station'] == index]
            target = matches[0] if len(matches) == 1 else None
            if index in self.handles:
                if self.handles[index][1] == target:
                    continue
                self._drop(index)
            if target:
                try:
                    handle = self.backend.open_verified(target)
                    self.handles[index] = (handle, target)
                except OSError:
                    continue

    def sample(self):
        values = [None, None]
        if self.clock() >= self.next_scan:
            try:
                self._refresh()
            except (OSError, ValueError, KeyError, TypeError):
                self.close()
                self.next_scan = self.clock() + 1
                return values
        for index, (handle, _) in list(self.handles.items()):
            try:
                self.backend.drain(handle)
                state = self.backend.play(handle)
            except OSError:
                self._drop(index)
                continue
            # DragonRise buttons BTN_TRIGGER through BTN_BASE6 are 0..11.
            buttons = sum(1 << (key-288) for key in state['buttons'] if 288 <= key < 300)
            if index not in self.ready:
                if state['x'] or state['y'] or buttons:
                    continue
                self.ready.add(index)
            values[index] = [state['x'], state['y'], buttons]
        return values


def stream(handler, view):
    """One local EventSource. Drop stale controls on focus loss or game launch."""
    handler.connection.settimeout(2)
    handler.send_response(200)
    handler.send_header('Content-Type', 'text/event-stream')
    handler.send_header('Cache-Control', 'no-store')
    handler.send_header('Connection', 'close')
    handler.end_headers()
    pads = HomePads()
    previous, heartbeat = None, 0
    agent = view.agent
    try:
        while True:
            active = (agent.home and agent.home.browsing() and not agent.playing
                      and not agent.registered and not agent.transitioning)
            if active:
                value = pads.sample()
                if any(pad and any(pad) for pad in value):
                    view.pad_activity = view.clock()
                    # The separate event monitor cannot see exclusively held pads.
                    agent.last_input = agent.clock()
            else:
                pads.close()
                value = [None, None]
            now = time.monotonic()
            if value != previous or now >= heartbeat:
                data = json.dumps(value, separators=(',', ':'))
                handler.wfile.write(('data: ' + data + '\n\n').encode())
                previous, heartbeat = value, now + .3
            time.sleep(.012 if active else .15)
    except OSError:
        pass  # The home screen was closed or reloaded.
    finally:
        pads.close()
