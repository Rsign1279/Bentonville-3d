# World build and offline sandbox

Use a dedicated, fully materialized Git LFS checkout. The build replaces generated model, report and archive files in that checkout. All commands run at its root. The [rebuild driver](../scripts/rebuild.sh) now includes the fifth pass. The [earlier build guide](rebuild.md) documents the data caches, acquisition limits and prior model checks.

## Prepare the environment

The project was developed with Python 3.12, Node 24, npm and Blender 4.3.2. The complete source pipeline also needs Inkscape and Poppler. Node needs the built-in `node:zlib` CRC32 function. The driver checks dependencies and available space before processing. Set `PYTHON`, `BLENDER` and `THREADS` to select alternative executables and a Blender worker count.

```sh
git lfs pull
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm ci --prefix sandbox
```

## Choose a build

The last stage can run on its own with committed assets and installed dependencies. It reads the live scene modules, terrain tiles, geometry, city reports, water, interiors, credit files and the existing Clarendon poster. The previous passes' derived model files and room assignments are included in a normal LFS checkout. Raw GIS downloads and Blender are unnecessary for this stage.

```sh
bash scripts/rebuild.sh --offline --from sandbox --preflight
bash scripts/rebuild.sh --offline --from sandbox
```

The result includes `.tmp/sandbox-public/index.html` and its local assets, a self-contained `packages/BentonvilleWalk.html`, and a checked `sandbox/BentonvilleSandbox.zip`. Extract the ZIP and open the HTML in a WebGL 2 browser. To serve the split build locally, run the following and open [the local sandbox](http://127.0.0.1:8080/).

```sh
.venv/bin/python -m http.server 8080 --bind 127.0.0.1 --directory .tmp/sandbox-public
```

For the standalone exterior GLB, use the existing seven LFS buffers, campus assembly and surface maps. This command sequence also verifies that the standalone binary matches the linked glTF including every original source buffer payload.

```sh
.venv/bin/python scripts/world_glb.py --pack
.venv/bin/python scripts/world_glb.py --check --pack
node sandbox/check_ozarks.mjs
node sandbox/check_ozarks.mjs --packed
```

Open `packages/BentonvilleWorld.glb` or `realtime/BentonvilleWorld.gltf` in a viewer with `EXT_mesh_gpu_instancing` support. The linked version needs the relative directory layout intact. The larger packed file stays in the local packages directory. Its scene is a static exterior snapshot. The interactive browser supplies traffic logic, visits, water activities, lighting controls and camera modes.

## Rebuild from GIS sources

Use the full checkout with the earlier reports, pinned selection manifests, aquatic assets, room library, source processors and poster. The initial online build needs at least 12 GB free and disk use at or below 70% at preflight. The driver reserves 20% of initial free space. Each resumption needs the preceding products. The first two commands below start at acquisition. The next two illustrate a separate, later restart with a complete cache.

```sh
bash scripts/rebuild.sh --preflight
bash scripts/rebuild.sh

bash scripts/rebuild.sh --offline --from world --preflight
bash scripts/rebuild.sh --offline --from world
```

The stages now run in this order.

| Stage | Inputs, generation and verification |
|---|---|
| `sources` through `depth` | Use the existing terrain, footprints, roofs, roads, vegetation and street processors. Retain both terrain resolutions, survey geometry and the 2025 aerial mosaic in the local derived directory. |
| `realtime` | Write and recheck the 32 m exterior, water and four campus models. The campus exporter also writes 8 m variants for Blender. |
| `world` | Generate the maps, backdrop, street inventory and traffic routes. Sample the 8 m lattice, write both procedural layer variants, assemble the linked and packed city and validate the three new exports. |
| `master` | Rebuild the original Blender libraries, import the 8 m layer, attach it following the interiors, water and campus libraries, then reopen the master in a fresh process with reference checks. |
| `controls` | Recompute geographic registration, independent control comparisons, coverage, overlap and reference maps. |
| `sandbox` | Exercise woodland, verge, traffic, motoring and occlusion checks. Build the split and offline pages, check their assets and compare the packaged archive byte for byte with the sandbox copy. |

The real-time stage precedes the master so the Node exporter can derive canopy placements, drivable surfaces and snapshots from the checked city. The optional `--through` flag is inclusive. For example, `--from realtime --through world` stops before Blender. To rebuild only the master with both layer variants already present, use `--from master --through master`. In a standalone master run the campus exporter refreshes its own layers.

The new world stage also reads `raw/city26915.geojson`, `raw/arkansas.osm.pbf` and `raw/ozarks/relief.tif`. An online run obtains the last file from USGS 3DEP if absent. Keep that raster for offline restarts. An alternative `--pbf raw/other.osm.pbf` applies to road acquisition and street details. Use the same extract for both so route and utility geometry share a vintage. The world stage reads the earlier road and building tables, water polygons, Clarendon survey, tree sites, street assets, camera metadata and drive network. It cannot run solely from the published models.

### Reproduce the world stage manually

These commands assume complete prior stages, including the base exterior and campus assembly. For the initial backdrop request omit `--offline` from the ridge command. Running the driver in offline mode also prevents Python network access for the selected source processors.

```sh
.venv/bin/python scripts/ozark_maps.py
.venv/bin/python scripts/ridge.py --offline
.venv/bin/python scripts/traffic.py
.venv/bin/python scripts/verges.py
.venv/bin/python scripts/world_ground.py
node sandbox/export_world.mjs
.venv/bin/python scripts/world_glb.py --pack
.venv/bin/python scripts/world_glb.py --check --pack
node sandbox/check_ozarks.mjs --layer
node sandbox/check_ozarks.mjs
node sandbox/check_ozarks.mjs --packed
```

The intermediate `derived/Ozarks8.glb` uses the eight-metre ground lattice. The shipped `realtime/Ozarks.glb` uses the lighter terrain from the base GLB. The Blender stage calls `scripts/blend_world5.py` first with `build`, then with `attach` against the rebuilt main project. Keep the seven sibling libraries, `master/tiles/` and `master/finishes/` including `ozark.exr` together with `master/Bentonville.blend`. The normal fresh-session check runs directly against the published files.

```sh
blender -b -t 4 --factory-startup --offline-mode master/Bentonville.blend --python-exit-code 1 -P scripts/open_check.py
```

## Sources and limits

The [street details](verges5.md) reuse mapped positions and candidate frontage, yard and hardscape locations. © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0, supplied mapped power supports, line connectivity and road context. USDA NAIP imagery informs driveway and planting candidates. The project generated the added geometry and procedural appearance. Street furniture at periodic positions, warm lamp lenses, porticos, hedges, fence profiles and house finishes illustrate likely features. Their exact installation, appearance and access status are unverified. Power apparatus dimensions and sag are visual estimates. The regional relief is a recessed backdrop. Previously credited source dates and uncertainty still apply. See [sources](../SOURCES.md), [credits](../CREDITS.md) and [traffic notes](traffic5.md).

The build driver stops after packaging. Live browser tests, timed sessions, Cycles captures, comparison galleries and distribution checks remain separate so a geometry rebuild cannot overwrite measurement evidence. A successful build verifies its enumerated structural checks. It cannot establish exact photographic or survey equivalence.

## Validate an existing delivery

From the project root, after installing the dependencies above, run the following checks. The packed variant is made locally. The linked variant and all the files needed to load it are tracked with Git LFS.

```sh
.venv/bin/python scripts/ozark_maps.py --check
.venv/bin/python scripts/ridge.py --check
.venv/bin/python scripts/world_glb.py --check
.venv/bin/python scripts/world_glb.py --pack
node sandbox/check_ozarks.mjs --layer
node sandbox/check_ozarks.mjs
node sandbox/check_ozarks.mjs --packed
node sandbox/check_woodland.mjs
node sandbox/check_verges.mjs
node sandbox/check_traffic.mjs
node sandbox/check_motoring.mjs
node sandbox/check_contacts.mjs
node sandbox/check_occlusion.mjs
.venv/bin/python scripts/world_delivery.py
```

Install Playwright for Python and use a local Chromium binary with SwiftShader available. After the sandbox stage, exercise the split and self-contained builds from the root.

```sh
python3 sandbox/check_world.py check
python3 sandbox/check_world.py check --touch
python3 sandbox/check_world.py check packages/BentonvilleWalk.html
python3 sandbox/check_world.py check packages/BentonvilleWalk.html --touch
python3 scripts/check_world_gallery.py
```

To reproduce the historical benchmark, obtain `sandbox/BentonvilleSandbox.zip` from revision `d9133b5` with LFS and extract that version of `BentonvilleWalk.html` to a separate directory. Use the same Chromium executable for both runs. The following commands write comparison results to `.tmp/p5/qa/` and leave the supplied evidence intact.

```sh
python3 sandbox/check_world.py before .tmp/previous/BentonvilleWalk.html
python3 sandbox/check_world.py after packages/BentonvilleWalk.html
```

The release builds use `--publish` on those two commands to refresh the checked reports and screenshots. Use it only in the intended release checkout. Generate the contact sheet with `bash scripts/world_sheets.sh` using ImageMagick and DejaVu Sans. Run `python3 scripts/stage_gallery.py` to copy all six galleries and their images to the split build. Check the URL and High water path with `python3 sandbox/check_scenic.py --port 8080` while the local server is running.

The measurement scripts retain hash links across the five archived versions. Rebuilding a different HTML version changes its digest. Use the paired capture workflow for a new comparison. The earlier reports are immutable evidence of their corresponding revisions.
