# Cabinet integration

Start with [the desktop demo](../README.md). It uses a disposable profile store and never launches an emulator. The hardware code targets a dedicated Batocera machine with X11 and a Raspberry Pi running the access service. It is an integration project for people comfortable administering both systems. A single-command desktop demo does not install these services.

## How the pieces fit

| Component | Role |
| --- | --- |
| Batocera and EmulationStation | Own the installed games and emulator launches. The companion reads selection and game events. |
| Cabinet companion | The service on port 8099 provides metadata, artwork, events and controls. [Control maps](../cabinet-companion/data/controls.json) supply system defaults and per-game overrides. |
| Batocera agent | The agent on port 8098 applies the current profile, mediates launches and exposes the walkable selector on loopback port 8100. |
| Raspberry Pi | The access service on port 8088 hosts the web admin, touchscreen panel, profile database and optional card reader. |
| Companion display | The Pi kiosk opens the local panel. A configured tablet can display game information, controls and maps. |
| [USB over network](../usb-bridge/) | A Pi next to the controls shares the USB encoders with Batocera or Windows. The Batocera agent reports connected controllers to the panel. |

In a connected session, selecting a game sends its library ID to the agent. The agent checks access before launch. The touchscreen can request a walk or a jump to a game, floor or destination. The walkable demo has no connection to this control path.

## Connect controllers over the network

If your controls are wired to a Pi, follow the [USB/IP setup guide](../usb-bridge/README.md) before mapping inputs in EmulationStation. Choose fixed ports for a permanent cabinet or hub mode if you move your control deck between Pi sockets. On Batocera, run `python3 /userdata/system/usb-free/client.py status` and confirm each encoder appears. The [controller monitor](../arcade-access/arcaccess/controller_status.py) uses this same command to check the imports. Locally plugged controllers need no bridge.

## Prepare a test machine

Take a restorable backup of your installation first. The hardware installers write system services, boot hooks and EmulationStation event scripts. Review those files against your OS version and existing customizations. Keep the cabinet and the Pi on a private network. The HTTP endpoints are intended for local use. Do not publish them through a router or public tunnel.

1. Confirm that your controllers and games work in EmulationStation on their own. Check that the local EmulationStation API is available. The browser launcher expects X11, `xdotool` and the `org.chromium.Chromium` Flatpak.
2. Stage the contents of [cabinet-companion](../cabinet-companion/) under `/userdata/system/companion` on Batocera. Review [install.sh](../cabinet-companion/deploy/install.sh) and its uninstall script. The [touch adapter](../arcade-display/batocera/install_controls.py) takes the staged `arcade-display` directory as its argument and expects the base service to exist first.
3. Stage the contents of [pocket-arcade](../pocket-arcade/) as a versioned directory under `/userdata/system/pocket-arcade/releases/`. The launcher looks for the HTML file under `/userdata/system/pocket-arcade/current/`. Point `current` at the selected release. The separate `enabled` marker in the parent directory controls kiosk startup. Keep it absent until the other services work.
4. The [Pi kiosk](../arcade-display/pi/) uses a local `arcade` service account, Cage, Chromium, a PAM configuration and `/etc/arcade-display.env`. Adapt display rotation and output to your screen. The access installer expects the display service and environment file to be in place. PIN access can be used without a card reader.
5. Review [the access installer](../arcade-access/install.py). It has separate `batocera` and `pi` roles and accepts `--config` with a path to a private JSON file. Both roles need the same freshly generated 32-byte key in hex. Generate it locally with `python -c "import secrets; print(secrets.token_hex(32))"`. The Pi also needs `agent` and `companion` URLs pointing at your cabinet on ports 8098 and 8099. Choose reachable endpoints for your own network and check listener bindings. Leave admin password protection enabled.
6. Open the Pi admin first, pair from the local screen, set an admin password and recovery PIN, refresh the catalog and test with a limited profile. Check a permitted launch, a denied launch, the exit path and recovery before enabling unattended use. The [recovery tool](../arcade-access/recover.py) and the previous release should remain accessible outside the launcher.

Keep deployment JSON, keys, backups, the Pi database, ROMs, saves, recordings and artwork for your own library outside the checkout. Publishing the repository does not require opening any network ports. The optional Android build expects your own signing configuration. No signing key or preconfigured APK is included.

## Troubleshooting

- **The browser shows sample games.** A standalone file uses the sample catalog. The installed selector connects through the agent on loopback port 8100.
- **The map is missing a location.** The launcher and Pi validate destination IDs. Update both from the same revision.
- **The reader is unavailable.** Use a PIN while setting up the optional hardware dependencies. The agent and display can be developed independently.
- **There are no gameplay videos.** Supply your own preview media. Cabinets can display title panels and cover art without clips.
