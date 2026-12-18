"""Run the three local demos with a temporary database and no cabinet."""
import runpy
import secrets
import sys
from pathlib import Path

if __name__ == '__main__':
    root = Path(__file__).resolve().parent
    if len(sys.argv) != 1:
        raise SystemExit('Run python demo.py without arguments.')
    sys.dont_write_bytecode = True
    sys.argv.extend(['--panel-state', 'menu'])
    runpy.run_path(str(root / 'arcade-access' / 'tests' / 'preview.py'),
                   init_globals={'demo_root': root / 'pocket-arcade',
                                 'demo_password': secrets.token_urlsafe(14)},
                   run_name='__main__')
