# Windows client

USB Free is a native x64 Windows Forms application for the .NET Framework 4.8 runtime. OpenSSH provides its Pi control connection. The USB/IP import driver and CLI are supplied separately by [usbip-win2](https://github.com/vadimgrn/usbip-win2/releases); the tested version is `0.9.8.1`.

## Connect

1. Prepare the Pi using `../pi/README.md`, allowing this Windows computer's LAN IPv4 address. Review the Pi kernel correction for the tested hardware.
2. Install the upstream signed usbip-win2 x64 package and follow its reboot instructions.
3. Open the extracted `usb-bridge` folder and run `USB-Free.cmd`. The launcher builds the executable if needed.
4. In **Setup & driver**, select the installed `usbip.exe` and run **Check driver**. The check verifies CLI options and accesses the actual virtual controller.
5. Enter the Pi hostname/address, username, and optional SSH private-key path. Establish trusted, noninteractive SSH login first.
6. In **On the Pi**, inspect inventory and explicitly share the intended device. In **Shared USB**, select it and connect it to Windows.
7. Disconnect the Windows port and unshare on the Pi when finished. For ordinary manual sharing, do this before unplugging or replacing a device.

Background privileged Pi operations use `sudo -n`; the app does not store sudo passwords or add sudoers rules. Windows devices still need their normal device-specific drivers. A physical USB device can be imported by one client at a time; stop Batocera's automatic client before switching ownership to Windows.

## Android (ADB)

The optional Android tab lists actual Pi-local ADB states through SSH. Enable debugging and authorize the Pi on the Android device. Keep that device local to the Pi.

**Install an APK** asks for an authorized device and local file, then launches `scripts/Install-AndroidApk.ps1` in a visible terminal. Read its completion result; opening a terminal alone is not an installation success. The uploader handles one APK, not split APK/APKM/XAPK bundles.

## Build and verify

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File windows/build.ps1
```

The build uses the installed 64-bit .NET Framework compiler, runs core tests including a localhost TCP discovery exchange, and performs an offscreen desktop startup check. It does not contact a Pi or install a driver during those tests.

Settings are saved only through **Save settings**, under `%LOCALAPPDATA%\UsbFree\settings.xml`. They contain endpoint/preferences and key paths, not passwords or private-key contents. They are not part of the repository.

The client uses USB/IP device-list framing and usbip-win2 CLI commands including `port`, `attach`, and `detach`. It requires the `--once` and `--receive-mode` options available in the tested driver release. See the upstream [CLI](https://github.com/vadimgrn/usbip-win2/blob/master/userspace/usbip/usbip.cpp) and [Linux USB/IP protocol](https://docs.kernel.org/usb/usbip_protocol.html).
