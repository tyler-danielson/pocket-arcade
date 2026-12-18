# Development guide

## Local setup

Use Python 3.11+ for the local demo and Node 22+ for the JavaScript tests. The browser loads the checked-in artwork directly. The Python preview uses only the standard library. Hardware adapters are optional.

Run these commands from the repository root in a shell that expands wildcards.

```sh
node --test --test-concurrency=3 pocket-arcade/*.test.js
node --test arcade-access/tests/test_*.js
python -B -m unittest discover -s arcade-access/tests -p test_admin_access.py
```

In PowerShell, pass the files to Node explicitly.

```powershell
$gameTests = (Get-ChildItem pocket-arcade -Filter '*.test.js').FullName
node --test --test-concurrency=3 $gameTests
$panelTests = (Get-ChildItem arcade-access/tests -Filter 'test_*.js').FullName
node --test $panelTests
python -B -m unittest discover -s arcade-access/tests -p test_admin_access.py
```

Some integration tests rely on Linux facilities such as symlinks, process groups or device interfaces. Use a throwaway Linux development environment for the wider hardware suite. The demo does not need these facilities.

## First changes to try

1. Edit the sample catalog in [isometric-catalog.js](../pocket-arcade/isometric-catalog.js). The last section repeats entries to exercise room layouts. Adjust the sample count there before adding another genre.
2. Swap a title panel in [marquees](../pocket-arcade/isometric-assets/marquees/). Names correspond to keys in the [machine manifest](../pocket-arcade/isometric-assets/machines/manifest.js). The community images are simple title treatments. Use artwork you have permission to share.
3. Change a shop in [isometric-town.js](../pocket-arcade/isometric-town.js). The plan, navigation mesh, doors and kiosk share destination IDs. Update [the destination list](../arcade-access/arcaccess/town.py) when adding a new one.
4. Tune an intersection in [isometric-signals.js](../pocket-arcade/isometric-signals.js). Each light has a stop bar on a traffic route. Walkers check the remaining time before stepping off the curb. Test both directions, a turning shuttle and a pedestrian arriving near the end of the countdown.

## Artwork

The [art directory](../pocket-arcade/art/) contains Python generators for Blender. Use a fresh background session and work on a copy. Some generators replace files in the asset directory and create local scene libraries. For example, from `pocket-arcade` with Blender 5.2 and FFmpeg on the path, run

```sh
blender -b --factory-startup -P art/build_traffic.py
```

Individual files document their own model and render modes. The runtime uses pre-rendered WebP and PNG art. Keep the sprite anchors and transparent margins intact. Original scene libraries, third-party marquees, box scans and gameplay clips are excluded.

## Before sharing changes

Review the staged file list, the diff and any images. Keep keys, machine settings, backups, profile exports, card data, game lists and recordings outside the checkout. A test fixture should be invented from scratch. Never copy a cabinet database into a bug report.
