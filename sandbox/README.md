# Explore Bentonville in a browser

![The selected Walmart Museum with measured dimensions](../docs/sandbox.jpg)

Click or tap a part to show a box around it and read its east–west, north–south and vertical spans. The numbers describe the displayed geometry. A building includes the foundation. Joined pavement can cover multiple streets, so the panel gives the modeled layer thickness separately when available. If a feature only appears in the aerial image, selecting it reports the terrain or pavement below it.

Start at City Square. Drag the scene to look around. Select **Walk** for a pedestrian view or **Fly** to rise above the same spot. The menu at the top jumps to 30 places, including Crystal Bridges and the Walmart Museum. Your movements stay in the browser. Reloading resets the scene.

| Action | Keyboard and mouse | Touch |
|---|---|---|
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

The [indoor mode](../docs/entry.md) lets you walk inside the exterior envelope. Open floor areas and display finishes are illustrative. Walking follows the terrain at an eye height of 1.68 m. Pavement, steps and markings supply the walking height. Building roof projections, the 51 modeled car bodies and open water without a mapped crossing block walking. Trees, railings and street furniture do not. Flying allows free exploration and can enter a solid. Reset the view if needed. Full interiors, street photographs and some recent buildings are absent. See the [validation results](../VALIDATION.md).

## Run locally

Use a modern WebGL 2 browser with hardware acceleration. The build was tested with Node.js 24, npm, Python 3 and Git LFS. Run the following from the root of a checkout with materialized LFS assets.

```sh
git lfs pull
npm ci --prefix sandbox --ignore-scripts
npm run build --prefix sandbox
python3 -m http.server 3000 --bind 127.0.0.1 --directory .tmp/sandbox-public
```

Open [the local sandbox](http://127.0.0.1:3000/). The build verifies the hash of the GLB and splits it into 13 compressed pieces for delivery. Use a browser with WebGL 2 and gzip DecompressionStream support. The browser loads the city, then requests nearby higher-resolution images. The build folder contains only the viewer and its display assets.

## Single-file copy

After the npm install, run `npm run offline --prefix sandbox`. Copy `packages/BentonvilleWalk.html` to your device and open it in a browser. It includes the city, software, fonts, credits and a higher-resolution downtown image. Other areas use the GLB imagery. The [measurement table](../docs/volumes.md) describes the underlying 3D parts. The browser also renders procedural close-up cladding and tree volumes. The standalone page needs no network requests. If a browser policy restricts local HTML, use the local server instructions above.

The model uses the source data, transformations and licenses in [SOURCES.md](../SOURCES.md). The viewer embeds the source ledger, the MIT notice for Three.js and the font licenses for Manrope and IBM Plex Mono. Open **? → Data, accuracy and licenses** to read them.

## Check the measurements and portable ZIP

After the offline build, run the following from the checkout root.

```sh
node sandbox/check_inspect.mjs
node sandbox/check_rooms.mjs
python3 scripts/package_sandbox.py
```

The first command checks sample picks against [the dimension table](../reports/dimensions.csv). The second reassembles both copies, checks their model digests and writes `packages/BentonvilleSandbox.zip`. Extract it and open `BentonvilleWalk.html` to explore without an internet connection.
