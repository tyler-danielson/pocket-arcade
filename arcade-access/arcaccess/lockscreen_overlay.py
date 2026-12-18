"""A small, input-transparent X11 noodle, driven only by the lock agent's pipe.

The child never reads input devices or changes focus. Its shaped window contains
only the drawing; a separate empty input shape leaves mouse/touch routing alone.
Loss of the parent's heartbeat hides it, and pipe EOF exits it.
"""
import ctypes as C
import json
import math
import os
import select
import signal
import sys
import time


HEARTBEAT = .7
FRAME_TIME = 1 / 25
MAX_LINE = 512


def command(raw):
    if len(raw) > MAX_LINE:
        raise ValueError('Overlay message too large')
    value = json.loads(raw)
    if not isinstance(value, dict) or type(value.get('visible')) is not bool:
        raise ValueError('Invalid overlay visibility')
    axes = []
    for key in ('x', 'y'):
        axis = value.get(key)
        if type(axis) not in (int, float) or not math.isfinite(axis):
            raise ValueError('Invalid overlay direction')
        axes.append(max(-1., min(1., axis)))
    pulse = value.get('pulse')
    if type(pulse) is not int or not 0 <= pulse <= 2**31 - 1:
        raise ValueError('Invalid overlay pulse')
    return {'visible': value['visible'], 'x': axes[0], 'y': axes[1], 'pulse': pulse}


class Feed:
    """Bound memory and age even if the parent stops or sends partial lines."""
    def __init__(self):
        self.buffer = b''
        self.updated = None
        self.value = {'visible': False, 'x': 0., 'y': 0., 'pulse': 0}

    def receive(self, data, now):
        self.buffer += data
        if len(self.buffer) > 4096:
            raise ValueError('Overlay pipe backlog too large')
        while b'\n' in self.buffer:
            line, self.buffer = self.buffer.split(b'\n', 1)
            self.value = command(line)
            self.updated = now
        if len(self.buffer) > MAX_LINE:
            raise ValueError('Overlay line too large')

    def visible(self, now):
        return bool(self.value['visible'] and self.updated is not None
                    and 0 <= now - self.updated <= HEARTBEAT)


class Noodle:
    """A fixed-length toy: no score, food, growth, failure, or goals."""
    def __init__(self, width, height):
        self.scale = max(.45, min(1.8, height / 1080))
        self.bounds = (.09 * width, .91 * width, .56 * height, .89 * height)
        self.points = [[width * .5 - n * 13 * self.scale, height * .71] for n in range(11)]
        self.facing = (1., 0.)
        self.pulse = None
        self.last_flash = -1e9
        self.flash_until = -1e9
        self.palette = 0

    def step(self, x, y, pulse, dt, now):
        if pulse != self.pulse:
            if self.pulse is not None and now - self.last_flash >= .5:
                self.last_flash, self.flash_until = now, now + .28
                self.palette = (self.palette + 1) % 3
            self.pulse = pulse
        magnitude = math.hypot(x, y)
        if magnitude > 1:
            x, y = x / magnitude, y / magnitude
        if math.hypot(x, y) < .15:
            return
        self.facing = (x / math.hypot(x, y), y / math.hypot(x, y))
        speed = 225 * self.scale * min(.1, max(0, dt))
        left, right, top, bottom = self.bounds
        self.points[0][0] = max(left, min(right, self.points[0][0] + x * speed))
        self.points[0][1] = max(top, min(bottom, self.points[0][1] + y * speed))
        for index in range(1, len(self.points)):
            previous, point = self.points[index - 1], self.points[index]
            dx, dy = point[0] - previous[0], point[1] - previous[1]
            distance = math.hypot(dx, dy)
            spacing = 13 * self.scale
            if distance > spacing:
                point[:] = [previous[0] + dx / distance * spacing,
                            previous[1] + dy / distance * spacing]

    def colors(self, now):
        normal = (0x78D8BD, 0xA1E5C2)
        return ((0xEAA9D7, 0xF4C1DE), (0xF0C67B, 0xF7DDA5),
                (0xA5BCED, 0xC4D2F6))[self.palette] if now < self.flash_until else normal


