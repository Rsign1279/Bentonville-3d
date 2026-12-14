# Explore Bentonville in a browser

![East Central Avenue](../docs/world/central_after.jpg)

[Download the portable ZIP](https://github.com/Rsign1279/Bentonville-3d/raw/refs/heads/main/sandbox/BentonvilleSandbox.zip), extract it and open `BentonvilleWalk.html`. Choose **Show lots** or **Enter a home…** to explore Clarendon Heights. Select **Bentonville Community Center** in the top menu and then **Enter building** for direct access to the center.

Click or tap a part to show a box around it and read its east–west, north–south and vertical spans. The numbers describe the displayed geometry. A building includes the foundation. Joined pavement can cover multiple streets, so the panel gives the modeled layer thickness separately when available. Where an inventory footprint lacks a supported height, select its ground and press **Walk footprint**. [Ground visits](../docs/ground_visits.md) follow the mapped edges and show the missing height as unknown. Other aerial details select the terrain or pavement underneath.

Drag the scene to look around. Select **Walk** for a pedestrian view or **Fly** to rise above the same spot. The menu at the top jumps to 48 places, including Crystal Bridges and the Walmart Museum. It also locates eight [2026 records and four 2027 estimates](../docs/changes.md). The aerial layer dates to July 2025. Your movements stay in the browser. Reloading resets the scene.

| Action | Keyboard and mouse | Touch |
|---|---|---|
| Choose a drive or graphics preset | Sliders in top bar | Sliders in top bar |
| Chase or driver view | C while driving | Camera beside road name |
| Choose a landmark view | L or Landmark views | Landmark views |
| Change landmark lighting | Day, Dusk or Night | Day, Dusk or Night |
| Choose water | Swim or M | Swim |
| Switch swimming stroke | T | Breaststroke or Freestyle |
| Dive and return | Q down, E or Space up | Dive or Surface |
| Approach edge or ladder | X | Climb out, then Stop to cancel |
| Return to starting view | Escape | × on the swimming panel |
| Find by number or proximity | B or the building icon | Building icon |
| View an entered site from the air | See from above | See from above |
| Enter a building | Select it, then Enter, or press Enter nearby | Tap building, then Enter building |
| Change furnished rooms | [ and ] or room menu | Left and right buttons or room menu |
| View complete footprint | Open shell | Open shell |
| Leave the building | Escape | Exit |
| Inspect a part | Click | Tap |
| Clear selection | Escape or close | Close |
| Move forward, back or sideways | W, S, A, D | Left joystick |
| Look around | Drag, or use arrow keys | Drag the scene |
| Change flying height | E up, Q down, or scroll | Hold the up or down arrow |
| Move faster | Hold Shift | Push the stick fully |
| Switch mode | F to fly, G to walk | Fly or Walk |
| Drive a nearby road | V or Drive | Drive |
| Accelerate, steer and reverse | W, A / D and S | Push up, lean sideways or pull back |
| Brake | Space | Hold Brake |
| Jump to the interstate | I-49 button while driving | I-49 button |
| Change day or night | N | Moon icon |
| Reset selected view | R | Circular arrow |
| Help and attribution | ? | Question mark |

![An indoor pool in the Community Center](../docs/inside/tour/pool.jpg)

## Try the water

Select **Swim** to choose a water destination, or walk toward an open shoreline. Inside the Community Center, select **Aquatics** and choose **Enter pool**. Stop moving to tread water. Hold a movement direction while switching strokes. Look down as you dive to see the lane targets or lakebed. The breath meter uses simulation time. The swimmer resurfaces automatically when air runs low. Use **Climb out** to approach an exit or swim toward the bank. If a route is obstructed, steer to another edge. Surface lane floats can be passed by diving beneath them. Watch the droplets on your sleeves after climbing out.

Launch links include [the pool](http://127.0.0.1:3000/#swim=pool), [the lake](http://127.0.0.1:3000/#swim=lake) and [a creek](http://127.0.0.1:3000/#swim=creek) when using the local server. The other fragments are `#swim=jackson`, `#swim=pond` and `#swim=outdoor`. The water menu and all controls are included in the portable ZIP.

The surface samples the rendered image for refraction and reflections, with an analytical sky when the reflected source is off screen. Lighting, gentle wave patterns, splashes and ripples are visual effects. Submerged visibility is limited to a local area. Fish and turtles swim in natural basins. They are excluded from pools. The apparent visibility and depths are illustrative.

## Explore indoors

Walk up to a door and continue forward. **G** positions you at a nearby entrance. In the directory (**B**), **Go to front door** moves to a specific threshold. For a direct start, append `#door=17493` to the URL before loading the page. The street stays loaded behind the current room. **I** switches room lighting, and **S** backs out from the entry pose. To leave from elsewhere, follow **EXIT** or press **Esc**. The [room guide](../docs/rooms6.md) explains the procedural furniture, stairs and size limits. The numbered [building register](../docs/volume6.md) includes the 1,954 city footprints previously shown only in survey mode.

### Other ways to explore

Press **B** or tap the building icon. Choose a featured interior or enter a number. Visit a school (10 or 17412), pool (17339) or home (17397). Walk with WASD or the joystick. Use the room menu to switch scenes. Select **Open shell** to see the whole outline and toggle X-ray. The same menu takes you back into furnished rooms. **See from above** takes you to the exterior. The [indoor guide](../docs/entry.md) explains the limits of these illustrative spaces. To open a room on launch, append `#inside=10/classroom`, `#inside=17412/gym` or `#inside=17339/pool` to the viewer URL.

## Outside

Walking follows the terrain at an eye height of 1.68 m. Pavement, steps and markings supply the walking height. [Rapier](../docs/physics.md) checks the swept walking capsule, flight camera, vehicle body and swimmer against nearby geometry. The projected footprint checks also remain active. Drivers stay on mapped pavement. Large impacts interrupt acceleration until you release the control. Reverse away or choose another road. Destination changes and entering buildings explicitly reposition the viewpoint. Surveyed room plans, street photographs and some recent buildings are absent. See the [validation results](../VALIDATION.md).

## Routes and lighting

Choose **New routes and campuses** in the place selector. For an interstate drive, select **Drive** on a city street, then **I-49**. The [road network](../docs/driving.md) guides the car. Signal a turn before the junction by steering. Movement is limited by measured road coverage and obstacles. [West High](../docs/west.md) has a separate terrain patch in Centerton. Fly, walk or enter the main building there.

The moon icon changes the sky, sun, glass and eight mapped lights. Window light patterns are procedural. Ground cover and nearby trees use distance-based selection. You can enter 17,411 city shells and the West High shell. Another 1,955 visits show the surveyed ground only.

## Run locally

Use a modern WebGL 2 browser with hardware acceleration. The build was tested with Node.js 24, npm, Python 3 and Git LFS. Run the following from the root of a checkout with materialized LFS assets.

```sh
git lfs pull
npm ci --prefix sandbox --ignore-scripts
npm run build --prefix sandbox
python3 -m http.server 3000 --bind 127.0.0.1 --directory .tmp/sandbox-public
```

Open [the local sandbox](http://127.0.0.1:3000/). The build verifies the hash of the GLB and splits it into 15 compressed pieces for delivery. Use a browser with WebGL 2 and gzip DecompressionStream support. The browser loads the city, then requests nearby higher-resolution images. The build folder contains only the viewer and its display assets.

## Landmark views

Press **L** and select a camera. Choose **Enter building** for the associated museum, school or community center. **R** resets the angle and its initial lighting. Close the view strip to continue exploring. The site retains its detailed geometry when approached independently. The nearest campus inside 1.2 km uses up to 25 material batches. Two sets can remain cached. The lower-detail city stays visible during loading, and collision triangles are indexed before the first flight.

The [seven cameras](../reports/campuses.json) can open directly by appending a fragment to the viewer URL. Use `#campus=crystal_dusk`, `#campus=crystal_day`, `#campus=bcc_entry`, `#campus=bcc_pool`, `#campus=bhs_aerial`, `#campus=bhs_entry` or `#campus=west_court`. Room and water links keep their prior meanings.

Run `python3 scripts/stage_gallery.py` after building to include [the gallery](../gallery/campuses.html) at `/gallery/campuses.html`. The gallery switches between the previous model and two new rendering methods. Its optional private image input is separate from the 3D viewer.

## Single-file copy

After the npm install, run `npm run offline --prefix sandbox`. Copy `packages/BentonvilleWalk.html` to your device and open it in a browser. It includes the city, software, fonts, credits, four detailed campus GLBs and eight higher-resolution tiles around downtown, Clarendon Heights, the center, museum and high school. Other areas use the GLB imagery. The [measurement table](../docs/volumes.md) describes the underlying 3D parts. The browser also renders procedural close-up cladding and tree volumes. The standalone page needs no network requests. If a browser policy restricts local HTML, use the local server instructions above.

The model uses the source data, transformations and licenses in [SOURCES.md](../SOURCES.md). The viewer embeds the [photo credits](../CREDITS.md), the source ledger, the MIT notice for Three.js and the font licenses for Manrope and IBM Plex Mono. Open **? → Data, accuracy and licenses** to read them.

## Check the measurements and portable ZIP

After the offline build, run the following from the checkout root.

```sh
node sandbox/check_inspect.mjs
node sandbox/check_rooms.mjs
node sandbox/check_visibility.mjs
node sandbox/check_habitat.mjs
node sandbox/check_driving.mjs
python3 scripts/package_sandbox.py
```

The first command checks sample picks against [the dimension table](../reports/dimensions.csv). The second checks the entry position and movement for every modeled building. The last command reassembles both copies, checks their model digests and writes `packages/BentonvilleSandbox.zip`. Extract it and open `BentonvilleWalk.html` to explore without an internet connection.

Run `node sandbox/check_assembly.mjs` to load the combined city. Run `node sandbox/check_campus_contacts.mjs` to compare the triangles, perform Rapier queries and inspect contact tiles. The [pass 4 instructions](../docs/rebuild.md#realism-pass-4) cover camera, gallery and frame tests.

## Browser checks

Install Python Playwright and a Chromium browser for the optional [navigation test](check_browser.py). Tests used Playwright 1.62.0. Set `CHROMIUM` to the browser executable if it is outside PATH. After running the offline build, use `python3 sandbox/check_browser.py` and `python3 sandbox/check_browser.py --touch`. Both tests serve only local files over loopback and write screenshots to `.tmp/browser-tests/`. The second uses the packaged HTML at a 390 × 810 touch viewport.

After building the portable version, also run `python3 sandbox/check_visitors.py` and `python3 sandbox/check_visitors.py --touch`. For the current indoor and outdoor timing commands, see [rebuilding the indoor gallery](../docs/rebuild.md#realism-pass-2). See [the results](../VALIDATION.md#13--realism-pass-2) for the difference between furnished and open-shell entry views.

## Matched frame times for pass 1

The [camera replay](benchmark.py) serves only the single-file HTML from localhost. It launches headless Chromium on the CPU using SwiftShader. It saves 960 × 600 screenshots in `docs/realism`. From the project root use Python with Playwright installed. For this historical comparison, supply the previous unzipped HTML from commit `f455de2` to the first command and run the second from commit `277c2e1`. Both commands overwrite the indicated run’s evidence.

```sh
python3 sandbox/benchmark.py before .tmp/previous/BentonvilleWalk.html
python3 sandbox/benchmark.py after
node sandbox/check_visibility.mjs --report
```

At each timed pose the replay warms up with two turns, then measures ten right turns with a one-pixel WebGL readback to wait for submitted work. The figures include the browser event loop and synchronization. They cannot predict hardware GPU frame rates. [Baseline](../reports/benchmark_before.json) and [revised](../reports/benchmark_after.json) reports include raw samples, draw calls, submitted triangles, load time, browser identity and HTML hashes. The [visibility report](../reports/visibility.json) separately checks 99 camera positions using the saved geometry without a GPU.

## Street rendering and camera controls

Select **Graphics & drives** in the top toolbar. Pick a drive, then hold **W** or push the stick forward. To start at a specific view, append `#road=central`, `#road=twining` or `#road=interstate` to the served page or portable file URL. For example, `#road=central&quality=high` opens the Central Avenue chase view. The control panel shows the effective preset. Reloading restores the URL choice or Automatic.

| Profile | Pixel ratio cap | Outdoor rendering |
|---|---|---|
| Low | 0.60 desktop, 0.75 touch | Reduced visibility range, lighter trees and cars, contact shading |
| Medium | 1 | One local shadow map and procedural sky reflections |
| High | 1.5 | Two blended shadow maps, screen-space ambient occlusion, bloom, lens blur and color grading |
| Ultra | 2 | Three blended shadow maps, higher resolution and longer viewing distances |

A total pixel budget also applies at each level. Automatic checks the WebGL renderer, memory, input mode, hardware concurrency and maximum texture size. It chooses Low on detected software renderers or devices reporting less than 4 GB memory, Medium for touch, limited thread counts or small maximum textures, and High otherwise. A WebGL 2 browser with hardware acceleration is recommended. The [software measurements](../VALIDATION.md#16--realism-pass-5) include slow frames.

The [comparison gallery](../gallery/world.html) and [Blender camera guide](../docs/world_blender.md) cover all six compositions. The [build guide](../docs/WORLD_BUILD.md) includes the new asset dependencies. For browser verification run `python3 sandbox/check_world.py check` and repeat with `--touch`. With the split build served locally, `python3 sandbox/check_scenic.py --port 3000` also exercises the road URL, two depth passes and High-quality water.
