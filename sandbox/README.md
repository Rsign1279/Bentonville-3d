# Explore Bentonville in a browser

![The 74 parcels of Clarendon Heights](../docs/lots.jpg)

[Download the portable ZIP](https://github.com/Rsign1279/Bentonville-3d/raw/refs/heads/main/sandbox/BentonvilleSandbox.zip), extract it and open `BentonvilleWalk.html`. Choose **Show lots** or **Enter a home…** to explore Clarendon Heights. Select **Bentonville Community Center** in the top menu and then **Enter building** for direct access to the center.

Click or tap a part to show a box around it and read its east–west, north–south and vertical spans. The numbers describe the displayed geometry. A building includes the foundation. Joined pavement can cover multiple streets, so the panel gives the modeled layer thickness separately when available. Where an inventory footprint lacks a supported height, select its ground and press **Walk footprint**. [Ground visits](../docs/ground_visits.md) follow the mapped edges and show the missing height as unknown. Other aerial details select the terrain or pavement underneath.

Drag the scene to look around. Select **Walk** for a pedestrian view or **Fly** to rise above the same spot. The menu at the top jumps to 32 places, including Crystal Bridges and the Walmart Museum. It also locates eight [2026 records and four 2027 estimates](../docs/changes.md). The aerial layer dates to July 2025. Your movements stay in the browser. Reloading resets the scene.

| Action | Keyboard and mouse | Touch |
|---|---|---|
| Find by number or proximity | B or the building icon | Building icon |
| View an entered site from the air | See from above | See from above |
| Enter a building | Select it, then Enter, or press Enter nearby | Tap building, then Enter building |
| Leave the building | Escape | Exit |
| Inspect a part | Click | Tap |
| Clear selection | Escape or close | Close |
| Move forward, back or sideways | W, S, A, D | Left joystick |
| Look around | Drag, or use arrow keys | Drag the scene |
| Change flying height | E up, Q down, or scroll | Hold the up or down arrow |
| Move faster | Hold Shift | Push the stick fully |
| Switch mode | F to fly, G to walk | Fly or Walk |
| Reset selected view | R | Circular arrow |
| Help and attribution | ? | Question mark |

![Looking out from inside the community center in X-ray mode](../docs/indoor.jpg)

The [indoor mode](../docs/entry.md) lets you walk inside the exterior envelope. Open floor areas and display finishes are illustrative. Walking follows the terrain at an eye height of 1.68 m. Pavement, steps and markings supply the walking height. Building roof projections, the 51 modeled car bodies and open water without a mapped crossing block walking. Trees, railings and street furniture do not. Flying allows free exploration and can enter a solid. Reset the view if needed. Full interiors, street photographs and some recent buildings are absent. See the [validation results](../VALIDATION.md).

## Run locally

Use a modern WebGL 2 browser with hardware acceleration. The build was tested with Node.js 24, npm, Python 3 and Git LFS. Run the following from the root of a checkout with materialized LFS assets.

```sh
git lfs pull
npm ci --prefix sandbox --ignore-scripts
npm run build --prefix sandbox
python3 -m http.server 3000 --bind 127.0.0.1 --directory .tmp/sandbox-public
```

Open [the local sandbox](http://127.0.0.1:3000/). The build verifies the hash of the GLB and splits it into 14 compressed pieces for delivery. Use a browser with WebGL 2 and gzip DecompressionStream support. The browser loads the city, then requests nearby higher-resolution images. The build folder contains only the viewer and its display assets.

## Single-file copy

After the npm install, run `npm run offline --prefix sandbox`. Copy `packages/BentonvilleWalk.html` to your device and open it in a browser. It includes the city, software, fonts, credits and five higher-resolution tiles around downtown, Clarendon Heights and the center. Other areas use the GLB imagery. The [measurement table](../docs/volumes.md) describes the underlying 3D parts. The browser also renders procedural close-up cladding and tree volumes. The standalone page needs no network requests. If a browser policy restricts local HTML, use the local server instructions above.

The model uses the source data, transformations and licenses in [SOURCES.md](../SOURCES.md). The viewer embeds the source ledger, the MIT notice for Three.js and the font licenses for Manrope and IBM Plex Mono. Open **? → Data, accuracy and licenses** to read them.

## Check the measurements and portable ZIP

After the offline build, run the following from the checkout root.

```sh
node sandbox/check_inspect.mjs
node sandbox/check_rooms.mjs
python3 scripts/package_sandbox.py
```

The first command checks sample picks against [the dimension table](../reports/dimensions.csv). The second checks the entry position and movement for every modeled building. The last command reassembles both copies, checks their model digests and writes `packages/BentonvilleSandbox.zip`. Extract it and open `BentonvilleWalk.html` to explore without an internet connection.

## Browser checks

Install Python Playwright and a Chromium browser for the optional [navigation test](check_browser.py). Tests used Playwright 1.62.0. Set `CHROMIUM` to the browser executable if it is outside PATH. After running the offline build, use `python3 sandbox/check_browser.py` and `python3 sandbox/check_browser.py --touch`. Both tests serve only local files over loopback and write screenshots to `.tmp/browser-tests/`. The second uses the packaged HTML at a 390 × 810 touch viewport.
