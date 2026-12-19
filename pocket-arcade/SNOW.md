# Winter in Pocket Arcade

Walk out of the arcade and look for a red shovel with a gold chevron just to the right of the front doors. There are also shovels near the console house, in parks and along neighborhood sidewalks.

| Action | Player one | Player two |
| --- | --- | --- |
| Pick up or put down a shovel | Select, E or Enter | Second controller action button or U |
| Push snow | Walk with the stick, WASD or arrows | Walk with the second stick or IJKL |
| Build one snowman layer while holding a shovel | Back or B | Second controller Back button or O |
| Throw a snowball during a nearby fight, empty-handed | Back or B | Second controller Back button or O |

## Build together

Stand in open snow and tap Back once to pack a base, again for the middle and twig arms, then once more for the head, scarf and hat. Either player can finish a nearby snowman. Each stage uses snow from the ground, starting with the tallest part of a pile. If the ground is bare, push in another load or wait for fresh snow.

The base is solid as soon as you pack it. Steer around it when walking by hand. Both players in Wander and Walk To will find a way around, and neighbors will step aside on the sidewalk. If a path is too narrow, neighbors stop short of the snowman. Leave doorways, bus stops and crosswalks clear when choosing a spot.

Up to 32 snowmen can stay in town during the session. They survive visits indoors and disappear when the snow clears or the page reloads.

Walk into an existing mound to shift it. Try turning across the end of a path to push the pile to one side. When you're standing at a door or bus stop, that interaction takes priority. Step away to put down the shovel. Each player can carry a different shovel. Going indoors returns a carried shovel to its stand.

For the local HTML demo, append `?season=winter&weather=snow` to the page address. In winter, clear skies leave snow on the ground. Rain or a change to a snow-free season clears the tools and snow. The reduced-motion setting keeps shoveling available while suppressing flying powder, falling flakes and decorative tracks.

## Watch the neighbors

On a snowy day, follow the sidewalk from the arcade toward the console house. Look for a neighbor with a teal shovel near the pizza shop. Some walkers pause to clear the sidewalk, pack a snowman in three stages and continue on their way. Fresh snowfall can bring them back to clear the same stretch. The red shovels are always for players.

Neighbors leave your builds alone. Neighbors and Wander players share a limit of 10 automatic builds among the 32 snowman spots. If you fill the town, your next build replaces an automatic snowman first. Reduced motion turns off the ambient walkers.

## Take a shovel break in Wander

When the players pass a red shovel together, they have a 40% chance to stop if there’s fresh snow and enough room for both of them. One clears the sidewalk in three pushes while the other packs the bank into a snowman. They return the shovel to its original spot, resume the same trip and swap jobs next time. At least 90 seconds pass between starts.

The map shows a pause while they work. Walk To, crossings, bus waits and snowball fights take priority. Taking control ends the break immediately. If they left a snowman unfinished, pick up a shovel to finish it. Reduced motion disables these breaks.

## Join a snowball fight

Watch the sidewalk near the pizza shop or follow a pair of walkers in the parks. When they stop to trade snowballs, put down your shovel and tap Back to throw at the nearest participant. On a keyboard, use B for player one or O for player two. Player one can also click the snowball prompt.

Neighbors return fire only to players who join in. Move after a throw leaves their hands to dodge it. Each hit you land earns one point. The two players have separate scores and can play together. Hits never interrupt walking. Stop throwing for eight seconds to drop out. The scores last until you leave the street view or the snow clears.

For cover, keep a finished snowman between you and the thrower. It stops direct shots from either side, including your own, and stays intact. Watch for a burst of powder where the snowball hits. Partial builds can catch low throws, but higher shots can sail over them. Step out to the side for a clear throw, then duck back behind the snowman.

Watch the fighters near the pizza shop after a neighbor finishes a snowman. After their opening throws, fighters look for cover with room to step out on the sidewalk. They tuck in, step out to throw, then duck back. Try moving to one side to make them change position, or time your shot for the moment they step out.

