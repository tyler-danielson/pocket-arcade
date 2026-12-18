# Arcade controllers on Batocera

The Pi exports configured encoders, and Batocera imports them as ordinary USB controllers. This client was verified on Batocera 43.1 x86_64 with its existing `vhci_hcd` kernel module. Runtime files live in persistent `/userdata`; the operating-system root filesystem is not modified.

## Prepare the Pi

Install the base server using `../pi/README.md`, with **Batocera's LAN IPv4** as the allowed client. Verify `sudo usb-free check --json`. Identify the intended encoders using `usb-free list --json`; share the devices, not their hub. Review the kernel compatibility guide for the tested Pi release.

## Install the Batocera client

Copy the contents of this directory to `/userdata/system/usb-free/` on Batocera. Copy `arcade.example.json` to `arcade.json`, then edit the Pi address, physical bus IDs, and expected VID:PID values. The example address `192.0.2.10` is for documentation only. Your edited `arcade.json` is ignored by Git.

Download Debian's amd64 package [usbip_2.0+6.1.192-3_amd64.deb](https://security.debian.org/debian-security/pool/updates/main/l/linux/usbip_2.0+6.1.192-3_amd64.deb) and copy it to Batocera. Its SHA-256 is:

```text
be228a73880cb3d3f55a136e7985ad3cdc4d475b08f48aae4b08a2f57f0914b0
```

Check the download against this pinned digest. The installer extracts only the client and its copyright notice. A later repository update may remove this pinned package; review a replacement and its metadata instead of bypassing the checksum.

On Batocera:

```sh
cd /userdata/system/usb-free
python3 install-usbip.py /path/to/usbip_2.0+6.1.192-3_amd64.deb .
ldd bin/usbip
python3 -m unittest -v test_client
mkdir -p /userdata/system/services
install -m 0755 usb_free_arcade /userdata/system/services/usb_free_arcade
batocera-services enable usb_free_arcade
batocera-services start usb_free_arcade
python3 client.py status
```

The tested Batocera runtime resolves the client libraries without adding packages. A missing `/usr/share/misc/usb.ids` warning affects human-readable names; numeric identity checks and attachment still work.

## Enable Pi auto-export

Copy the same edited `arcade.json` to the Pi. Run these commands from the `usb-bridge` directory on the Pi.

```sh
sudo install -o root -g root -m 0644 /path/to/arcade.json /etc/usb-free/arcade.json
sudo install -o root -g root -m 0755 pi/arcade_autoshare.py /usr/local/libexec/usb-free-arcade-autoshare.py
sudo install -o root -g root -m 0644 pi/usb-free-arcade.service /etc/systemd/system/usb-free-arcade.service
sudo systemctl daemon-reload
sudo systemctl enable --now usb-free-arcade.service
```

The base helper must be this release's version, including `share --allow-replug`. Each configured port is checked for the expected USB identity. A new device number after reconnecting is allowed only when saved vendor/product/serial match. Encoders without serial numbers rely on their reserved port/model; moving them to another port requires editing configuration.

The Batocera service checks every five seconds and reattaches missing configured devices. Separate Pi and Batocera reboots passed automatic reconnection of both tested encoders. Reserve network addresses in your router and test physical controls in the intended games.

## Optional movable controller hub

Use `arcade.hub.example.json` instead of the fixed-port example to move the whole controller hub between Pi USB sockets. Set the hub's VID:PID and each controller's direct socket number (`hub_port`), keeping devices in player order. Keep each controller plugged into its assigned hub socket. Both encoders must be present with the expected identities. The Pi refuses to choose between multiple hubs of the configured model. Encoders and hubs without serial numbers cannot be uniquely distinguished from identical replacements.

Install the updated `pi/arcade_autoshare.py` on the Pi and `client.py` plus `verify-input.py` on Batocera. Copy the same hub configuration to both machines. The old `busid` configuration remains available; do not mix `busid` and `hub_port` selectors.

Hub mode also requires a dedicated SSH discovery key on Batocera. For the tested Dropbear client, generate an Ed25519 key with `dropbearkey -t ed25519 -f /userdata/system/usb-free/discovery/id_dropbear`. Protect its directory with mode 0700 and its private key with mode 0600, and copy only its **public** key to the Pi operator's `authorized_keys`. Restrict that key to the Batocera address and the read-only resolver:

```text
restrict,from="192.0.2.20",command="/usr/bin/python3 /usr/local/libexec/usb-free-arcade-autoshare.py --resolve" ssh-ed25519 PUBLIC_KEY usb-free-hub-discovery
```

Replace the sample address and public key. Set `discovery.user` to the Pi operator. Pin the Pi's verified SSH host key in the configured `known_hosts_file`, under the same Pi IPv4 address as `host`; do not disable host-key checking. With `discovery.client: "dropbear"`, this file must end in `/.ssh/known_hosts`; the importer gives the discovery process its own isolated home directory. Use a literal IP/key line, not a hashed hostname. With an OpenSSH client, use `discovery.client: "openssh"` and an OpenSSH-format private key instead. Both modes require noninteractive authentication and strict host-key verification.

The resolver reads the Pi's configuration and live USB topology without sharing devices or changing settings. No new network listener is installed. Batocera checks the returned hub and ordered controller paths as well as the exported/local device identities before attachment.

When migrating from fixed ports, stop the Batocera importer **before** changing its configuration, stop Pi auto-export, then explicitly unshare the inspected old controller ports. Back up and replace the configuration and scripts, enable the restricted discovery key, and start Pi auto-export followed by Batocera's importer. Portable mode deliberately does not take over manually shared devices without an ownership receipt.

On reconnect, the importer restores the pair in configured socket order. Some games choose controller assignments only at launch; test both players after reconnecting and restart the game if needed. Status includes `resolved_devices` showing the current Pi paths. Runtime ownership receipts are separate from the saved configuration and must not be deleted while their imports/exports remain active.

The pinned Pi kernel can retain an absent port's USB/IP match after unplugging. The service keeps failed cleanup records, reports them, and can still reconnect at a new verified location or return to the old location. Previously used locations remain reserved until cleanup succeeds or the Pi reboots. This feature does not replace or relax the kernel compatibility guard.

## Status, release, and recovery

On Batocera:

```sh
batocera-services status usb_free_arcade
python3 /userdata/system/usb-free/client.py status
sdl2-jstest --list
tail /userdata/system/usb-free/logs/client.log
batocera-services stop usb_free_arcade
batocera-services start usb_free_arcade
```

Stopping the client detaches only the configured imports. `batocera-services disable usb_free_arcade` prevents its startup. Stopping the Pi auto-export service stops future auto-sharing; the base server still owns existing exports until they are released.

To switch back to Windows, stop/disable the Batocera service, stop/disable Pi `usb-free-arcade.service`, change `/etc/usb-free/server.json` `client_ipv4` to Windows, and apply `sudo usb-free _firewall apply --json`. Then use the Windows app to select the encoders.

`verify-input.py --seconds 300` observes the configured controllers without taking input away from games. Move both axes and press at least two buttons on each side. It requires substantial X/Y travel and ignores unused-axis jitter. Both tested encoders share an SDL GUID; matching physical joystick orientation avoids needing different axis maps for otherwise identical controllers.
