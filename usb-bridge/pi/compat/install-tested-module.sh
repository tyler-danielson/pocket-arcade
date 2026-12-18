#!/bin/bash
# Install a locally built, separately verified module for this exact Pi kernel.
set -euo pipefail
kernel=6.18.65+rpt-rpi-v8
version=usb-free-noniso-1
root=$(cd -- "$(dirname -- "$0")" && pwd)
test "$(id -u)" = 0 || { echo 'Run as root.' >&2; exit 1; }
test "$#" = 1 || { echo 'Usage: sudo bash install-tested-module.sh /absolute/path/usbip-host.ko' >&2; exit 1; }
module=$(realpath -- "$1")
test -f "$module"
test "$(uname -r)" = "$kernel" || { echo 'Kernel differs from the verified target; refusing.' >&2; exit 1; }
test "$(/sbin/modinfo -F version "$module")" = "$version"
test "$(/sbin/modinfo -F usb_free_compat "$module")" = non_iso_packets_v1
test "$(/sbin/modinfo -F vermagic "$module")" = "$(/sbin/modinfo -F vermagic usbip_host)"
test "$(cat /sys/module/usbip_host/refcnt)" = 0 || { echo 'Detach and unshare all USB devices first.' >&2; exit 1; }
test "$(( $(cat /proc/sys/kernel/tainted) & 128 ))" = 0 || { echo 'Recover the Pi from its kernel fault first.' >&2; exit 1; }
target=/lib/modules/$kernel/updates/usb-free/usbip-host.ko
guard=/usr/local/libexec/usb-free-usbip-compat-check
dropin=/etc/systemd/system/usb-free.service.d/20-usbip-compat.conf
for destination in "$target" "$guard" "$dropin"; do
    test ! -e "$destination" || { echo "Already exists: $destination; inspect before replacing." >&2; exit 1; }
done
systemctl stop usb-free.service
rollback() {
    rm -f -- "$target" "$guard" "$dropin"
    /sbin/depmod -a "$kernel"
    systemctl daemon-reload
    /sbin/modprobe usbip_host || true
    systemctl start usb-free.service || true
}
trap rollback ERR
install -d -m 0755 "$(dirname "$target")" "$(dirname "$guard")" "$(dirname "$dropin")"
install -m 0644 "$module" "$target"
install -m 0755 "$root/usb-free-usbip-compat-check" "$guard"
cat > "$dropin" <<'EOF'
[Unit]
StartLimitIntervalSec=60
StartLimitBurst=3

[Service]
ExecStartPre=/usr/local/libexec/usb-free-usbip-compat-check
EOF
/sbin/depmod -a "$kernel"
test "$(/sbin/modinfo -n usbip_host)" = "$target"
/sbin/modprobe -r usbip_host
/sbin/modprobe usbip_host
systemctl daemon-reload
systemctl start usb-free.service
"$guard"
trap - ERR
sha256sum "$target"
usb-free check --json
