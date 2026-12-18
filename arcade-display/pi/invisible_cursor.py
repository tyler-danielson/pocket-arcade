"""A private transparent cursor theme for the touchscreen's Cage session.

CSS hides Chromium's pointer, but Cage can keep its own default pointer visible
before the browser receives a pointer-enter event. Configure the compositor too.
No system-wide cursor setting or other user's browser is changed.
"""
import os
from pathlib import Path
import re
import struct


THEME = 'ArcadeInvisible'
ALIASES = frozenset('''
default left_ptr arrow top_left_arrow right_ptr center_ptr X_cursor
pointer hand hand1 hand2 openhand closedhand grab grabbing
text xterm vertical-text watch wait progress left_ptr_watch half-busy
move fleur all-scroll all-resize cross crosshair cell tcross
not-allowed forbidden no-drop crossed_circle dnd-none
help question_arrow context-menu alias copy link dnd-copy dnd-link dnd-move
zoom-in zoom-out e-resize w-resize n-resize s-resize ew-resize ns-resize
ne-resize nw-resize se-resize sw-resize nesw-resize nwse-resize
col-resize row-resize h_double_arrow v_double_arrow bd_double_arrow fd_double_arrow
size_all size_bdiag size_fdiag size_hor size_ver
top_side bottom_side left_side right_side top_left_corner top_right_corner
bottom_left_corner bottom_right_corner top_tee bottom_tee left_tee right_tee
sb_h_double_arrow sb_v_double_arrow sb_left_arrow sb_right_arrow sb_up_arrow sb_down_arrow
based_arrow_down based_arrow_up boat bogosity box_spiral circle clock coffee_mug
cross_reverse diamond_cross dot dotbox double_arrow draft_large draft_small draped_box
exchange gobbler gumby heart icon iron_cross leftbutton middlebutton rightbutton
ll_angle lr_angle man mouse pencil pirate plus rtl_logo sailboat shuttle sizing
spider spraycan star target trek ul_angle umbrella ur_angle
'''.split())


def cursor_bytes():
    """One fully transparent ARGB pixel in the documented Xcursor file format."""
    image_type, nominal_size, image_offset = 0xfffd0002, 24, 28
    return (struct.pack('<4sIII', b'Xcur', 16, 0x10000, 1)
            + struct.pack('<III', image_type, nominal_size, image_offset)
            + struct.pack('<9I', 36, image_type, nominal_size, 1, 1, 1, 0, 0, 0)
            + struct.pack('<I', 0))


def _write_if_changed(path, value):
    if path.exists() and path.read_bytes() == value:
        return
    temporary = path.with_name(path.name + '.new')
    temporary.write_bytes(value)
    os.chmod(temporary, 0o644)
    temporary.replace(path)


def configure(environment=None, root=None, system_cursors=Path('/usr/share/icons/Adwaita/cursors')):
    """Prepare user-owned files, then set only this process's inherited theme."""
    environment = os.environ if environment is None else environment
    root = Path(root) if root is not None else Path.home() / '.local/share/arcade-display/icons'
    folder = root / THEME
    cursors = folder / 'cursors'
    cursors.mkdir(parents=True, exist_ok=True)
    names = set(ALIASES)
    # Include the platform's legacy/hash aliases too; copy no artwork or pixels.
    if system_cursors.is_dir():
        names.update(p.name for p in system_cursors.iterdir()
                     if re.fullmatch(r'[A-Za-z0-9_-]{1,80}', p.name))
    raw = cursor_bytes()
    for name in names:
        _write_if_changed(cursors / name, raw)
    _write_if_changed(folder / 'index.theme', b'[Icon Theme]\nName=Arcade Invisible\n')
    # An isolated default fallback prevents a missing alias choosing a visible
    # system theme. Standard Xcursor shape aliases above cover fallback requests.
    fallback = root / 'default'
    fallback.mkdir(exist_ok=True)
    _write_if_changed(fallback / 'index.theme', ('[Icon Theme]\nInherits=' + THEME + '\n').encode())
    environment.update(XCURSOR_THEME=THEME, XCURSOR_PATH=str(root), XCURSOR_SIZE='24')
    return root
