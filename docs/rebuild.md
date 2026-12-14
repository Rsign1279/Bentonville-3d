# Rebuilding the Bentonville model

The [build driver](../scripts/rebuild.sh) runs the source processors, assembles the linked Blender master, writes the real-time GLB and computes numeric checks. Run it from a dedicated project copy. It replaces generated files in that copy and keeps the source cache between runs. It does not install packages, remove files, reset Git, commit changes or upload anything. Gallery renders and inspection of a fresh clone are separate steps. The [world build guide](WORLD_BUILD.md) covers Node 24, npm, the current Blender libraries and the sandbox stage. Run `npm ci --prefix sandbox` before preflight.

The depth stage runs `changes.py` for the [dated register](changes.md), `clarendon_roads.py --fetch` to cache the municipal layers, `clarendon.py` for the homes and `clarendon_roads.py` to fit the paving. Next it runs `bcc.py`, `bcc_site.py` and `clarendon_trim.py`. The script `refresh.py` removes the superseded center and 81 old tree positions before `depth.py` validates the solids. The final steps use `verify_infill.py` to check the supplemental elevations and `ground_visits.py` to export visitable outlines for the remaining sites. Preserve the site-specific LAZ, municipal and NAIP caches for offline builds.

After exporting the GLB and gallery, follow [the sandbox instructions](../sandbox/README.md). Run `node sandbox/check_rooms.mjs --report` to update the indoor audit and `node sandbox/check_inspect.mjs` to check the dimension picks. The portable archive generator writes `packages/BentonvilleSandbox.zip`. The checked-in copy is in `sandbox/`.

## Environment

The tested Linux setup used Bash, Python 3.12, Blender 4.3.2 with Cycles and NumPy, Inkscape and Poppler’s `pdftotext`. Use the Python packages in [requirements.txt](../requirements.txt). Blender uses its own Python. Install Git LFS when checking out the published assets. A machine with four CPU cores and 16 GiB RAM was used for this build.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
bash scripts/rebuild.sh --preflight
bash scripts/rebuild.sh
```

The driver prefers `.venv/bin/python`, then `python3`. Set `PYTHON` and `BLENDER` to alternate executable paths if needed. `THREADS` sets Blender’s thread count and defaults to 4. Package version differences produce warnings. Missing packages, disabled Python assertions and missing tools for the selected stages stop the build.

For a fresh source build allow at least 12 GB free and start on a filesystem with at most 70% used. The DEM processor enforces that utilization limit when it starts. Leave extra room for an additional checkout or backup. The source cache on this run occupies roughly 5 GB and the derived data roughly 2 GB. The driver reserves one fifth of free space measured at startup and checks available space between operations. It also budgets for large imagery, elevation and canopy transfers before starting them. The checks do not impose a filesystem quota. Running other disk-intensive jobs concurrently can exhaust the remaining space.

## Reuse or regenerate textures

The texture generator rewrites aerial JPEGs from July 2025 NAIP and reuses existing roughness masks in `master/tiles/`. In a normal checkout, fetch LFS files first with `git lfs pull`. To regenerate every tile, including the roughness masks after a source change, use a clean working directory with only the scripts, requirements and three selection manifests. This example runs from the repository root and keeps the published assets intact. It uses files from the current commit.

```bash
mkdir -p .tmp
build_dir=$(mktemp -d .tmp/rebuild.XXXXXXXX)
git archive HEAD scripts requirements.txt reports/dsm.json reports/ept_nodes.json reports/infill.json |
    tar -x -C "$build_dir"
