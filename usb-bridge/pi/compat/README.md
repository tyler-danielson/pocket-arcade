# Pi 3 USB/IP compatibility correction

This correction targets **6.18.65+rpt-rpi-v8**, Raspberry Pi OS package **1:6.18.65-1+rpt1**, and the separately installed signed Windows **usbip-win2 0.9.8.1** client. It is a local compatibility patch, not an upstream released fix.

The Windows client deliberately sends `number_of_packets = -1` for non-isochronous requests, as documented by the USB/IP protocol. The Linux USB/IP host copies that value into its URB. The Pi's `dwc_otg` driver uses this field for allocation sizing even for non-isochronous endpoints. A negative count produces an undersized allocation. This can crash the kernel during controller attachment.

`noniso-packets.patch` converts the unused field to zero **only after the real endpoint has been identified as non-isochronous**. It leaves isochronous counts and their validation intact. It also logs the first normalization and adds a module version marker.

## Build and install

The build downloads six files from Raspberry Pi's exact release commit, verifies all SHA-256 digests, applies the patch without fuzz, and builds against installed matching headers. It does not install anything. Dependencies are `curl`, `patch`, `make`, GCC, and the matching kernel headers.

```sh
bash pi/compat/build.sh "$HOME"/usb-free-compat-rebuild
```

Detach and unshare all devices before installing. The installer requires the exact kernel, compatible module metadata, zero module references, and no kernel Oops in the current boot. Existing destination files cause it to stop for inspection.

```sh
sudo bash pi/compat/install-tested-module.sh "$HOME"/usb-free-compat-rebuild/usbip-host.ko
```

The original packaged module remains untouched. The corrected module lives at `/lib/modules/6.18.65+rpt-rpi-v8/updates/usb-free/usbip-host.ko`. The tested local build has SHA-256 `3b6805a29b4cbc8cbbe0a54e339f4a40a00a677cd267389bc75492c7399f8941`; build paths/compiler metadata may affect a fresh binary digest.

A systemd drop-in runs `/usr/local/libexec/usb-free-usbip-compat-check` before the server starts. If an OS kernel upgrade loads a module without the correction's version marker, USB Free refuses to start instead of silently restoring the incompatible path. Do not copy this binary into a different kernel's module directory. Review/rebuild for that kernel or verify an upstream fix first.

The custom module sets Linux's expected out-of-tree taint flag. Windows driver files and driver-signing policy are unchanged.

## Verify and undo

```sh
cat /sys/module/usbip_host/version
/sbin/modinfo -n usbip_host
sudo usb-free check --json
sudo journalctl -k -b --no-pager
```

Expected version: `usb-free-noniso-1`. Verify real controller input, detach/unshare, and reconnect after installation. The correction does not establish compatibility or performance for other USB device classes.

To remove it, first detach/unshare all devices and stop USB Free. Remove only these three installed files, run `sudo depmod -a`, and reload `usbip_host` or reboot:

- `/lib/modules/6.18.65+rpt-rpi-v8/updates/usb-free/usbip-host.ko`
- `/usr/local/libexec/usb-free-usbip-compat-check`
- `/etc/systemd/system/usb-free.service.d/20-usbip-compat.conf`

Run `sudo systemctl daemon-reload` after removing the drop-in. **Do not reconnect these Windows clients on the original affected driver:** removal restores the known crashing configuration. The ordinary USB Free uninstaller leaves this separately installed kernel correction in place; remove it separately if required.

## Provenance

- [Raspberry Pi release commit](https://github.com/raspberrypi/linux/commit/5eafcb4f0fe5b158f2c91895d337cbe93bc55cdb), tag `stable_20261127`; the installed Debian changelog names this exact commit.
- [usbip-win2's non-ISO sentinel](https://github.com/vadimgrn/usbip-win2/blob/55e1fa7f0c2157017b02dc1f3236e98169a535e4/include/usbip/proto.h) and [request construction](https://github.com/vadimgrn/usbip-win2/blob/55e1fa7f0c2157017b02dc1f3236e98169a535e4/drivers/ude/proto.cpp).
- [Linux USB/IP protocol](https://docs.kernel.org/usb/usbip_protocol.html).
- [Pi host-driver allocation](https://github.com/raspberrypi/linux/blob/5eafcb4f0fe5b158f2c91895d337cbe93bc55cdb/drivers/usb/host/dwc_otg/dwc_otg_hcd.c) and [enqueue path](https://github.com/raspberrypi/linux/blob/5eafcb4f0fe5b158f2c91895d337cbe93bc55cdb/drivers/usb/host/dwc_otg/dwc_otg_hcd_linux.c).
- [Related proposed upstream normalization](https://lkml.iu.edu/2608.3/02272.html) and [maintainer response](https://lkml.iu.edu/2609.2/19865.html). The mailing-list discussion is supporting evidence, not evidence of acceptance.

The patched Linux USB/IP source retains its upstream GPL-2.0-or-later licensing; `COPYING` contains the GPL version 2 text from GNU. This directory contains the patch, scripts and checksums. Build the module locally. The build script retrieves the pinned upstream sources and preserves the modified sources in the chosen build directory.
