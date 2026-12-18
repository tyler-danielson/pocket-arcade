"""Short, non-focusing X11 cover for Steam's launch progress window."""
from pathlib import Path
import select
import sys
import time

import gi
gi.require_version('Gtk','3.0')
gi.require_version('Gdk','3.0')
from gi.repository import Gtk, Gdk, GdkPixbuf, GLib

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arcaccess.steam_library import SteamLibrary


def main(app):
    window = Gtk.Window(type=Gtk.WindowType.POPUP)
    window.set_title('Pocket Arcade • Starting game')
    window.set_accept_focus(False)
    window.set_focus_on_map(False)
    window.set_keep_above(True)
    display = Gdk.Display.get_default()
    monitor = display.get_primary_monitor() or display.get_monitor(0)
    area = monitor.get_geometry()
    window.move(area.x, area.y)
    window.set_default_size(area.width, area.height)
    theme = Gtk.CssProvider()
    theme.load_from_data(b"""
        window { background-color: #080f1c; }
        label { color: #eff6ff; font: bold 19px Sans; letter-spacing: 3px; }
        spinner { color: #61e6dc; min-width: 22px; min-height: 22px; }
    """)
    Gtk.StyleContext.add_provider_for_screen(window.get_screen(), theme, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    stack = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=40,
                    halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
    window.add(stack)
    try:
        art = SteamLibrary().artwork(app, wide=True)
        if art:
            picture = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(art), int(area.width*.57),
                                                             int(area.height*.55), True)
            stack.add(Gtk.Image.new_from_pixbuf(picture))
    except (OSError, GLib.Error):
        pass
    row = Gtk.Box(spacing=16, halign=Gtk.Align.CENTER)
    spinner = Gtk.Spinner()
    row.add(spinner)
    row.add(Gtk.Label(label='STARTING GAME'))
    stack.add(row)
    spinner.start()
    window.show_all()
    surface = window.get_window()
    surface.set_pass_through(True)
    surface.set_cursor(Gdk.Cursor.new_for_display(display, Gdk.CursorType.BLANK_CURSOR))
    # Expose a real Steam question if a game needs first-run attention. Never
    # accept it automatically. Pipe EOF also removes the cover on launcher exit.
    end = time.monotonic() + 18

    def refresh():
        if time.monotonic() >= end or select.select([sys.stdin], [], [], 0)[0]:
            Gtk.main_quit()
            return False
        surface.raise_()
        return True

    def ready():
        display.flush()
        sys.stdout.buffer.write(b'1')
        sys.stdout.buffer.flush()
        return False

    GLib.idle_add(ready)
    GLib.timeout_add(40, refresh)
    Gtk.main()


if __name__ == '__main__':
    main(sys.argv[1])
