#!/usr/bin/env python3
"""Versioned deployments. Run as root; private configuration is supplied separately."""
import argparse
import datetime
import grp
import json
import os
from pathlib import Path
import pwd
import shutil
import subprocess
from arcaccess.common import atomic_json


def backup(path,folder):
    if path.exists():
        destination=folder/str(path).lstrip('/');destination.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(path,destination)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('role',choices=['pi','batocera'])
    parser.add_argument('--config',required=True)
    parser.add_argument('--skip-dependencies',action='store_true')
    args=parser.parse_args()
    if os.geteuid()!=0:raise SystemExit('Run installer with sudo/root.')
    source=Path(__file__).resolve().parent
    config=json.loads(Path(args.config).read_text())
    if len(bytes.fromhex(config['key']))!=32:raise SystemExit('Invalid machine key')
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    root=Path('/opt/arcade-access') if args.role=='pi' else Path('/userdata/system/arcade-access')
    saved=root/'backups'/stamp;saved.mkdir(parents=True,mode=0o700)
    release=root/'releases'/stamp
    shutil.copytree(source,release,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    if args.role == 'batocera':
        (release/'steam-bin'/'batocera-steam').chmod(0o755)
    current=root/'current';temporary=root/'current-next'
    if temporary.is_symlink():temporary.unlink()
    temporary.symlink_to(release,target_is_directory=True)
    os.replace(temporary,current)
    if args.role=='pi':
        user=pwd.getpwnam('arcade')
        data=Path('/var/lib/arcade-access');data.mkdir(exist_ok=True,mode=0o700);os.chown(data,user.pw_uid,user.pw_gid)
        settings=Path('/etc/arcade-access.json');backup(settings,saved)
        if not settings.exists():
            initial={'key':config['key'],'agent':config['agent'],'companion':config['companion']}
            if 'reader' in config:initial['reader']=config['reader']
            if 'admin_password_required' in config:initial['admin_password_required']=config['admin_password_required']
            atomic_json(settings,initial)
        os.chown(settings,0,user.pw_gid);os.chmod(settings,0o640)
        venv=root/'venv'
        if not venv.exists():subprocess.run(['python3','-m','venv','--system-site-packages',str(venv)],check=True)
        if not args.skip_dependencies:
            subprocess.run([str(venv/'bin/pip'),'install','-r',str(release/'requirements-pi.txt')],check=True)
            with open(root/'installed-requirements.txt','w') as handle:subprocess.run([str(venv/'bin/pip'),'freeze'],stdout=handle,check=True)
        service=Path('/etc/systemd/system/arcade-access.service');backup(service,saved)
        service.write_text('''[Unit]
Description=Arcade profiles, NFC cards, and admin panel
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=arcade
Group=arcade
SupplementaryGroups=gpio spi dialout
WorkingDirectory=/opt/arcade-access/current
ExecStart=/opt/arcade-access/venv/bin/python -u -m arcaccess.server
ExecStopPost=/opt/arcade-access/venv/bin/python /opt/arcade-access/current/arcaccess/touch_display.py --wake
Restart=on-failure
RestartSec=3
UMask=0077
Nice=10
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
ReadWritePaths=/var/lib/arcade-access

[Install]
WantedBy=multi-user.target
''')
        subprocess.run(['systemctl','daemon-reload'],check=True)
        subprocess.run(['systemctl','enable','arcade-access'],check=True)
        subprocess.run(['systemctl','restart','arcade-access'],check=True)
        panel=Path('/etc/arcade-display.env');backup(panel,saved)
        text=panel.read_text();lines=text.splitlines();lines=[('ARCADE_DISPLAY_URL=http://127.0.0.1:8088/panel' if l.startswith('ARCADE_DISPLAY_URL=') else l) for l in lines]
        panel.write_text('\n'.join(lines)+'\n')
        subprocess.run(['systemctl','restart','arcade-display'],check=True)
    else:
        settings=root/'config.json';backup(settings,saved)
        if not settings.exists():atomic_json(settings,{'key':config['key'],'enabled':False})
        boot=Path('/boot/postshare.sh');backup(boot,saved)
        mounts=Path('/proc/mounts').read_text().splitlines();readonly=any(line.split()[1]=='/boot' and 'ro' in line.split()[3].split(',') for line in mounts)
        if readonly:subprocess.run(['mount','-o','remount,rw','/boot'],check=True)
        try:
            text=boot.read_text() if boot.exists() else '#!/bin/sh\n'
            if '# BEGIN arcade-access' not in text:
                text+='\n# BEGIN arcade-access\nif [ "$1" = "start" ]; then\n  python3 /userdata/system/arcade-access/current/prepare_boot.py\nfi\n# END arcade-access\n'
                boot.write_text(text);os.chmod(boot,0o755)
        finally:
            if readonly:subprocess.run(['mount','-o','remount,ro','/boot'],check=True)
        companion=Path('/userdata/system/companion/src/touch_server.py');backup(companion,saved)
        text=companion.read_text()
        if 'companion_guard' not in text:
            marker='    server.Handler = make_handler(server.Handler, controls)'
            if marker not in text:raise SystemExit('Companion wrapper changed; inspect before installing guard.')
            text=text.replace(marker,marker+"\n    sys.path.insert(0, '/userdata/system/arcade-access/current')\n    from companion_guard import guarded\n    server.Handler = guarded(server.Handler)")
            companion.write_text(text)
        service=Path('/userdata/system/services/arcade_access');backup(service,saved)
        service.write_text('''#!/bin/sh
DAEMON=/userdata/system/arcade-access/current/run_agent.py
PIDFILE=/userdata/system/arcade-access/agent.pid
case "$1" in
  start)
    if [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then exit 0; fi
    python3 -u "$DAEMON" >>/userdata/system/logs/arcade-access.log 2>&1 &
    echo $! > "$PIDFILE"
    ;;
  stop)
    if [ -f "$PIDFILE" ]; then
      PID=$(cat "$PIDFILE")
      if [ -r "/proc/$PID/cmdline" ] && tr '\\0' ' ' < "/proc/$PID/cmdline" | grep -Fq "$DAEMON"; then kill "$PID"; fi
      rm -f "$PIDFILE"
    fi
    ;;
  restart) "$0" stop; sleep 1; "$0" start ;;
esac
''');os.chmod(service,0o755)
        subprocess.run(['batocera-services','enable','arcade_access'],check=True)
        subprocess.run([str(service),'restart'],check=True)
        subprocess.run(['/userdata/system/services/companion','restart'],check=True)
    print('Installed',args.role,'release',stamp,'in setup mode unless access was already enabled.')
    print('Backup:',saved)


if __name__=='__main__':main()
