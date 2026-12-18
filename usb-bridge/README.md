# USB over network for arcade controllers

Put the Raspberry Pi inside the cabinet and plug the joystick and button encoders into it. The Pi shares those USB devices over the LAN using USB/IP. The gaming computer sees USB controllers that you can map in EmulationStation or Windows. The bridge runs independently of the browser demo.

```text
Player 1 encoder ─┐
                  ├── Raspberry Pi ── USB/IP over LAN ── Batocera or Windows
Player 2 encoder ─┘
```

## Choose how to connect

| Setup | Start here | How it works |
| --- | --- | --- |
| Permanent Batocera cabinet | [Fixed ports](batocera/arcade.example.json) | Assign each player a USB path on the Pi. The two services share and reconnect the configured controllers automatically. |
| Removable Batocera control deck | [Movable hub](batocera/arcade.hub.example.json) | Leave the controllers in their assigned sockets on one hub. A restricted SSH command finds the hub after you move it to another Pi socket. |
| Windows gaming PC | [Windows manager](windows/README.md) | Build the desktop app with `USB-Free.cmd` and select the devices to share and attach. Install the signed usbip-win2 driver separately. |

The Pi exports individual controllers. Keep the hub itself on the Pi. Only one computer can use a given controller at a time. Stop automatic imports before switching computers.

## Set up a cabinet

1. Keep USB/IP on a trusted private network. Do not forward TCP port 3240 through your router. Reserve addresses for both machines. Throughout the examples, `192.0.2.10` represents the Pi and `192.0.2.20` represents the gaming computer. Substitute your own addresses and Pi login.
2. Follow the [Pi server guide](pi/README.md). Set `--client-ip` to the **gaming computer**. Run `usb-free list --json` on the Pi to find each encoder’s USB path and vendor/product ID. For Windows on a Pi 3, check the [kernel compatibility warning](pi/compat/README.md) before attaching anything.
3. For Batocera, use the [installation guide](batocera/README.md) to install the client, enable Pi auto-export and configure the importer. Copy your chosen example to `arcade.json`, set `host` to the **Pi** and replace the sample USB IDs. Use the same configuration on both systems. For hub mode, set up [SSH discovery](batocera/README.md#optional-movable-controller-hub) before starting the importer. For Windows, follow the [Windows instructions](windows/README.md) instead.
4. On Batocera, run the checks below and map the controls in EmulationStation. Test both sticks and buttons, reconnect the control deck, then try both players again. Some games only assign controllers at launch.

```sh
cd /userdata/system/usb-free
python3 client.py status
sdl2-jstest --list
python3 verify-input.py --seconds 30
```

On a [connected cabinet](../docs/cabinet.md), the [panel monitor](../arcade-access/arcaccess/controller_status.py) checks the Batocera status output against the local USB identities. If only one controller registers, compare `resolved_devices` with `ports` and check which socket each encoder uses. [Recovery instructions](batocera/README.md#status-release-and-recovery) cover service restarts, detaching and switching clients.

Keep your edited configuration, SSH keys, inventory, input reports and logs private. This folder includes examples and source code. Obtain the USB/IP client packages separately using the platform guides.

## Test without hardware

From this directory on Linux, run the Pi and Batocera unit tests and the integration tests with Python 3.11 or newer. The integration tests use temporary USB records to exercise the same status output that the panel reads.

```sh
python3 -m unittest discover -s pi/tests
python3 -m unittest discover -s batocera
python3 -m unittest discover -s tests
```

On Windows, run the script checks and the .NET Framework build from this directory. The build runs the protocol tests and a hidden startup check.

```powershell
.\tests\Test-Scripts.ps1
.\windows\build.ps1
```

The [project license](../LICENSE) covers original code. The [Linux patch](pi/compat/README.md#provenance) retains its upstream GPL-2.0-or-later terms.
