# USB Free on a Raspberry Pi

The server uses Linux USB/IP to export selected devices. The helper manages inventory, identity checks, ownership records, and an nftables rule allowing one configured client IPv4 address. Optional Android debugging runs locally on the Pi through SSH.

The tested platform is a Pi 3 B+ with Raspberry Pi OS Lite 64-bit. Read [the kernel compatibility guide](compat/README.md) before using the tested Windows client on the affected kernel. Other combinations need their own verification.

## Install

Configure a lean Raspberry Pi OS installation, SSH access, and networking. Establish SSH host trust and key authentication from the client. Reserve the Pi and client IP addresses in the router.

From the `usb-bridge` directory on Windows, substitute your Pi hostname, operator account and the importing computer’s LAN IPv4 address.

```powershell
.\scripts\Deploy-Pi.ps1 -HostName encoder-pi.example -UserName arcade -ClientIp 192.0.2.20 -InstallPackages -WithoutAdb
```

Omit `-WithoutAdb` to install optional Pi-local Android debugging. `-WhatIf` previews deployment without connecting.

For a local installation, copy `pi/` to the Pi and run these commands from its parent directory as the intended operator.

```sh
bash pi/setup.sh check
sudo bash pi/setup.sh install --client-ip 192.0.2.20 --operator "$USER" --install-packages
```

`192.0.2.20` is a documentation address. Replace it before installing. The installer supports Raspberry Pi OS/Debian with systemd, nftables, and USB/IP modules. It does not install Windows drivers or select USB devices automatically. `--with-adb` is optional.

## Share and release a device

```sh
usb-free list --json
sudo usb-free share 1-1.2 --expected 0079:0006 --json
sudo usb-free unshare 1-1.2 --json
sudo usb-free check --json
```

Use actual bus IDs and VID:PID values from inventory. Sharing removes local ownership from the Pi. Hubs, network interfaces, ADB devices, and mounted/unassessed storage are protected; sensitive devices need explicit review and `--allow-sensitive` where supported.

For generic manual sharing, detach on the client and unshare before unplugging or changing devices. Linux USB/IP can retain an export match across unplugging. Bus IDs identify topology, not permanent device identity.

The separately configured cabinet service opts into `share --allow-replug`: a new device number is permitted only when saved vendor/product/serial match at the same reserved port. It keeps the current protection checks and records ownership before binding. Encoders without serial numbers are identified by their port/model. Its optional hub mode follows a unique configured hub between Pi sockets, resolving the encoders by their assigned sockets on that hub. See [Batocera setup](../batocera/README.md) for installation, restricted discovery access, migration, and cleanup limits.

## Operation and cleanup

```sh
systemctl status usb-free.service usb-free-firewall.service
sudo journalctl -u usb-free.service -n 40
sudo nft list table inet usb_free
```

Configuration is `/etc/usb-free/server.json`. To change client ownership, first release imports on the old client, update `client_ipv4`, and apply `sudo usb-free _firewall apply --json`. Keep USB/IP on a trusted LAN.

The helper tracks its own exports under `/run/usb-free`. Cleanup verifies both device ownership and the kernel match table. Unresolved or replaced ports retain their records and return an error. Explicitly unshare the inspected port, or reboot the Pi to clear retained kernel state. Generic shares are not restored at boot; the optional arcade service restores its configured encoders.

To remove the control plane, detach clients, disable/stop the optional `usb-free-arcade.service` if installed, then run `sudo bash pi/setup.sh remove`. The base uninstaller retains configuration and separately installed packages. The kernel correction has its own [rollback procedure](compat/README.md).

## Optional Android USB debugging

Enable USB debugging on the Android device and accept the Pi's host key. Keep its USB connection local to the Pi rather than exporting it over USB/IP. Use `usb-free adb-list --json` or the Windows application's Android tab. APK installation requires an authorized, selected USB device and an APK supplied by the operator. No network ADB listener is enabled by this setup.