In Wander, both players have a 50% chance to join together when they pass an active fight with empty hands on the same sidewalk. They play for about ten seconds, using nearby finished snowmen for cover when there’s space. They then resume their route and wait about a minute before joining another fight. These throws leave your scores alone. Move either stick to take over immediately. Walk To trips, street crossings and bus waits continue uninterrupted.

## Walking and driving through banks

Approach a bank from the far side. Its crest hides the lower part of the character until they step through. Both players and passing pedestrians press a narrow path into raised snow. A car or bus makes a wider opening with deeper grooves under its tires. Loose powder collects at the edges, and falling snow gradually covers the path again.

The camera uses the same mesh heights for lighting and visibility. Along each screen column, it checks the highest point of the snow between the camera and the character. For a turning vehicle the reference point follows the near edge of its body. Walking and driving compact snow only along the path traveled, so standing still or jumping to another location leaves the bank alone.

## How the snow works

[The blade simulation](isometric-shovel.js) keeps a grid of snow depths in the same world coordinates as the street. The initial bed is 0.32 map units deep. Each step breaks travel into short sweeps, measured by distance. A sweep takes the snow under the blade and distributes that volume into open space ahead. Steep cells then spill some snow into lower neighbors, including the sides. A wall with no room for deposits stops the cut. Piles change the view without blocking exits, navigation or traffic.

The mesh uses nearby heights to light the slopes and expose the paving beneath the cleared path. [Footprints, tire impressions and drifting flakes](isometric-snow.js) use a finer layer for small details. During snowfall a new layer lands every three seconds. Fresh snow deepens to 0.5 map units, refilling a bare path in about 100 seconds of continuous snow. Clear weather pauses accumulation. The 96 most recently created terrain patches stay in memory. No snow data is written to disk.

An orange plow joins each traffic circuit while snow covers the ground. It waits for crossings and traffic lights, sweeps a strip around its blade and pushes extra snow to the right. Where the shoulders are full, some snow stays on the road. The simulation only cuts visible stretches of road. Reduced motion pauses vehicles and leaves both shoveling and snowman building available.

The [Blender model generator](art/build_winter.py) builds three snowman stages and a 32-view sprite sheet for the truck. From this directory, run `blender -b --factory-startup -P art/build_winter.py -- all` with FFmpeg on the path to rebuild them.

## Design references

- Sumner, O’Brien and Hodgins describe moving displaced material between height columns and relaxing steep slopes in [Animating Sand, Mud, and Snow](https://www.ri.cmu.edu/pub_files/pub4/sumner_robert_1999_1/sumner_robert_1999_1.pdf). The shovel uses those principles in a small area around the blade.
- [Immerstory’s snow shoveling walkthrough](https://immerstory.com/blog/2025/11/behind-the-scenes-snow-shoveling-in-ho-ho-hunt) explains how sampling adjacent heights makes a cut visible under lighting. Here the renderer projects a mesh onto the town’s existing canvas.
- [AGX Terrain’s excavation documentation](https://www.algoryx.se/documentation/complete/agx/tags/latest/doc/UserManual/source/agxTerrain.html) explains material transfer and the angle of repose. The local solver uses a fixed slope threshold and bounded passes to approximate settling.
- [Santa Monica Studio’s discussion of snow deformation](https://80.lv/articles/santa-monica-s-senior-programmer-on-how-god-of-war-ragnar-k-s-snow-system-was-made) describes separating the main deformation from smaller moving snow details. In Pocket Arcade the particles are visual effects. The volume calculation lives in the depth grid.

## Checks

Run `node --test isometric-depth.test.js isometric-winter.test.js isometric-shovel.test.js isometric-snow.test.js isometric-seasons.test.js isometric-neighbors.test.js isometric-snowballs.test.js isometric-snowmen.test.js` from this directory. The tests cover camera visibility, footpaths, tire ruts, traffic density, refilling, plow routes, snowman construction and collisions, sidewalk detours, shoveling, snowball fights and reduced motion.
