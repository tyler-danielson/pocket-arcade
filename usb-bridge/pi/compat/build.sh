#!/bin/bash
# Build only; this does not load or install a kernel module.
set -euo pipefail
kernel=6.18.65+rpt-rpi-v8
commit=5eafcb4f0fe5b158f2c91895d337cbe93bc55cdb
script_dir=$(cd -- "$(dirname -- "$0")" && pwd)
test "$#" = 1 || { echo 'Usage: bash build.sh /absolute/path/to/new-build-directory' >&2; exit 1; }
test "$(uname -r)" = "$kernel" || { echo 'This correction is pinned to a different kernel.' >&2; exit 1; }
test -r "/lib/modules/$kernel/build/Module.symvers"
build_dir=$(realpath -m -- "$1")
test ! -e "$build_dir" || { echo 'Choose a new build directory.' >&2; exit 1; }
mkdir -m 0755 -- "$build_dir"
cd -- "$build_dir"
for file in stub_dev.c stub_main.c stub_rx.c stub_tx.c stub.h usbip_common.h; do
    curl --proto '=https' --tlsv1.2 --fail --silent --show-error --location --max-time 60 \
        "https://raw.githubusercontent.com/raspberrypi/linux/$commit/drivers/usb/usbip/$file" -o "$file"
done
sha256sum -c "$script_dir/upstream.sha256"
patch --batch --fuzz=0 -p1 < "$script_dir/noniso-packets.patch"
cat > Makefile <<'EOF'
obj-m += usbip-host.o
usbip-host-y := stub_dev.o stub_main.o stub_rx.o stub_tx.o
EOF
make -C "/lib/modules/$kernel/build" M="$build_dir" -j2 modules
test "$(/sbin/modinfo -F version "$build_dir/usbip-host.ko")" = usb-free-noniso-1
sha256sum "$build_dir/usbip-host.ko"
echo "Built $build_dir/usbip-host.ko; nothing has been installed or loaded."