export PYTHON="$PWD/.venv/bin/python"
bash "$build_dir/scripts/rebuild.sh" --preflight
bash "$build_dir/scripts/rebuild.sh"
```

The output directories are relative to the selected copy. Open `master/Bentonville.blend` with `Relief.blend`, `Architecture.blend`, `Streets.blend`, `Interiors.blend`, `Aquatics.blend`, `Campuses.blend`, `Ozarks.blend`, `tiles/` and `finishes/` still beside it. The packed world export is `packages/BentonvilleWorld.glb`. The original base city remains available as `realtime/Bentonville.glb`. See [real-time viewer requirements](realtime.md).

## Stages and checkpoints

Use `--from` and `--through` with the following names. Both endpoints are included. The default range runs from `sources` through `controls`. On a failure retain `raw/` and `derived/`, correct the cause, and restart at the named stage. Preflight checks representative upstream files for a resumed build. Each processor also validates its own inputs.

| Stage | Work and evidence |
| --- | --- |
| `sources` | Project the boundary, obtain canopy, [OSM and municipal data](roads.md), Microsoft and Arkansas footprints, landmarks, NAIP references, GPS sheets, DEM, ADOP and both LiDAR vintages. Verify the input inventory and compare the rebuilt DSM manifest with [the pinned selection](../reports/dsm.json). |
| `terrain` | Build closed 8 m and 32 m grids and conform route segments to terrain triangles. Generate street furniture and run the mesh and classification checks. |
| `buildings` | Reconcile [footprints and height sources](buildings.md), check GIS overlap and inspect orthophoto coverage. |
| `landmarks` | Apply [measured roof zones and facade artwork](landmarks.md), generate the full set of building solids and unresolved guides, audit the mesh and verify UV placement. |
| `vegetation` | Build the [selected canopy observations](forest.md) and run exclusion, height, spacing and grounding tests. |
| `materials` | Fetch the [2025 imagery](refreshed_imagery.md) with `refreshed_imagery.py --city`. Prepare aerial tiles, roughness masks, wall textures, five tree prototypes and camera poses. Check prototype meshes. |
| `depth` | Generate solid paving, water, vehicle, marking and architectural meshes at both grid spacings, process the [additional point clouds](infill.md), update guide lines, split streets into a separate library and verify the solids. This stage also caches credited photo references and the West High point cloud, builds the new planting layers, positions fixtures and road markings, and generates 16 destinations and the driving graph. |
| `realtime` | Assemble the GLB, validate it before publication in the working copy, then reopen the saved binary for a second check. Assemble and validate the city with water and all four campus layers. |
| `world` | Generate the regional relief, surfaces, edge details, traffic data and 8 m and 32 m street layers. Assemble and verify the linked and packed city. |
| `master` | Bake the Nishita sky and link relief, street, architecture, room, water, campus and Ozarks libraries in the master. |
| `controls` | Register independent imagery, prepare reference sheets in `derived/`, and compare saved model geometry with [street, survey, roof and landmark controls](controls.md). |
| `sandbox` | Test the scene modules and generate the split site, portable page and checked ZIP. |

```bash
bash scripts/rebuild.sh --through sources
bash scripts/rebuild.sh --offline --from terrain
bash scripts/rebuild.sh --offline --from master --through master
bash scripts/rebuild.sh --offline --from controls
```

## Offline runs and reproducibility

A clone excludes downloaded source datasets. For a complete offline rebuild, keep the full `raw/` directory from a successful source run, including its relative paths and the supplemental `raw/infill/` directory. The secondary preprocessing requires five GB free before transfers. Keep the Python environment and required executables available locally. Allow at least 8 GB free for reprocessing the cache and writing outputs. Resuming after the `sources` stage also requires earlier products in `derived/` and `reports/`.

```bash
bash scripts/rebuild.sh --offline --preflight
bash scripts/rebuild.sh --offline
```

Offline preflight checks the selected EPT and recent LAZ files, both canopy rasters, the dated PBF, both Microsoft downloads and representative entries in the other caches. Missing pages or image tiles can still be detected during processing. The driver blocks Python network requests on cache misses, disables PROJ network grids and starts Blender in offline mode. The separate comparison against a remotely served USGS DEM tile in `elevation_check.py` runs only in online mode. Local checks against the retained point clouds and control sheets still run.

The driver uses [738 historical EPT nodes](../reports/ept_nodes.json) and the five newer tiles in the DSM manifest. The depth stage additionally uses the supplemental [selection manifest](../reports/infill.json). Extra modern LAZ or reduced NPZ tiles can alter the mosaic. Keep other source selections in separate working copies. [Elevation notes](elevation.md) describe coverage and acquisition dates. The [imagery service](ortho.md), city GIS and Arkansas GIS endpoints can change. The OSM and Microsoft downloads carry explicit digest checks. A dated Geofabrik extract may expire. If a different regional extract is needed, place it under `raw/` and run `bash scripts/rebuild.sh --pbf raw/alternative.osm.pbf`. That option changes the OSM input, skips the original PBF digest constraint and may require updating landmark object IDs. Repeat all acceptance checks after a change.

A successful script exit means that the selected processing steps and their assertions ran. Review the control tables, acquisition dates, unresolved footprints, individual render comparisons and fresh-session checks before making any claim of geographic or visual accuracy. Output hashes may vary with source revisions, floating-point libraries, fonts and Blender serialization.

## District detail and viewer

The [reference script](../scripts/pass1_references.py) verifies pinned originals against the [credits](../CREDITS.md). The West High cloud uses the pinned digest in [west_cloud.py](../scripts/west_cloud.py). To refresh these assets offline keep the original aerial, LiDAR, OSM and municipal caches plus `raw/pass1photos` and `raw/west`. After the geometry stages, regenerate the views and then rebuild the sandbox, which embeds the Clarendon Heights render.

```sh
bash scripts/gallery.sh
.venv/bin/python scripts/realism_gallery.py --check
npm ci --prefix sandbox
npm run offline --prefix sandbox
python3 scripts/stage_gallery.py
node sandbox/check_rooms.mjs --report
node sandbox/check_inspect.mjs
node sandbox/check_visibility.mjs
node sandbox/check_driving.mjs
node sandbox/check_habitat.mjs
.venv/bin/python scripts/package_sandbox.py
cp packages/BentonvilleSandbox.zip sandbox/BentonvilleSandbox.zip
.venv/bin/python scripts/realism_check.py --delivery
```

The gallery includes the committed browser captures. To retake them use the [benchmark guide](../sandbox/README.md). The optional `--portable` check requires the exact HTML that produced the timing record. A different Blender build or a newly rendered poster can change its hash.

## Verify a separate checkout

Run `bash scripts/verify_delivery.sh --local` on a clean main branch. This creates a new directory under `.tmp/`, clones without local hard links, pulls the LFS objects and checks the master, GLB and a downtown test render. The `--remote` option reads the GitHub branch and requires the same commit before cloning. Neither option publishes.

For resuming the requested GitHub transfer after connectivity returns, `bash scripts/verify_delivery.sh --publish` requires the original repository as the fetch and push destination, existing GitHub authorization and Gitleaks 8.30.1 on PATH. The script scans the history, sends all main-branch LFS objects before the branch, uses a regular fast-forward push, then runs the remote check. It stops if a step fails. No raw dataset or local archive is included.

## Gallery checks and archives

With Chromium and the Python Playwright package available, run `python scripts/check_gallery.py` from the project root. This opens the original three galleries on loopback, cycles all 113 pages at four widths, checks links into all three sections of the district gallery and moves every split control to both ends and the center. To reproduce the screenshot sheet after capturing the before and after pairs, run the following in Bash with ImageMagick.

```bash
montage docs/realism/{square_walk,crystal_bridges}_{before,after}.jpg -tile 2x -geometry 600x375+3+3 -background '#182623' docs/pass1-comparison.jpg
```

For a clean checkout on main with *all historical LFS objects* present locally, run `python scripts/package.py` followed by `python scripts/verify_packages.py`. A normal clone fetches only current LFS data. Use `git lfs fetch --all origin` if the history archive is required and sufficient space is available. The history ZIP stores the Git bundle and every referenced LFS object. The project ZIP expands the current tree. The gallery ZIP includes the offline comparisons and attributions. The sandbox ZIP contains the one-file viewer. All four archives are local build products under `packages/`. The repository includes the standalone sandbox ZIP via LFS.

The optional `python3 scripts/stage_gallery.py` step places the current gallery files under the web server root at `.tmp/sandbox-public`. With that folder served locally, the sandbox is at `/`, the comparison atlas at `/gallery/` and the new tour, slider and night sections at `/gallery/pass1.html`.

## Realism pass 2

Start at the project root with current LFS files, Node 24, Python with the project dependencies, Shapely 2, Playwright and Chromium. The [use register](interior_uses.md) can be checked from a clean clone. Replaying the initial GIS classification requires the separate GIS caches described in that guide. The following commands validate the attached room studies and the interactive version.

```bash
mkdir -p .tmp/p2
npm ci --prefix sandbox --ignore-scripts
node sandbox/shells.mjs
python scripts/interior_uses.py --check
node sandbox/fit_interiors.mjs --check
python scripts/verify_layouts.py
node sandbox/check_studio.mjs
python scripts/verify_interiors.py
python scripts/assemble_building.py --check
npm run offline --prefix sandbox
python scripts/package_sandbox.py
python scripts/realism_check.py --delivery --portable
python scripts/indoor_check.py
python scripts/interiors_gallery.py --check
python scripts/stage_gallery.py
python scripts/check_gallery.py
python sandbox/check_browser.py
python sandbox/check_browser.py --touch
python sandbox/check_visitors.py
python sandbox/check_visitors.py --touch
```

The following optional regeneration replaces generated assets. Work from a disposable project copy if you need the originals. Run after the shell extraction above. Use Blender 4.3.2 and a matching Chromium build. Browser image encoders and different font installations can change checksums. See [the building exporter](assemble_building.md) for the new-file rule on cutaways.

```bash
node sandbox/fit_interiors.mjs
node sandbox/check_studio.mjs --report
python scripts/export_interiors.py
python scripts/verify_interiors.py --report
for building in 10 17412 17339; do
  python scripts/assemble_building.py "$building" --cutaway -o ".tmp/p2/$building.glb"
  cmp ".tmp/p2/$building.glb" "realtime/cutaways/$building.glb"
