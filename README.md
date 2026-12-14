[![Street and room views from newly modeled buildings](docs/entries-comparison.jpg)](gallery/entries.html)

# Bentonville, Arkansas · 3D city model

This georeferenced reconstruction covers the full 92.72 km² municipal terrain. It combines [July 2025 USDA aerial photography](docs/refreshed_imagery.md), mapped features and roof observations from several years. The [dated site register](docs/changes.md) links eight 2026 records and four 2027 municipal estimates. These estimates describe planned work. A verified 2027 survey is unavailable. One scene unit equals one projected metre.

**All 19,365 city footprints have 3D models and walk-in entrances.** The [building register](docs/volume6.md) distinguishes 17,411 previous models and 1,954 additions with estimated heights. Two supplemental entries cover West High in Centerton and the Crystal Bridges north addition. Roofs, doors and furnished layouts include design estimates. Street, sidewalk, cycling and trail surfaces have solid profiles. Most widths are estimates. Position, roof height, street detail and photographic realism fall short of the requested targets. See [validation results](VALIDATION.md) and [open issues](BLOCKERS.md) before using the model.

## Walk in or load the map

[Play offline](https://github.com/Rsign1279/Bentonville-3d/raw/refs/heads/main/sandbox/BentonvilleSandbox.zip) · [Six building tours](gallery/entries.html) · [Pressure tests by type](docs/pressure6.md) · [BTA 6ix integration](docs/BTA6.md) · [Build and verification](docs/entries6.md)

For the streaming package, pull the Git LFS files and run `python scripts/stream_package.py` from the repository root. Extract `packages/BentonvilleStream.zip` and serve the extracted directory over HTTP. The [loader](streaming/BentonvilleStream.ts) uses metre coordinates, two visual levels, Rapier collision meshes, navigation graphs and room entry metadata. The BTA repository remains separate.

## Explore the city

**[Download the offline sandbox](https://github.com/Rsign1279/Bentonville-3d/raw/refs/heads/main/sandbox/BentonvilleSandbox.zip)**. Extract the ZIP and open `BentonvilleWalk.html` in a WebGL 2 browser. See the [controls and local server guide](sandbox/README.md) for other options.

* The starting view shows [Clarendon Heights](docs/clarendon.md). Select **Show lots** for all 74 parcels or **Enter a home…** for any of the 72 residential lots. Lot 37 uses a measured construction frame. Inspect the [sidewalks and driveways](docs/clarendon_roads.md) and [illustrative exterior trim](docs/clarendon_trim.md) up close.
* Choose **Bentonville Community Center** to see the [roof and entry](docs/bcc.md), [courts, parking and planting](docs/bcc_site.md). The menu includes 48 places and 12 dated project records.
* Walk toward a door with **W** or the joystick. Cross the threshold to enter. Follow the signs inside, walk back out, or press **Esc**. Use **I** for lights. The [room guide](docs/rooms6.md) covers stairs, furniture and clearance. You can still pick a building or use **Open shell** to inspect the plan.
* Press **G** for a nearby entrance or **B** to enter a directory number and select **Go to front door**. Try 17493 for a café or 17508 for a classroom. The [street and room gallery](gallery/entries.html) pairs six approaches with their interiors. The original [ground visits](docs/ground_visits.md) remain available as a survey view.
* Select **Drive** or press **V**. Hold **W** to accelerate, use **A** and **D** to choose turns, **S** to reverse and **Space** to brake. The **I-49** button jumps to the interstate. The car follows [mapped roads](docs/driving.md). Press **N** or select the moon for night lighting.
* Open [the district gallery](gallery/pass1.html) locally for 16 new views, six before-and-after sliders and three night scenes. [Photo credits](CREDITS.md) identify the photographers, licenses and the features visible in each reference.

## Realism pass 5 · Street views and Ozark terrain

Open **Graphics & drives** using the sliders in the upper right. Choose Southwest Twining Road, East Central Avenue or I-49. Press **W** to accelerate and **C** to switch between the chase view and the driver's seat. The camera holds its position behind the vehicle with a short delay and widens its field of view at speed. **Automatic** selects Low for software rendering and High for capable desktop GPUs. Medium and Ultra are also available. See the [sandbox guide](sandbox/README.md) for the manual settings and URL options.

[Six interactive comparisons](gallery/world.html) · [Side-by-side screenshots](docs/world-comparison.jpg) · [Street studies in Blender](docs/world_blender.md) · [Validation](VALIDATION.md#16--realism-pass-5) · [Rebuild](docs/WORLD_BUILD.md)

The city now uses a 64 km regional terrain backdrop from USGS 3DEP. The detailed survey area and playable boundary are unchanged. The shared model adds [street furniture and residential details](docs/verges5.md), [new tree meshes](docs/woodland5.md) at the existing 115,000 sites and [vehicle geometry](docs/drive5.md). [Traffic and pedestrians](docs/traffic5.md) move in the browser. Blender and glTF show representative poses at the drive starts. The new street views use original artwork and procedural finishes. See [credits](CREDITS.md#world-rendering) and [limitations](BLOCKERS.md#realism-pass-5).

## Realism pass 4 · Four landmarks in seven views

Press **L** or choose **Landmark views**. Pick a camera, change the light to **Day**, **Dusk** or **Night**, then select **Enter building**. **Exit** returns to the exterior. **R** restores the selected camera. Walk, fly, drive and swim remain available. The schools and Community Center retain their safe-zone labels.

Open [the comparison gallery](gallery/campuses.html) from a local checkout for matching views of the previous model and the revision. Switch between the live scene captures and Blender Cycles. The gallery can compare a private local photo beside either render. It clears the photo when changing views. No supplied photo is bundled or used as a texture.

| Views | Landmark | What to inspect |
|---|---|---|
| 1–2 | [Crystal Bridges](docs/crystal4.md) | Ribbed copper spans, lamps, glazing, ponds and the north addition. Both angles show the expanded campus. |
| 3–4 | [Community Center](docs/bcc4.md) | Brick canopy piers, lanterns, entry drive and a LiDAR-fitted red slide. |
| 5–6 | [Bentonville High](docs/bhs4.md) | The campus plan, field, parking courts, cream lettering and gate. |
| 7 | [West High](docs/west4.md) | Metal-clad wings, entrance and striped bus court in Centerton. |

[Web comparisons](docs/campus-comparison.jpg) · [Blender views](docs/campus-plates.jpg) · [Open the cameras in Blender](docs/campus_blender.md) · [Validation](VALIDATION.md#15--realism-pass-4) · [Rebuild](docs/rebuild.md#realism-pass-4)

## Realism pass 3 · Water and collisions

Select **Swim** or press **M**. Pick **Community Center** and choose **Enter pool**, or go directly to Lake Bentonville, Jackson Lake, a pond, the outdoor pool or a creek. You can also walk in from a clear bank. Move to start breaststroke. Stop to tread water. Use **T** for freestyle, **Q** to dive and **E** to surface. **X** approaches a nearby exit and climbs out when clear. **Esc** ends a swim and returns you to your starting view. Touch controls do the same things. The breath display recovers at the surface.

[Swim gallery](gallery/tide.html) · [Before and after](gallery/tide.html#compare-lake) · [Water and physics tests](VALIDATION.md#14--realism-pass-3) · [Blender guide](docs/aquatic.md) · [Credits](CREDITS.md)

The [sandbox](sandbox/README.md) checks movement against the city, terrain and obstacles with Rapier. The driver follows mapped streets and checks the swept chassis through each turn. Cars brake and rebound on hard contact. Release the accelerator and reverse to back away. See the [collision model](docs/physics.md) and [high-speed tests](docs/impacts.md).

The [combined city GLB](realtime/BentonvilleWater.glb) adds water films and stream channels to the original exterior. The linked [Blender master](master/Bentonville.blend) includes the city water layer and three additional scenes. Open [the lake](realtime/aquatic/lake.glb) to see a ten-second animation, or inspect the [recessed pool](realtime/aquatic/pool.glb). The [master water library](master/Aquatics.blend) includes all three views. Collision response and swimming controls are implemented in the browser. Visible bed depths, wildlife, water clarity and most creek widths are illustrated. This is unsuitable for decisions about real swimming or boating.

## Realism pass 2 · Visit the interiors

Press **B** and choose a featured interior. Try **Bentonville High School** (10), **Bentonville West High School** (17412) and **Bentonville Community Center** (17339). The schools each have a classroom, locker hall, gym, cafeteria, library, front office and lab. At the center, visit the welcome desk, pool, courts, fitness room and studio. Use the arrows or **[** and **]** to visit each room. The schools and center feature positive, family-friendly activities.

Explore the [room gallery](gallery/interiors.html) for all 37 designs, eight entry comparisons and six Blender renders. [45,381 placements](reports/interior_layouts.json) fit the mapped outlines in plan. Rooms are separate illustrations. Dimensions, floor plans, furniture, signs and fictional occupants are inferred. The model cannot establish conditions inside a particular home or reproduce a verified 2027 interior.

![Bentonville High, the Community Center and a Clarendon Heights home, original entries on the left and furnished studies on the right](docs/inside-comparison.jpg)

In Blender, use the scene selector and search for **Interior study**. Press Numpad 0 for the room camera and F12 to render it. The master starts outdoors. The city GLB retains its original measured shells. The [room GLBs](realtime/interiors) supply the furnished models separately, keeping the city lightweight. Use the [assembly guide](docs/assemble_building.md) to export a building by number, or open these cutaways directly.

[High School](realtime/cutaways/10.glb) · [West High](realtime/cutaways/17412.glb) · [Community Center](realtime/cutaways/17339.glb) · [Frame times and checks](VALIDATION.md#13--realism-pass-2) · [Original work and source credits](CREDITS.md)

| File | What to do |
|---|---|
| [Blender master](master/Bentonville.blend) | Open in Blender 4.3.2. Keep the entire `master/` folder together, including `Aquatics.blend`, `Architecture.blend`, `Campuses.blend`, `Interiors.blend`, `Ozarks.blend`, `Portals.blend`, `Relief.blend`, `Streets.blend`, `tiles/` and `finishes/`. |
| [Full exterior with new buildings and doors](realtime/BentonvilleEntries.gltf) | Keep the complete `realtime/` directory. Run `.venv/bin/python scripts/entries_glb.py --pack` for a single GLB. Interiors and game logic run in the sandbox. |
| [World model with the street layer](realtime/BentonvilleWorld.gltf) | Use the complete `realtime/` folder with a glTF 2.0 loader supporting `EXT_mesh_gpu_instancing`. The seven buffers include the four campuses, water city, street layer and material data. |
| [City with all four campuses](realtime/BentonvilleCampuses.gltf) | Keep the `realtime/` folder intact. The glTF references `BentonvilleWater.glb` and [four separate GLB files](realtime/campuses). Use a glTF 2.0 loader with `EXT_mesh_gpu_instancing`. The sandbox handles interaction, room loading and changing illumination. |
| [Exterior city GLB](realtime/Bentonville.glb) | Open in a glTF 2.0 viewer with `EXT_mesh_gpu_instancing`. The 92.6 MB model uses a 32 m terrain grid, measured roof relief where supported and 115,000 tree instances. [Compatibility and checks](docs/realtime.md). |
| [Dimensions in metres](reports/dimensions.csv) | Read the axis spans and volume of each connected part in the optimized model, including separate tree trunks and crowns. See the [measurement guide](docs/volumes.md). |
| [Comparison gallery](gallery/index.html) | Open the local HTML file in a browser. Compare 32 aerial and five eye-level renders with annotated USDA imagery at 32 locations. All reference images look down from above. |
| [Landmark register](docs/landmarks.md) | Inspect the mapped sites, roof traces, facade references and construction-date exclusions. |
| [Acceptance report](VALIDATION.md) | Inspect coverage, individual residuals, view reviews, topology and file checks. |
| [Progress log](PROGRESS.md) | Review the phase checkpoints and delivery status. |

In Blender, select frame 1 for afternoon or frame 2 for blue hour. The scene uses Cycles, a baked sky environment and sunlight. Its 8 m terrain supports 151 textured tiles. To see all foliage, render an active camera with F12. The canopy Geometry Nodes modifiers are disabled in the interactive viewport to limit memory use. Enable their monitor icons for interactive previews. To inspect editable street, cycling and trail axes and footprints with unresolved heights, enable the **05 Survey guides** collection in the Outliner. These lines are excluded from renders.

For an offline gallery served over loopback, run the following from the project root and open [the local gallery](http://127.0.0.1:8765/gallery/).

```bash
python3 -m http.server 8765 --bind 127.0.0.1
```

The [paving](docs/paving.md), [road paint and vehicles](docs/markings.md), [water](docs/water.md), [architectural details](docs/facade_depth.md) and [additional surveyed buildings](docs/infill.md) are closed meshes. The browser adds [close-up tree detail](docs/forest-detail.md) and solid procedural window trim when approaching buildings.

## Realism pass 1

New [landmark geometry](docs/places.md) includes the Crystal Bridges roof folds, Amazeum entry, library rotunda, school and market roofs, Memorial Park courts and a Lake Bella Vista Trail bridge. The [corridor](docs/corridors.md) and [street](docs/streetscape.md) layers add raised lane markings, medians, fences, 311 signs, roadside equipment and 182 additional parked vehicles. [Facade sheets](docs/finishes.md) cover ordinary walls. The [planting model](docs/plantings.md) adds 32,881 trees. Blender uses [80,000 ground-cover instances](docs/understory.md) while the viewer streams nearby vegetation and stone clusters from a wider candidate set.

Coverage and visual fidelity vary by district. The shell model omits most real passageways, storefronts and private interiors. Small details use estimated dimensions and materials. Only eight individually mapped streetlamps have point lights. The additional West High terrain lies in Centerton and is disconnected from the Bentonville road model. See [known gaps](BLOCKERS.md) and [checks](VALIDATION.md).

[Read the visual comparisons](docs/reference_review.md) for 40 views, including corrected colors at the Walmart Museum and Peel Mansion. The matched sandbox screenshots below show the Square and Crystal Bridges before the pass on the left and after on the right. [Frame measurements](VALIDATION.md#12--realism-pass-1) use software WebGL. A hardware GPU is recommended for exploration.

![Square and Crystal Bridges, before on the left and after on the right](docs/pass1-comparison.jpg)

### Pack a single GLB

For the **current exterior**, run `.venv/bin/python scripts/world_glb.py --pack` after installing the verification dependencies. Open `packages/BentonvilleWorld.glb` (150 MB). The [linked model](realtime/BentonvilleWorld.gltf) in Git LFS contains the same scene in smaller parts. Use the browser for streaming, animation, furnished rooms and lighting controls.

The [earlier campus assembly](realtime/BentonvilleCampuses.gltf) uses five Git LFS buffers so no repository file exceeds 100 MB. For a single 115 MB exterior model, run `.venv/bin/python scripts/campus_glb.py` after installing the verification dependencies. Open `packages/BentonvilleCampuses.glb` in a loader with mesh instancing. Use the sandbox for the furnished interior transitions and lighting controls.

## Coordinates

Blender uses local east, north and up. Add 391,000 to X and 4,025,000 to Y for NAD83 / UTM zone 15N (EPSG 26915). Add 350 to Z for elevation in metres. The NAVD88 interpretation of the state terrain is supported by a [USGS raster comparison](docs/elevation.md). The GLB uses right-handed Y-up coordinates, so the corresponding glTF position is (X, Z, −Y). [Datum conversion](scripts/georef.py) and [survey checks](docs/controls.md) document the remaining uncertainties. Do not use the model to set construction grades or locate property lines.

## Open and verify a checkout

The expanded project ZIP already contains the binary assets. In a Git checkout, use Git LFS to materialize them. The [delivery record](BLOCKERS.md) includes the earlier transfers and known limitations. To test the current main revision in a clean checkout run `bash scripts/verify_delivery.sh --remote` after setting up the verification dependencies.

```bash
git lfs install --local
git lfs pull
git lfs fsck
```

From the project root, install the validation dependencies and check both files. Blender supplies its own Python interpreter.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/realtime_check.py
.venv/bin/python scripts/check_campus_models.py
.venv/bin/python scripts/campus_delivery.py
.venv/bin/python scripts/ozark_maps.py --check
.venv/bin/python scripts/ridge.py --check
.venv/bin/python scripts/world_glb.py --check
.venv/bin/python scripts/world_delivery.py
blender -b -t 4 --factory-startup --offline-mode master/Bentonville.blend --python-exit-code 1 -P scripts/open_check.py
```

## Rebuild from data

Use a separate working copy. Processing writes generated assets in place. Install Bash, Python 3.12, Node 24 with npm, Blender 4.3.2, Inkscape, DejaVu fonts and Poppler. Set up the Python environment above and follow the [world build guide](docs/WORLD_BUILD.md) and [data preparation stages](docs/rebuild.md). Allow at least 12 GB free on a volume below 70% utilization. The raw source cache is excluded from Git. The source services and pinned daily extract must be available for a new download.

```bash
npm ci --prefix sandbox
bash scripts/rebuild.sh --preflight
bash scripts/rebuild.sh
bash scripts/gallery.sh
```

For recovery from the separate history ZIP, extract it and run `python3 History/restore.py recovered-city` from the extraction directory with Git and Git LFS installed. The destination must be new. The script checks the recorded commit, restores LFS objects, validates the working tree and sets the original GitHub remote. It makes no upload. [Packaging script](scripts/package.py) and [restore script](scripts/restore.py) describe the archive format.

## Credits and reuse

Keep these credits and the [complete source, license and modification ledger](SOURCES.md) with the model and its views. The sources have different licenses and survey dates.

* © OpenStreetMap contributors via Geofabrik, [ODbL 1.0](https://www.openstreetmap.org/copyright). OSM-derived databases retain applicable share-alike terms.
* City of Bentonville GIS Department (#COBGIS), limits, plats, permitting, planning, transport, inventory and survey comparisons. The public services specify no separate open redistribution license.
* Arkansas GIS Office, ADOP 2023 photography with free reuse, elevation and composite structures with contributions from FEMA, ORNL, Microsoft and USGS. The Arkansas GIS Hub links to [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Individual elevation and structure service terms are unspecified.
* USGS 3DEP and The National Map, public-domain elevation and LiDAR. USDA FPAC-BC GEO, National Agriculture Imagery Program, public-domain imagery with attribution. The 2025 imagery was resampled, tiled and applied to surfaces for illustration.
* Microsoft Global ML Building Footprints, [CDLA Permissive 2.0](https://cdla.dev/permissive-2-0/).
* Meta and World Resources Institute, 2024, High Resolution Canopy Height Maps, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Source imagery for CHM © 2016 Maxar. Accessed 13 December 2026. Derived canopy peaks, heights and radii were combined with airborne returns.
