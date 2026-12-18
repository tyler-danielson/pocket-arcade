#!/usr/bin/env python3
"""Fail-closed pre-launch check, then exec the original launcher with the original ROM."""
import json
import os
from pathlib import Path
import sys
from arcaccess.common import RPC
from arcaccess.steam_library import app_for_launcher
from arcaccess.steam_session import ENABLED, owner


def steam_environment(path, env):
    """Scope the resident launcher to this authorized Steam shortcut and its descendants."""
    if not ENABLED.is_file() or not owner():
        return
    app = app_for_launcher(path)
    folder = Path(__file__).resolve().parent/'steam-bin'
    if app and os.access(folder/'batocera-steam', os.X_OK):
        env['ARCADE_STEAM_APP'] = app
        env['PATH'] = str(folder) + os.pathsep + env.get('PATH', os.defpath)


def rewrite_args(args, original):
    result = list(args)
    if result.count('-rom') != 1:
        raise ValueError('Invalid ROM argument')
    index = result.index('-rom')+1
    if index >= len(result):
        raise ValueError('Missing ROM argument')
    result[index] = original
    return result


def main():
    if len(sys.argv) < 6 or sys.argv[1] != '--system-key' or sys.argv[3] != '--':
        return 1
    config = json.loads(Path('/userdata/system/arcade-access/config.json').read_text())
    system, args = sys.argv[2], sys.argv[4:]
    try:
        path = args[args.index('-rom')+1]
        if args[args.index('-system')+1] != system:
            raise ValueError('System mismatch')
        response = RPC('http://127.0.0.1:8098',config['key']).call('/authorize',
            {'system':system,'path':path,'pid':os.getpid()},timeout=3)
        args = rewrite_args(args,response['path'])
        command = json.loads(Path('/userdata/system/arcade-access/commands.json').read_text())[system]
        if system == 'steam':
            steam_environment(response['path'], os.environ)
        os.execvp(command[0], command+args)
    except (ValueError, OSError, KeyError, IndexError) as error:
        print('Arcade access: launch blocked. Use the touchscreen to unlock.',file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
