# Pocket Arcade

Pocket Arcade is a companion to [Batocera](https://batocera.org/). Browse your library and launch games from a virtual arcade or a touchscreen.

Walk through a little arcade with a friend, find a cabinet and pick a game. Or head out onto Maple Street, ride the bus across Harbor Town and browse consoles by the TVs at home.

Running a cabinet with the gaming PC in another room? The optional [USB over network bridge](usb-bridge/) lets you plug arcade sticks and buttons into a Raspberry Pi and use them on Batocera or Windows over your LAN.

![Two players exploring a room of arcade cabinets](docs/arcade.webp)

## Try it in a browser

On GitHub, select **Code → Download ZIP** and extract the archive. Open [Pocket-Arcade-Isometric-Prototype.html](pocket-arcade/Pocket-Arcade-Isometric-Prototype.html) from the extracted folder. Keep the files together. The browser demo includes 84 cabinets, with sample titles repeated to fill the rooms. You can try it without a ROM collection, Blender or a cabinet.

For the **admin panel and companion screen**, run this command from the extracted folder with Python 3.11 or newer.

```sh
python demo.py
```

On systems where Python is called `python3`, use `python3 demo.py`. Open any of these pages on the same computer.

| Demo | What to try |
| --- | --- |
| [Walkable arcade](http://127.0.0.1:8877/play/) | Head into a themed room, pick a game, then take the exit into town. |
| [Admin panel](http://127.0.0.1:8877/admin) | Sign in with the temporary password printed in the terminal. Open Profiles and change which games a sample player can see. |
| [Companion screen](http://127.0.0.1:8877/panel) | Try the touchscreen layout and browse the sample player’s library. |

The admin and companion share a temporary database. Stop the demo with Ctrl+C to discard changes. The walkable demo has its own sample catalog. Real game launches, synchronized maps, videos and cabinet controls require a configured system.

## Take a walk

| Action | Keyboard or mouse |
| --- | --- |
| Move player one | Arrow keys or WASD |
| Move player two | IJKL |
| Inspect a cabinet, use a bus stop or choose a menu item | Enter or E |
| Back out or skip a bus ride | Escape |
| Look around | Drag the scene, then scroll to zoom |
| Return to the players | Select **Find me** or start walking |

Look for small **EXIT** markings on the floor at doorways. In the arcade and console house, follow the stair arrows up from the basement or down from the second floor to reach the street exit on the main floor. Doors open as you approach.

When you choose **Walk To** on the kiosk map, both visitors use the sidewalks and marked crosswalks. They wait together for the walking figure to light up. If the countdown is too short, they wait for the next WALK signal. Wander mode follows the same rules. You can still cross freely when you take control.

For longer **Walk To** trips, the kiosk compares walking the whole way with taking one bus. It checks the sidewalk routes to and from the stops, including detours to marked crossings. It considers a ride for walks of about 15 seconds or more if it can save at least 8 seconds of walking. The estimate excludes waiting and riding time.

Both visitors walk to the stop, wait together, board one at a time and walk from the arrival stop to your selection. No button press is needed. Some Wander trips use the same sequence. With reduced motion enabled these trips stay on foot. Move a stick or use **Stop walking** to take over. Manual bus rides and **Jump To** are still available.

The town map opens **Route** once the visitors are outside. Mint dots show the remaining walk, including the stretch after a bus ride. The gold bus route follows the streets between stops. The bus icon moves around each turn and the line fades behind it. You can browse another district and tap **Route** to return. For room trips, the floor map follows the visitors up and down the stairs.

**Wander** shows the same live routes automatically. Watch the visitors pause at a neighborhood stop, ride back into town and walk to the next destination. Indoors, the dots lead through rooms and stair halls. Taking control clears the Wander route.

To try the snow in the browser demo, append `?season=winter&weather=snow` to the page address and head outside. Both players and pedestrians leave footprints. Cars and buses press tracks into the snow, and fresh snow gradually fills them in.

Grab the red shovel just right of the arcade doors with **Select**, **E** or **Enter**. Walk to push a pile, then press **Back** or **B** three times to build a snowman. Player two can use **U** and **O** or the second controller. Watch the orange plows clear the streets and the snow gradually cover them again. See the [winter guide](pocket-arcade/SNOW.md) for details.

![A bus waits at a light as a pedestrian crosses Maple Street](docs/crossing.webp)

## Build a cabinet

The [cabinet guide](docs/cabinet.md) covers the Batocera launcher, companion display, optional NFC access and service layout. The desktop demo is the easiest place to start before changing a working machine.

![The sample admin dashboard with game library, profiles and cards](docs/admin.jpg)

| Folder | What's inside |
| --- | --- |
| [pocket-arcade](pocket-arcade/) | Canvas renderer, floor plans, controller input, routing, weather, signal timing and Blender generators |
| [arcade-access](arcade-access/) | Web admin, touchscreen interface, permissions, profiles, game library and Batocera agent |
| [cabinet-companion](cabinet-companion/) | EmulationStation events, marquee service and control maps |
| [arcade-display](arcade-display/) | Raspberry Pi kiosk, Android companion source and cabinet touch controls |
| [usb-bridge](usb-bridge/) | USB/IP server for the Pi, automatic Batocera imports, movable controller hub support and Windows manager source |

## Make it your own

See [the development guide](docs/development.md) to customize the town or cabinet art and run the tests. Bug reports with reproduction steps, a browser version and a screenshot from the demo are welcome. Leave addresses, real profiles, card IDs, logs and backups out of public issues.

This community edition uses fictional locations, new title panels and sample data. Supply your own games and media. The original code is available under the [MIT license](LICENSE). The optional [Linux USB/IP compatibility patch](usb-bridge/pi/compat/) retains its upstream [GPL-2.0-or-later license](usb-bridge/pi/compat/COPYING). Game names identify compatible titles. Third-party games, logos, trademarks and media are outside the MIT license.

## Support Pocket Arcade

<a href="https://buymeacoffee.com/tylerdanielson"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" width="196" height="55"></a>
