#!/usr/bin/env bash
# Installs USB Free's control plane only when the explicit `install` action is used.
set -euo pipefail

source_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
action="${1:-check}"
if (($#)); then shift; fi
client_ip=""
operator=""
with_adb=0
install_packages=0
port=3240

usage() {
    cat <<'USAGE'
USB Free Raspberry Pi setup

  bash setup.sh check
  sudo bash setup.sh install --client-ip CLIENT_IPV4 --operator PI_USER \
      [--with-adb] [--install-packages] [--port 3240]
  sudo bash setup.sh remove

check makes no configuration changes. install creates a foreground USB/IP
service and a dedicated nftables allow-list for one client IPv4 address.
No USB device is selected or shared automatically. --with-adb adds local
ADB access for the existing non-root operator; it does not enable TCP ADB.
remove releases USB Free's current shares and removes its services/rules;
it retains /etc/usb-free/server.json and leaves packages and user groups alone.
USAGE
}

if [[ "$action" == "--help" || "$action" == "-h" || "$action" == "help" ]]; then
    usage
    exit 0
fi

while (($#)); do
    case "$1" in
        --client-ip) [[ $# -ge 2 ]] || { usage; exit 2; }; client_ip="$2"; shift 2 ;;
        --operator) [[ $# -ge 2 ]] || { usage; exit 2; }; operator="$2"; shift 2 ;;
        --port) [[ $# -ge 2 ]] || { usage; exit 2; }; port="$2"; shift 2 ;;
        --with-adb) with_adb=1; shift ;;
        --install-packages) install_packages=1; shift ;;
        *) echo "Unknown argument: $1" >&2; usage; exit 2 ;;
    esac
done

fail() { echo "USB Free: $*" >&2; exit 1; }
[[ "$action" == "check" || "$action" == "install" || "$action" == "remove" ]] || { usage; exit 2; }
[[ "$(uname -s)" == "Linux" ]] || fail "Run this script on the Raspberry Pi running Linux."
[[ -r /etc/os-release ]] || fail "Cannot identify this Linux distribution."
# /etc/os-release is a system-owned operating-system configuration file.
# shellcheck disable=SC1091
. /etc/os-release
[[ "${ID:-}" == "debian" || "${ID:-}" == "raspbian" ]] || fail "This installer supports Raspberry Pi OS/Debian; detected ${ID:-unknown}."

if [[ "$action" == "check" ]]; then
    command -v python3 >/dev/null || fail "python3 is required (sudo apt-get install python3)."
    exec python3 "$source_dir/usb_free.py" check
fi

[[ "$EUID" -eq 0 ]] || fail "Run $action with sudo."
command -v systemctl >/dev/null || fail "This package requires systemd."
[[ -d /run/systemd/system ]] || fail "systemd must be running on the Pi."

for owned_path in /usr/local/lib/usb-free /usr/local/bin/usb-free /etc/usb-free /etc/usb-free/server.json \
    /etc/systemd/system/usb-free.service /etc/systemd/system/usb-free-firewall.service \
    /etc/udev/rules.d/70-usb-free-adb.rules; do
    [[ ! -L "$owned_path" ]] || fail "Refusing symbolic-link destination: $owned_path"
done

marker=/usr/local/lib/usb-free/.usb-free-owned
if [[ "$action" == "remove" ]]; then
    [[ -f "$marker" ]] || fail "No USB Free ownership marker; nothing was removed."
    /usr/local/bin/usb-free _release-managed --json
    systemctl disable --now usb-free.service
    systemctl stop usb-free-firewall.service
    systemctl disable usb-free-firewall.service 2>/dev/null || true
    rm -f -- /etc/systemd/system/usb-free.service /etc/systemd/system/usb-free-firewall.service
    rm -f -- /etc/udev/rules.d/70-usb-free-adb.rules
    rm -f -- /usr/local/bin/usb-free /usr/local/lib/usb-free/usb_free.py "$marker"
    rmdir -- /usr/local/lib/usb-free 2>/dev/null || true
    rm -f -- /run/usb-free/shares.json /run/usb-free/control.lock
    rmdir -- /run/usb-free 2>/dev/null || true
    systemctl daemon-reload
    udevadm control --reload-rules
    echo "Removed USB Free. Configuration, packages, and operator groups were retained."
    exit 0
fi

[[ -n "$client_ip" ]] || fail "--client-ip is required; use the importing computer's IPv4 address, not a subnet."
[[ "$port" =~ ^[0-9]{1,5}$ ]] || fail "--port must be between 1024 and 65535."
port=$((10#$port))
((port >= 1024 && port <= 65535)) || fail "--port must be between 1024 and 65535."
if [[ "$with_adb" -eq 1 ]]; then
    [[ "$operator" =~ ^[a-z_][a-z0-9_-]*\$?$ ]] || fail "--with-adb requires a valid existing --operator username."
    id "$operator" >/dev/null 2>&1 || fail "Operator $operator does not exist; create it with Raspberry Pi Imager."
    [[ "$(id -u "$operator")" -ne 0 ]] || fail "The ADB operator must be a non-root user."
fi

packages=(python3 usbip usbutils hwdata nftables kmod iproute2)
if [[ "$with_adb" -eq 1 ]]; then
    packages+=(adb android-sdk-platform-tools-common)
fi
if [[ "$install_packages" -eq 1 ]]; then
    apt-get update
    apt-get install --no-install-recommends -y "${packages[@]}"
fi
for executable in python3 usbip usbipd nft modprobe ss; do
    command -v "$executable" >/dev/null || fail "Missing $executable. Review and rerun with --install-packages."
done
if [[ "$with_adb" -eq 1 ]]; then
    command -v adb >/dev/null || fail "Missing adb. Review and rerun with --install-packages."
    command -v udevadm >/dev/null || fail "udevadm is required for Android USB permissions."
fi
python3 - "$client_ip" <<'PY'
import ipaddress, sys
try:
    value = ipaddress.IPv4Address(sys.argv[1])
    assert not (value.is_unspecified or value.is_multicast or value.is_loopback or str(value) == "255.255.255.255")
except (ValueError, AssertionError):
    raise SystemExit("--client-ip must be one client IPv4 address, not a subnet or wildcard")
PY
modprobe --dry-run usbip_host >/dev/null || fail "This kernel has no usbip_host module; install matching kernel modules or use current Raspberry Pi OS Lite."

[[ ! -e /usr/local/bin/usb-free || -f "$marker" ]] || fail "An unrelated /usr/local/bin/usb-free exists."
[[ ! -e /usr/local/lib/usb-free || -f "$marker" ]] || fail "An unowned /usr/local/lib/usb-free directory exists."
for unit in usb-free.service usb-free-firewall.service; do
    [[ ! -e "/etc/systemd/system/$unit" || -f "$marker" ]] || fail "An unowned $unit already exists."
done

# Stop only our existing service before updating it. An unrelated listener is a conflict.
if systemctl is-active --quiet usb-free.service; then
    systemctl stop usb-free.service
fi
if systemctl is-active --quiet usb-free-firewall.service; then
    systemctl stop usb-free-firewall.service
fi
[[ -z "$(ss -H -ltn "sport = :$port")" ]] || fail "TCP $port is already in use. Leave the other service alone or choose --port."

install -d -o root -g root -m 0755 /usr/local/lib/usb-free /etc/usb-free
install -o root -g root -m 0644 "$source_dir/usb_free.py" /usr/local/lib/usb-free/usb_free.py
printf '%s\n' 'USB Free schema 1' > "$marker"
chmod 0644 "$marker"
cat > /usr/local/bin/usb-free <<'SH'
#!/bin/sh
exec /usr/bin/python3 /usr/local/lib/usb-free/usb_free.py "$@"
SH
chmod 0755 /usr/local/bin/usb-free
if [[ -f /etc/usb-free/server.json ]]; then
    cp -p -- /etc/usb-free/server.json "/etc/usb-free/server.json.backup.$(date -u +%Y%m%dT%H%M%S).$$"
fi
python3 - "$client_ip" "$port" "$operator" "$with_adb" <<'PY'
import json, os, sys, tempfile
config = {"schema_version": 1, "client_ipv4": sys.argv[1], "port": int(sys.argv[2]),
          "operator": sys.argv[3] or None, "with_adb": sys.argv[4] == "1"}
with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir="/etc/usb-free", delete=False) as output:
    json.dump(config, output, indent=2)
    output.write("\n")
    temporary = output.name
os.chmod(temporary, 0o644)
os.replace(temporary, "/etc/usb-free/server.json")
PY
install -o root -g root -m 0644 "$source_dir/usb-free.service" /etc/systemd/system/usb-free.service
install -o root -g root -m 0644 "$source_dir/usb-free-firewall.service" /etc/systemd/system/usb-free-firewall.service
if [[ "$with_adb" -eq 1 ]]; then
    getent group plugdev >/dev/null || groupadd --system plugdev
    usermod -a -G plugdev "$operator"
    install -o root -g root -m 0644 "$source_dir/70-usb-free-adb.rules" /etc/udev/rules.d/70-usb-free-adb.rules
    udevadm control --reload-rules
    udevadm trigger --subsystem-match=usb --action=change
fi

# Validate our table before publishing it. This never flushes the system ruleset.
/usr/local/bin/usb-free _firewall apply --json
systemctl daemon-reload
systemctl enable usb-free.service
systemctl start usb-free.service
/usr/local/bin/usb-free check --json
echo "USB Free is ready on TCP $port for $client_ip; no USB devices are shared yet."
if [[ "$with_adb" -eq 1 ]]; then
    echo "Open a NEW SSH login as $operator for plugdev membership, then run: usb-free adb-list --json"
    echo "Enable USB debugging and approve this Pi on the Android device."
fi
