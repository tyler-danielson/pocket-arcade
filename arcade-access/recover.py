#!/usr/bin/env python3
"""Local administrator recovery, intentionally unavailable over HTTP."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from arcaccess.common import atomic_json

parser=argparse.ArgumentParser(description='Recover the cabinet locally over SSH')
parser.add_argument('machine',choices=['pi','batocera'])
parser.add_argument('--reset-web',action='store_true',help='Pi only: require physical setup pairing again')
args=parser.parse_args()
if args.machine=='pi':
    from arcaccess.store import Store
    subprocess.run(['systemctl','stop','arcade-access'],check=True)
    store=Store('/var/lib/arcade-access/access.sqlite3')
    store.set('enforcement',False)
    if args.reset_web:
        store.set('admin_password',None)
        store.set('recovery_verified',False)
    store.audit('local_recovery')
    store.db.close()
    subprocess.run(['systemctl','start','arcade-access'],check=True)
    print('Pi access control disabled. The main arcade will restore its normal menu when connected.')
else:
    from arcaccess.views import Views
    # Stop the Pi service first if reachable, or it may renew its enabled policy.
    subprocess.run(['/userdata/system/services/arcade_access','stop'],check=True)
    path=Path('/userdata/system/arcade-access/config.json')
    config=json.loads(path.read_text());config['enabled']=False;atomic_json(path,config)
    views=Views()
    import urllib.request
    try:
        with urllib.request.urlopen('http://127.0.0.1:1234/runningGame',timeout=3) as response:
            running=json.load(response)
        if running.get('msg')!='NO GAME RUNNING':
            raise ValueError('Exit the current game before restoring the menu.')
        views.transition([],False,False)
    except Exception as error:
        print('Agent stopped and access disabled. Menu restore needs attention:',error,file=sys.stderr)
        sys.exit(1)
    print('Original menu restored. Keep the agent stopped until Pi access control is disabled.')
