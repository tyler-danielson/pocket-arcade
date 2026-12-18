"""Mount the Games share separately from Batocera's local ROMs and saves."""
import ipaddress
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading


ROOT = Path('/userdata/system/arcade-access')
MOUNT = Path('/run/arcade-library')
LOCK = threading.Lock()


def address(server, share):
    host = ipaddress.IPv4Address(server)
    if not host.is_private or host.is_loopback or not re.fullmatch(r'[A-Za-z0-9_.-]+', share):
        raise ValueError('Expected a private NAS address and share name.')
    return f'//{host}/{share}'


def mounted(source):
    for line in Path('/proc/self/mounts').read_text().splitlines():
        device, folder, filesystem, options = line.split()[:4]
        if folder == str(MOUNT):
            if device != source or filesystem != 'cifs' or 'ro' not in options.split(','):
                raise ValueError('A different volume is mounted at the library path.')
            return True
    return False


def attach(source, credentials):
    if mounted(source):
        return
    MOUNT.mkdir(mode=0o700, exist_ok=True)
    if MOUNT.is_symlink() or any(MOUNT.iterdir()):
        raise ValueError('The library mount point is occupied.')
    # Negotiate the newest common SMB dialect instead of forcing 3.0.
    options = f'credentials={credentials},ro,nosuid,nodev,noexec,nounix,soft,iocharset=utf8'
    try:
        subprocess.run(['/sbin/mount.cifs', source, str(MOUNT), '-o', options],
                       check=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=18)
    except (OSError, subprocess.SubprocessError):
        raise ValueError('Cannot mount the Games share. Check the NAS and its read permissions.') from None
    if not mounted(source):
        raise ValueError('The read-only Games mount could not be verified.')


def connect(root=ROOT):
    with LOCK:
        try:
            settings = json.loads((root/'nas-source.json').read_text())
        except FileNotFoundError:
            raise ValueError('Connect the NAS using the Windows setup tool.') from None
        attach(address(settings['server'], settings['share']), root/'nas.credentials')
        return MOUNT


def private_file(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        temp.write(data.encode('utf8'))
    return Path(temp.name)


def setup(server, share):
    """One-time private SSH input. Never log or return either field."""
    source = address(server, share)
    if mounted(source):
        raise ValueError('This share is already mounted. No sign-in changes made.')
    fields = json.loads(sys.stdin.buffer.read(8192).decode('utf-8-sig'))
    user, password = fields['username'], fields['password']
    if not all(isinstance(f, str) and f and not any(c in f for c in '\r\n\0') for f in [user, password]):
        raise ValueError('Both sign-in fields are required.')
    creds = private_file(ROOT/'nas.credentials', f'username={user}\npassword={password}\n')
    try:
        attach(source, creds)
        os.replace(creds, ROOT/'nas.credentials')
        config = ROOT/'nas-source.json'
        os.replace(private_file(config, json.dumps(dict(server=server, share=share))), config)
    finally:
        creds.unlink(missing_ok=True)


if __name__ == '__main__':
    try:
        setup(*sys.argv[1:])
    except (OSError, KeyError, TypeError, ValueError):
        sys.exit('NAS connection failed. Check the share, account and read permission.')
    print('Read-only NAS mount verified.')
