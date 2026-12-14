# Explore Bentonville in a browser

Start at City Square. Drag the scene to look around. Select **Walk** for a pedestrian view or **Fly** to rise above the same spot. The menu at the top jumps to 30 places, including Crystal Bridges and the Walmart Museum. Your movements stay in the browser. Reloading resets the scene.

| Action | Keyboard and mouse | Touch |
|---|---|---|
| Move forward, back or sideways | W, S, A, D | Left joystick |
| Look around | Drag, or use arrow keys | Drag the scene |
| Change flying height | E up, Q down, or scroll | Hold the up or down arrow |
| Move faster | Hold Shift | Push the stick fully |
| Switch mode | F to fly, G to walk | Fly or Walk |
| Reset selected view | R | Circular arrow |
| Help and attribution | ? | Question mark |

This is an outdoor viewer of the optimized GLB. Walking follows the terrain at an eye height of 1.68 m. Building roof projections block walking. Trees, railings and street furniture do not. Flying allows free exploration and can enter a solid. Reset the view if needed. Full interiors, street photographs and some recent buildings are absent. See the [validation results](../VALIDATION.md).

## Run locally

Use a modern WebGL 2 browser with hardware acceleration. The build was tested with Node.js 24, npm, Python 3 and Git LFS. Run the following from the root of a checkout with materialized LFS assets.

```sh
git lfs pull
npm ci --prefix sandbox --ignore-scripts
npm run build --prefix sandbox
python3 -m http.server 3000 --bind 127.0.0.1 --directory .tmp/sandbox-public
```

Open [the local sandbox](http://127.0.0.1:3000/). The build verifies the hash of the GLB and splits it into eight pieces for delivery. The browser loads the city, then requests nearby higher-resolution images. The build folder contains only the viewer and its display assets.

## Single-file copy

After the npm install, run `npm run offline --prefix sandbox`. Copy `packages/BentonvilleWalk.html` to your device and open it in a browser. It includes the city, software, fonts, credits and a higher-resolution downtown image. Other areas use the GLB imagery. The standalone page needs no network requests. If a browser policy restricts local HTML, use the local server instructions above.

The model uses the source data, transformations and licenses in [SOURCES.md](../SOURCES.md). The viewer embeds the source ledger, the MIT notice for Three.js and the font licenses for Manrope and IBM Plex Mono. Open **? → Data, accuracy and licenses** to read them.
