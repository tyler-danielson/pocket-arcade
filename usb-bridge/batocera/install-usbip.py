#!/usr/bin/env python3
"""Extract the verified upstream USB/IP client into Batocera's userdata tree."""
import hashlib
import io
from pathlib import Path
import sys
import tarfile

SHA256 = "be228a73880cb3d3f55a136e7985ad3cdc4d475b08f48aae4b08a2f57f0914b0"
SOURCE = "https://security.debian.org/debian-security/pool/updates/main/l/linux/usbip_2.0+6.1.192-3_amd64.deb"


def install(package, destination):
    data = Path(package).read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("USB/IP Debian package SHA-256 does not match")
    if data[:8] != b"!<arch>\n":
        raise ValueError("Invalid Debian ar archive")
    offset, payload = 8, None
    while offset + 60 <= len(data):
        header = data[offset:offset + 60]
        if header[58:60] != b"`\n":
            raise ValueError("Invalid ar member")
        name = header[:16].decode("ascii").strip().rstrip("/")
        size = int(header[48:58])
        if name.startswith("data.tar"):
            payload = data[offset + 60:offset + 60 + size]
        offset += 60 + size + size % 2
    if payload is None:
        raise ValueError("Missing package payload")
    root = Path(destination)
    wanted = {
        "usr/sbin/usbip": ("bin/usbip", 0o755),
        "usr/share/doc/usbip/copyright": ("vendor/usbip-copyright", 0o644),
    }
    extracted = set()
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:*") as archive:
        for member in archive:
            name = member.name.removeprefix("./")
            if name not in wanted:
                continue
            if not member.isfile():
                raise ValueError("Unexpected non-file package member")
            relative, mode = wanted[name]
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            content = archive.extractfile(member).read()
            if target.exists() and target.read_bytes() != content:
                raise ValueError(f"Refusing to overwrite a different file: {target}")
            target.write_bytes(content)
            target.chmod(mode)
            extracted.add(name)
    if extracted != set(wanted):
        raise ValueError("Missing expected package files")
    print("Verified and installed Debian USB/IP client 2.0+6.1.192-3")


if __name__ == "__main__":
    install(sys.argv[1], sys.argv[2])
