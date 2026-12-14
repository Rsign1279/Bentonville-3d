# Buildings and streaming · Pass 6

[Walks in six buildings](../gallery/entries.html) · [Rooms](rooms6.md) · [Pressure results by use](pressure6.md) · [BTA integration](BTA6.md)

## Explore one of the new models

Extract [the sandbox](../sandbox/BentonvilleSandbox.zip) and open **BentonvilleWalk.html** in a browser with WebGL 2. Press **B**, enter **17493** and choose **Go to front door**. Press **W** to walk into the café. Switch its lights with **I** and back out with **S**. Follow the exit signs when exploring other rooms. Press **G** on the street to approach a nearby building. Append `#door=17493` to the initial URL to start there. Use the joystick on touch devices.

[![Four newly modeled properties from the street and just inside](entries-comparison.jpg)](../gallery/entries.html)

The [register](volume6.md) covers 19,365 city buildings and two additional records. IDs 17413 through 19366 cover the previously flat city sites. Number 17412 is West High in Centerton and 19367 is a separately modeled north wing at Crystal Bridges. Model numbers are stable within this release. Use each source key when reconciling another inventory.

## Which file to open

| Product | Contents |
|---|---|
| [Web sandbox](../sandbox/README.md) | Interactive outdoor city and a single active furnished room. Nearby details use the [facade generator](skin6.md). Thresholds and named room doors link spaces by a short transition. Direct navigation, inspection and ground survey modes remain available. |
| [BentonvilleEntries.gltf](../realtime/BentonvilleEntries.gltf) | Static city with the previous street and material layers, corrected outer surfaces, compact shells and doors. Keep all referenced buffers in the same relative locations. Use the pack command below for a self-contained GLB. |
| [Bentonville.blend](../master/Bentonville.blend) | The master and street and campus study scenes link the new Portals library. It adds 1,955 volumes and the door layer at the 8 m terrain resolution. Keep the entire master directory together. Use Interior studies for authored examples. |
| [Streaming export](tiles6.md) | Two GLB levels per tile, collision geometry, graph segments, water, spawns, triggers, room labels and poses. The included TypeScript test application can load and unload tiles. BTA still needs a room renderer and gameplay integration. |

The web city, packed GLB and near tiles use surface repairs for their 32 m terrain. The master retains the original higher-resolution source surfaces and municipal planting inventory. The Blender and static exports do not include 61,087 separately instantiated rooms or game controllers. The [room generator](../sandbox/rooms6.js) constructs them as needed in the sandbox. Some small plans and low roofs require scaled rooms. See [the size limits](rooms6.md) and [contact checks](pressure6.md).

## Recreate the downloads from a checkout

Install Git LFS and run `git lfs pull`. Use the [project Python environment](rebuild.md), Node 24, Chromium and Blender 4.3.2. Browser checks use Python Playwright and Pillow. Run from the repository root and keep the original Git LFS assets materialized. These steps use the published inputs without a new GIS download.

```sh
npm ci --prefix sandbox
npm ci --prefix streaming
.venv/bin/python scripts/volume6.py --check
node sandbox/export6.mjs --check
.venv/bin/python scripts/entries_glb.py --pack
.venv/bin/python scripts/entries_glb.py --check --pack
npm run offline --prefix sandbox
python scripts/stage_gallery.py
python scripts/package_sandbox.py
python scripts/stream_package.py
python -m zipfile -e packages/BentonvilleStream.zip .tmp/p6/export
node sandbox/check_tiles6.mjs
.venv/bin/python scripts/check_tile_portals.py
npm test --prefix streaming
npm run build --prefix streaming
python scripts/check_bta6.py
```

The [release record](../streaming/distribution/release.json) contains the ZIP hash and ordered part hashes. The three LFS parts are at most 80 MB each. The expanded ZIP includes all assets and the standalone loader. Follow the [step-by-step integration plan](BTA6.md) before enabling it in a game.

## Exercise the city

```sh
node sandbox/check_skin6.mjs
node sandbox/check_rooms6.mjs
node sandbox/pressure6.mjs
python sandbox/check_entries6.py --low 2863 19256 3 8574 19313 19367
python sandbox/check_entries6.py --touch --low --portable 17493 17508 17971 17424 8574 19313
python scripts/check_entries_gallery.py
python scripts/check_entries_gallery.py --staged
.venv/bin/python scripts/entries_check.py
bash scripts/verify_delivery.sh --remote
```

The static sweep writes [the pressure ledger](../reports/pressure6.json). It tests all entrances and four speeds in production movement and collision code. Only the smaller browser sample uses rendered views, simulated keyboard input and touch gestures. These tests cannot rule out every contact angle, dynamic traffic interaction or camera path.

To refresh the paired street and room photos on a new release, use a work copy and rerun the following. New JPEGs and frame times depend on the graphics driver and current load. Benchmark on an otherwise idle machine, with the same browser for both runs and the unmodified HTML extracted from the release at `46009f8` as the baseline.

```sh
mkdir -p .tmp/p6
python sandbox/check_entries6.py --portable --photos --publish 17493 17424 17508 17526 17971 18115
bash scripts/entry_sheets.sh
python scripts/stage_gallery.py
python sandbox/benchmark6.py before .tmp/p6/previous.html
python sandbox/benchmark6.py after
```

## Regenerate from source data

Follow the [GIS instructions](rebuild.md) and [street layer instructions](WORLD_BUILD.md). The world stage now generates the register, the surface cuts and the compact web layer. The master stage loads the corresponding 8 m geometry into Portals.blend. After changing the register or surfaces, run the [tile generator and game exporter](tiles6.md) and `python scripts/stream_package.py build` to update the three parts. Regenerate the viewer, checks and comparison images together. For a clean committed release with all packed outputs present, `python scripts/package.py` and `python scripts/verify_packages.py` create and verify the combined archives.