class Attributes(C.Structure):
    _fields_ = [(name, kind) for name, kind in (
        ('background_pixmap', C.c_ulong), ('background_pixel', C.c_ulong),
        ('border_pixmap', C.c_ulong), ('border_pixel', C.c_ulong),
        ('bit_gravity', C.c_int), ('win_gravity', C.c_int), ('backing_store', C.c_int),
        ('backing_planes', C.c_ulong), ('backing_pixel', C.c_ulong), ('save_under', C.c_int),
        ('event_mask', C.c_long), ('do_not_propagate_mask', C.c_long),
        ('override_redirect', C.c_int), ('colormap', C.c_ulong), ('cursor', C.c_ulong))]


def bind(library, name, result, *args):
    function = getattr(library, name)
    function.restype, function.argtypes = result, list(args)
    return function


class XOverlay:
    """X Shape 1.1 is mandatory: never substitute an opaque/intercepting window."""
    def __init__(self):
        self.x = C.CDLL('libX11.so.6')
        self.shape = C.CDLL('libXext.so.6')
        P, U, I = C.c_void_p, C.c_ulong, C.c_int
        signatures = {
            'XOpenDisplay': (P, C.c_char_p), 'XCloseDisplay': (I, P),
            'XDefaultScreen': (I, P), 'XRootWindow': (U, P, I),
            'XDisplayWidth': (I, P, I), 'XDisplayHeight': (I, P, I),
            'XDefaultDepth': (I, P, I),
            'XCreateWindow': (U, P, U, I, I, C.c_uint, C.c_uint, C.c_uint, I,
                              C.c_uint, P, U, C.POINTER(Attributes)),
            'XCreatePixmap': (U, P, U, C.c_uint, C.c_uint, C.c_uint),
            'XCreateGC': (P, P, U, U, P), 'XFreeGC': (I, P, P),
            'XFreePixmap': (I, P, U), 'XDestroyWindow': (I, P, U),
            'XStoreName': (I, P, U, C.c_char_p),
            'XSetForeground': (I, P, P, U),
            'XFillRectangle': (I, P, U, P, I, I, C.c_uint, C.c_uint),
            'XFillArc': (I, P, U, P, I, I, C.c_uint, C.c_uint, I, I),
            'XDrawArc': (I, P, U, P, I, I, C.c_uint, C.c_uint, I, I),
            'XMoveWindow': (I, P, U, I, I), 'XMapRaised': (I, P, U),
            'XUnmapWindow': (I, P, U), 'XRaiseWindow': (I, P, U),
            'XSetWindowBackgroundPixmap': (I, P, U, U), 'XClearWindow': (I, P, U),
            'XFlush': (I, P),
        }
        for name, signature in signatures.items():
            bind(self.x, name, *signature)
        bind(self.shape, 'XShapeQueryVersion', I, P, C.POINTER(I), C.POINTER(I))
        bind(self.shape, 'XShapeCombineRectangles', None, P, U, I, I, I, P, I, I, I)
        bind(self.shape, 'XShapeCombineMask', None, P, U, I, I, I, U, I)
        self.display = self.x.XOpenDisplay(os.environ.get('DISPLAY', ':0').encode())
        if not self.display:
            raise RuntimeError('Lock noodle cannot open the display')
        self.window = self.buffer = self.mask = 0
        self.gc = self.mask_gc = None
        self.mapped = False
        try:
            major, minor = I(), I()
            if (not self.shape.XShapeQueryVersion(self.display, C.byref(major), C.byref(minor))
                    or (major.value, minor.value) < (1, 1)):
                raise RuntimeError('Lock noodle requires input-transparent X Shape 1.1')
            screen = self.x.XDefaultScreen(self.display)
            self.width, self.height = (self.x.XDisplayWidth(self.display, screen),
                                       self.x.XDisplayHeight(self.display, screen))
            depth = self.x.XDefaultDepth(self.display, screen)
            if depth not in (24, 32) or self.width < 640 or self.height < 480:
                raise RuntimeError('Lock noodle requires a supported true-color display')
            self.noodle = Noodle(self.width, self.height)
            self.side = math.ceil(360 * self.noodle.scale)
            root = self.x.XRootWindow(self.display, screen)
            attributes = Attributes(background_pixel=0, override_redirect=1)
            self.window = self.x.XCreateWindow(self.display, root, 0, 0, self.side, self.side,
                                               0, 0, 1, None, (1 << 1) | (1 << 9), C.byref(attributes))
            self.x.XStoreName(self.display, self.window, b'Arcade Companion lock noodle')
            # An empty rectangle list really is empty; a None mask would reset
            # to the default full-window shape. Do both BEFORE the first map.
            for kind in (0, 2):  # ShapeBounding, ShapeInput
                self.shape.XShapeCombineRectangles(self.display, self.window, kind,
                                                   0, 0, None, 0, 0, 0)
            self.buffer = self.x.XCreatePixmap(self.display, self.window, self.side, self.side, depth)
            self.mask = self.x.XCreatePixmap(self.display, self.window, self.side, self.side, 1)
            self.gc = self.x.XCreateGC(self.display, self.buffer, 0, None)
            self.mask_gc = self.x.XCreateGC(self.display, self.mask, 0, None)
            self.x.XSetWindowBackgroundPixmap(self.display, self.window, self.buffer)
            self.x.XFlush(self.display)
        except BaseException:
            self.close()
            raise

    def circle(self, canvas, gc, x, y, radius, color):
        self.x.XSetForeground(self.display, gc, color)
        self.x.XFillArc(self.display, canvas, gc, round(x - radius), round(y - radius),
                        max(1, round(radius * 2)), max(1, round(radius * 2)), 0, 360 * 64)

    def hide(self):
        if self.mapped:
            self.x.XUnmapWindow(self.display, self.window)
            self.x.XFlush(self.display)
            self.mapped = False

    def draw(self, controls, dt, now):
        noodle = self.noodle
        noodle.step(controls['x'], controls['y'], controls['pulse'], dt, now)
        scale, half = noodle.scale, self.side // 2
        head = noodle.points[0]
        origin = (round(head[0] - half), round(head[1] - half))
        for canvas, gc in ((self.buffer, self.gc), (self.mask, self.mask_gc)):
            self.x.XSetForeground(self.display, gc, 0)
            self.x.XFillRectangle(self.display, canvas, gc, 0, 0, self.side, self.side)
        colors = noodle.colors(now)
        for index in reversed(range(len(noodle.points))):
            x, y = noodle.points[index]
            x, y = x - origin[0], y - origin[1]
            radius = (16 if index == 0 else 13 - index * .48) * scale
            self.circle(self.mask, self.mask_gc, x, y, radius + 2 * scale, 1)
            self.circle(self.buffer, self.gc, x, y, radius + 2 * scale, 0x304C60)
            self.circle(self.buffer, self.gc, x, y, radius, colors[index % 2])
        hx, hy = head[0] - origin[0], head[1] - origin[1]
        fx, fy = noodle.facing
        for side in (-1, 1):
            ex, ey = (hx + (fx * 7 - fy * side * 6) * scale,
                      hy + (fy * 7 + fx * side * 6) * scale)
            self.circle(self.buffer, self.gc, ex, ey, 6 * scale, 0xFFF9E9)
            self.circle(self.buffer, self.gc, ex + fx * 2 * scale, ey + fy * 2 * scale,
                        2.8 * scale, 0x263847)
        # A small cheek makes it look cheerfully ridiculous without extra motion.
        self.circle(self.buffer, self.gc, hx - fy * 10 * scale - fx * 2 * scale,
                    hy + fx * 10 * scale - fy * 2 * scale, 2.6 * scale, 0xF4A3B8)
        self.x.XMoveWindow(self.display, self.window, *origin)
        self.shape.XShapeCombineMask(self.display, self.window, 0, 0, 0, self.mask, 0)
        self.x.XClearWindow(self.display, self.window)
        if not self.mapped:
            self.x.XMapRaised(self.display, self.window)
            self.mapped = True
        self.x.XFlush(self.display)

    def close(self):
        if not self.display:
            return
        if self.window:
            self.x.XDestroyWindow(self.display, self.window)
        for gc in (self.gc, self.mask_gc):
            if gc:
                self.x.XFreeGC(self.display, gc)
        for pixmap in (self.buffer, self.mask):
            if pixmap:
                self.x.XFreePixmap(self.display, pixmap)
        self.x.XCloseDisplay(self.display)
        self.display = None


def run():
    feed, overlay = Feed(), XOverlay()
    descriptor = sys.stdin.fileno()
    os.set_blocking(descriptor, False)
    previous = next_frame = time.monotonic()
    try:
        while True:
            ready, _, _ = select.select([descriptor], [], [],
                                         max(0, next_frame - time.monotonic()))
            now = time.monotonic()
            if ready:
                data = os.read(descriptor, 4096)
                if not data:
                    return
                feed.receive(data, now)
            if not feed.visible(now):
                overlay.hide()
            elif now >= next_frame:
                overlay.draw(feed.value, now - previous, now)
            if now >= next_frame:
                previous, next_frame = now, now + FRAME_TIME
    finally:
        overlay.close()


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    run()