done
blender -b --factory-startup --offline-mode --python-exit-code 1 -P scripts/blend_interiors.py -- build
blender -b --factory-startup --offline-mode master/Bentonville.blend --python-exit-code 1 -P scripts/blend_interiors.py -- attach
blender -b --factory-startup --offline-mode master/Bentonville.blend --python-exit-code 1 -P scripts/open_check.py
blender -b --factory-startup --offline-mode master/Interiors.blend --python-exit-code 1 -P scripts/blend_interiors.py -- render
```

For timing, use the materialized offline HTML from commit `277c2e1` for the baseline and the current offline build for the repeat. The previous city timing record is already stored in `reports/benchmark_after.json`. These commands replace the measured evidence. The archived samples remain the record of the delivered run. The gallery is served under `/gallery/interiors.html`.

```bash
git show 277c2e1:sandbox/BentonvilleSandbox.zip | git lfs smudge >.tmp/p2/prior.zip
unzip -p .tmp/p2/prior.zip BentonvilleWalk.html >.tmp/p2/prior.html
python sandbox/benchmark_inside.py before .tmp/p2/prior.html
python sandbox/benchmark_inside.py after
INDOOR_REVISION=1 python sandbox/benchmark.py after
python scripts/interiors_gallery.py
montage docs/inside/{bhs,bcc,home}_{before,after}.jpg -tile 2x -background '#172625' -geometry 516x323+2+2 docs/inside-comparison.jpg
python scripts/stage_gallery.py
```

## Realism pass 3

All commands run in the checkout root with current Git LFS content. Node 24, Chromium, Playwright, Blender 4.3.2 and Python with the project requirements were used. Use a clean working copy for regeneration. The earlier historical reports stay in place. The pass 2 HTML digest is the pass 3 baseline. The pass 3 after report must match both current builds of the portable HTML.

### Verify the shipped models

```bash
python scripts/creeks.py --check
python scripts/water_city.py --check
python scripts/blend_water_check.py
blender -b -t 3 --factory-startup --offline-mode master/Bentonville.blend --python-exit-code 1 -P scripts/open_check.py
```

Recreating the creek ribbons needs the existing raw Arkansas OSM extract, city polygon, terrain lattice and water and building tables. Run `python scripts/creeks.py`, then follow [the Blender water guide](aquatic.md). Once the original exterior and both surface files are available, `python scripts/water_city.py` builds the combined GLB. The full [rebuild script](../scripts/rebuild.sh) includes these steps. The base GLB stays unchanged so the existing inspection and coverage checks compare against exactly the same survey.

### Browser validation

Run the pass 2 navigation checks as well as the following. The dependency lock pins the Rapier compatibility package. Its WebAssembly and Apache license are bundled into both viewers. No online physics service is required.

```bash
npm ci --prefix sandbox --ignore-scripts
npm run offline --prefix sandbox
python scripts/package_sandbox.py
node sandbox/check_physics.mjs
node sandbox/check_physics.mjs --base-city
node sandbox/check_aquatic.mjs
node sandbox/check_frustum.mjs
node sandbox/studio/check_solids.mjs
node sandbox/check_swim.mjs
python sandbox/check_impacts.py --check
python sandbox/check_swimming.py
python sandbox/check_swimming.py --touch
python sandbox/capture_water.py
python scripts/water_delivery.py
python scripts/tide_gallery.py --check
python scripts/check_tide_gallery.py
python scripts/stage_gallery.py
```

Serve `.tmp/sandbox-public` locally as described in the [viewer guide](../sandbox/README.md). Run `python sandbox/check_water_links.py --port 3000` against that preview for the six swim launch links and the outdoor lane. The new gallery is under `/gallery/tide.html`. The [impact course](impacts.md) uses test roads in a separate browser page. The [swimming tests](../sandbox/check_swimming.py) interact with the displayed controls. Capture without `--publish` uses `.tmp/p3/capture`. Supply `--shore` for a quick shoreline test.

### Reproduce the comparisons

These commands overwrite the corresponding captures and measurements. Timing varies across runs, so keep the committed measurements for comparisons with the shipped version. For an updated release, inspect the generated `packages/BentonvilleSandbox.zip` and copy it to `sandbox/BentonvilleSandbox.zip` after checking it against the timed HTML. Run the previous gallery checks and the water checks, then use the packaging procedure above.

```bash
mkdir -p .tmp/p3
git show 37626b0:sandbox/BentonvilleSandbox.zip | git lfs smudge >.tmp/p3/prior.zip
unzip -p .tmp/p3/prior.zip BentonvilleWalk.html >.tmp/p3/prior.html
python sandbox/benchmark_water.py before .tmp/p3/prior.html
python sandbox/benchmark_water.py after
# Repeat the matched pair sequentially with other rendering jobs idle.
python sandbox/benchmark_water.py before .tmp/p3/prior.html --repeat
python sandbox/benchmark_water.py after --repeat
python sandbox/capture_water.py --publish
python scripts/tide_gallery.py
montage docs/tide/{pool,lake}_{before,after}.jpg -tile 2x -background '#192b2f' -geometry 560x350+2+2 docs/tide-comparison.jpg
python scripts/stage_gallery.py
```

## Realism pass 4

Start at the repository root with the checked-out LFS files and the same project dependencies. Chromium checks require the Python Playwright package and a Chromium executable. Set `CHROMIUM` if needed. The City with campuses glTF uses five relative buffers, each a standalone GLB. The GLB container headers are skipped with explicit buffer-view offsets. Keep `realtime/BentonvilleWater.glb` and `realtime/campuses/` beside the glTF.

### Verify shipped data and rebuild the browser

```bash
.venv/bin/python scripts/check_campus_models.py
.venv/bin/python scripts/campus_delivery.py
npm ci --prefix sandbox --ignore-scripts
node sandbox/check_assembly.mjs
.venv/bin/python scripts/campus_glb.py
.venv/bin/python scripts/campus_glb.py --check
node sandbox/check_assembly.mjs --packed
node sandbox/check_campus_contacts.mjs
npm run offline --prefix sandbox
python scripts/package_sandbox.py
.venv/bin/python scripts/realism_check.py --delivery --portable
python scripts/stage_gallery.py
python scripts/check_campus_gallery.py
python sandbox/check_campuses.py check
python sandbox/check_campuses.py check --touch
```

The camera checks start temporary loopback servers. For direct links, separately serve `.tmp/sandbox-public` as described in the [browser guide](../sandbox/README.md). Run `python sandbox/check_landmark_links.py --port 3000` to open all seven fragments, confirm one matching detailed download per launch and exercise drag, reset and keyboard menu controls. Test the swimming fragments separately with `python sandbox/check_water_links.py --port 3000`.

### Regenerate the assets

The [site reports](../reports/campuses.json) store projected camera positions and the authoritative triangle counts. The scripts contain the hand-authored architectural controls. No private reference file is required or read. In a working copy with the terrain, forest, West and water intermediates populated, run `.venv/bin/python scripts/campus_models.py`. This writes the runtime layers and assembly and builds the 8 m Blender inputs under `derived/campuses/`. In a full rebuild the master stage first runs `--layers` to avoid a dependency on the subsequent city export. The realtime stage generates the final glTF after the water layer.

See the [Blender steps](campus_blender.md#rebuild-and-verify) to regenerate and attach the campus library and render seven views. Rebuild the browser after changing the models, credits or sources. Replacing the timed package also requires fresh timings and captures. Use the following commands in a dedicated checkout to regenerate the evidence from the previous release and the new HTML. Leave other rendering jobs idle. Never supply a private photo to a build or packaging command.

```bash
mkdir -p .tmp/p4
git show 3b18726:sandbox/BentonvilleSandbox.zip | git lfs smudge >.tmp/p4/prior.zip
unzip -p .tmp/p4/prior.zip BentonvilleWalk.html >.tmp/p4/before.html
python sandbox/check_campuses.py before .tmp/p4/before.html --publish
python sandbox/check_campuses.py after --publish
cp packages/BentonvilleSandbox.zip sandbox/BentonvilleSandbox.zip
bash scripts/landmark_sheets.sh
.venv/bin/python scripts/campus_delivery.py
python scripts/check_campus_gallery.py
python scripts/stage_gallery.py
```

The contact sheets need ImageMagick and DejaVu Sans. The authored screenshots use fitted lenses. The older browser has a fixed 58° lens, so its screenshot uses a centered crop. The performance test instead drives the same daylight camera and uncropped 960 × 600 browser in both versions. Earlier release timings describe historical builds. Recreating those historical snapshots requires the corresponding release's HTML, including its original attribution text.

## Pass 6 · Entrances and streaming

Use the [building and tile instructions](entries6.md) for a checkout with LFS files. The world stage now builds the register and entrance model after the street and vegetation layers. The master stage needs Node and the sandbox dependencies for the 8 m version. Keep the original survey and room reports. The sampler, geometry patches and entry checks depend on their order and source keys. Check [the standalone BTA loader](BTA6.md) separately after re-exporting any tiles.
