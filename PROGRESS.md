# Bentonville reconstruction log

Progress records validated milestones, not acceptance of the replica. See VALIDATION.md for the final gates.

| Phase | Checkpoint and evidence |
|---|---|
| 01 · Plan | Repository cloned on main. LFS rules pushed first, remote HEAD verified. Blender 4.3.2 opened headless and imported NumPy. Python GIS stack initialized. City boundary tested in reports/extent.json. 30 GiB initially free, project budget below 24 GiB. |

**In progress** · Acquire and compare terrain, imagery, structure, street and vegetation sources.
**Next** · Build ground and road layers, buildings, landmarks, vegetation, materials, optimization, independent checks and delivery in sequence.

## Design decisions

Use NAD83 / UTM 15N, one projected metre per Blender unit. Subtract (391000, 4025000, 350) for numerical stability. Preserve the vertical datum of the DEM. Sample survey rasters on a shared lattice and retain source IDs for audit. Build tiled textured meshes in Python, assemble the master in Blender, and provide binary glTF. Use measured heights wherever possible. Identify missing information explicitly. Keep acquired datasets and working caches out of Git.

### 02 · Acquisition

Completed raster and vector intake checks in reports/inputs.json. The 116 image exports cover the polygon plus 250 m. The 1 m DEM passed the range check over 374 km². Direct native CRS output from the city avoids a systematic shift. The revised area is 92,722,644.5 m². The defined ESRI transformation was checked against a second service projection. Separate LiDAR generations and control sources continue processing. The early Git LFS round trip produced a decoded index image in a separate clone.

**In progress** · Construct and check the terrain solid and transport data.
**Next** · Building consolidation and height assignment.

### 03 · Terrain and transport

Both terrain solids passed directed edge, orientation and nonzero-area tests. Model plan area is 109.26 km² including a boundary apron, with 0 m² missing from the municipal polygon. The 8 m grid has 3,472,212 triangles and the 32 m grid has 227,856. The route layer has 12,076 draped lines and 309,107 vertices. Street furniture passed separate edge checks. GIS widths are sparse, so measured stripes, crossings and curb appearances rely largely on the aerial texture. No survey of all curb heights is available.

**In progress** · Building height recovery, intersection checks and roof meshing.
**Next** · Landmark-specific roof traces and facade work, then vegetation.

### 04 · Buildings

The merged footprint table has 19,293 valid rows. The intermediate inventory has 16,019 height assignments. After temporal screening, the initial meshing pass produced 16,011 closed solids. Both the directed-edge census and numerical comparison of stored upper-quartile roof heights passed. The remaining outlines are retained as on-ground GIS guides. See reports/footprints.json for per-source denominators. The 2015 and 2025 LiDAR generations have incomplete coverage. Five 2025 tiles contain 70,794,432 source returns.

During this phase route segments were split exactly at triangle edges. The revised layer contains 494,815 vertices with maximum sampled vertical discrepancy 0.000181 m. GitHub HTTPS began returning upstream HTTP 503 during phase 02. Commits remain local until a successful retry is verified.

**In progress** · Check landmark date conflicts and facade charts.
**Next** · Vegetation, material and lighting, then LOD export.

### 05 · Landmark detail

Checked all 30 camera sites against the polygon, assigned 40 date and material rules and traced 29 roof areas. Of those, 25 have at least five LiDAR observations. The courthouse and museum front panels passed orientation and UV checks. Initial eye-level QA exposed lettering distortion. The wall charts now follow rectified parapet measurements and use nonrepeating image edges. The Compton Gardens roof was capped against the measured 2 m inset single-return maximum. The northern Crystal Bridges extension is represented only as an outline where older measurements predate construction. Removing two more preconstruction estimates reduced the final building count to 16,009 solids plus 3,284 unresolved outlines.

**In progress** · Canopy and street assets.
**Next** · Assemble physically based materials and verify daylight renders.

### 06 · Canopy and street assets

Validated 82,200 placements against the master terrain and exclusions, including 61,107 heights based on LiDAR. The five prototype meshes have paired edges and positive volumes. Three trees have observed needleleaf tags. Modelled crowns are procedural, and only 176 of 5,141 municipal tree locations have a modelled stem within 5 m. The street layer contains 348 mapped assets. Each of its 2,791 solid components passed topology tests.

**In progress** · Check the material library and initial renders.
**Next** · Test optimized glTF, gallery and portable opening.

### 07 · Materials, sun and Blender assembly

A fresh factory-settings Blender process loaded both relative libraries, checked 317 distinct image paths by decoding the assets, and verified all 33 camera objects. Mesh vertices, face indices and material IDs matched the intermediate geometry. The sky is a linear EXR baked in Cycles from Nishita, with a separate 42° sun. A bilateral compositor pass uses diffuse albedo as an edge guide. First renders prompted a change to the courthouse camera, bounded tree whorls with physical twigs and rectified facade charts. Geometry tests were repeated after those changes.

**In progress** · Check the portable LOD.
**Next** · Validate exported files and compare the gallery with real imagery.

### 08 · Optimized export

The 44,282,464-byte binary glTF passed schema, accessor, face winding, image and connected-solid checks. A separate Trimesh read matched all 1,240,904 stored triangles, including 17 landmark meshes. There are 82,200 instances. Readback sampled 16,009 building bases for contact with the 32 m lattice. The embedded-image count is 316. This pass checks file structure and placement. Real-time frame rate remains device dependent.

**In progress** · Review rendered views against the 30 USDA windows and record control residuals.
**Next** · Verify a clean clone with Git LFS assets.

### 09 · Validation and corrections

Compared 64 named intersections, 28 landmark vertices, 15 survey marks and two 64-building samples. Full residuals and shortcomings are in VALIDATION.md. All 33 renders were reviewed against 30 mapped NAIP windows. The review prompted fitting the central square to 184 edge returns and 105 elevated returns. Rebuilt the street assets and both models, rerendered the affected views, and repeated topology, GLB and Blender checks. The updated binary glTF is 44,316,712 bytes with 1,243,592 stored triangles. All images in the comparison viewer loaded in an isolated headless Chromium process using a local HTTP server. Keyboard navigation, wrapping and widths of 320, 390, 768 and 1360 px passed.

**In progress** · Reprocess a separate copy of the cached inputs. Verify the deliverable checkout and recover the upstream push.
**Next** · Record the final Git state and archive a clean, usable project.

### 10 · Packaging and delivery

**Completed** · A clean local clone at `c2124fb` passed Git and LFS checks, GLB validation, Blender factory startup, library and image checks and a downtown render. A separate build from the 4.6 GB cache passed processing from sources through controls. GLB bytes, tested master geometry, texture pixels, 30 annotated maps and 41 numeric or graphical reports matched. The release tree includes all rebuild and delivery scripts. Git LFS holds the master, optimized model and gallery. Git excludes the raw inputs, processing cache and portable archives.

**In progress** · Remote publication is blocked. The first three commits reached GitHub. Later phase commits are local because Git and LFS have repeatedly received HTTP 503 errors. A read of GitHub main confirmed `76e75f7`. See [blockers](BLOCKERS.md). The working copy and portable archives provide local recovery.

**Next** · Retry Git LFS transfer, a fast-forward push and the GitHub clone test using [the verification script](scripts/verify_delivery.sh) when the connection works. Additional surveyed building, road and street-level observations are needed to close the open [acceptance tests](VALIDATION.md).

### Browser exploration and GitHub recovery

**Completed** · Once connectivity returned, all 341 LFS history objects transferred, the 12 commits through `162945e` passed a secret scan and GitHub main matched that checkpoint. A fresh clone from GitHub passed both asset checks and rendered the downtown test frame. The [browser sandbox](sandbox/README.md) adds walk and fly modes, terrain sampling, projected building collision and 30 destinations. The browser and single-file builds reconstruct the same GLB hash. Desktop keyboard, mouse, destination changes and mode changes passed in Chromium. A 390 px touch emulation loaded the standalone document over loopback with no additional assets and switched between both modes.

**In progress** · The remaining geographic and visual limitations are tracked in [VALIDATION.md](VALIDATION.md).

**Next** · Incorporate additional survey evidence before claiming broader geographic accuracy.

### 11 · Volumetric reconstruction

**Completed** · All 12,076 mapped route midpoints touch a modeled surface. Both detail levels contain solid pavement, water surfaces, street markings, parked vehicles, architectural relief and 1,078 additional airborne-survey building volumes. The optimized model preserves 4,540 ordinary roofs with nonconstant height. Its 25,774 stored connected components, including plant prototypes, passed positive X, Y and Z span, nonzero triangle area, paired-edge and signed-volume tests. The readback sampled the bases of all 17,087 structures. A third linked Blender library keeps streets below the GitHub file size limit. A fresh Blender process read all three libraries and 317 images.

**In progress** · Regenerate the 33 camera views and annotated comparison maps. Validate delivery of the current viewer and models.

**Next** · Recheck the new GitHub checkpoint and portable downloads.

### 12 · Interactive dimensions and delivery checks

**Completed** · GitHub main matched the phase 11 commit `b4de3c0`. We regenerated all 33 Cycles views, compared the renders with 30 overhead references and tested the gallery. The [viewer](sandbox/README.md) measures a selected mesh in three axes. The exported inventory contains 190,166 placed parts. The browser and portable version match the GLB digest. Desktop and touch inspection passed along with a 1,262-sample [comparison test](sandbox/check_inspect.mjs). See [validation](VALIDATION.md) for measurements and geographic limits.

**In progress** · Additional evidence for unsupported buildings and local street detail remains outstanding. Photography alone cannot supply verified depth for every visible object.

**Next** · Use [the delivery check](scripts/verify_delivery.sh) after each publication to verify the remote tip, LFS files, GLB, linked Blender master and a test render from a new checkout. New independent surveys are needed to resolve the remaining 2,206 building heights and the positional outliers.

### 13 · Walkable parts of building models

**Completed** · [Indoor mode](docs/entry.md) passed the entry, floor, movement and outside-wall rejection checks for all 17,087 existing buildings in the phase 12 export. A desktop browser test selected the Walmart Museum, entered the shell, moved, switched X-ray, exited, re-entered with the keyboard and restored the outside view. No private interior layouts were assumed.

**In progress** · Replace dated aerial coverage, model Clarendon Heights, improve Bentonville Community Center and identify dated 2026 changes and 2027 plans.

**Next** · Check all entry points again with the new meshes and verify both deliverable formats from GitHub.

### 14 · City imagery and dates

**Completed** · The phase 13 checkpoint reached GitHub at `19c257c`. Replaced 151 terrain JPEGs from 59 July 2025 USDA image requests, checked every output digest and decoded every image and mask. The resulting 2025 imagery also supplies ordinary building roofs. Checked twelve dated records against local snapshots. Four 2027 estimates are separated from the 2026 record group.

**In progress** · Assemble the detailed neighborhood and community center, remove superseded geometry and add the dated destinations to the viewer.

**Next** · Export, recheck the entire building index, render the new cameras and verify the current files against GitHub.

### 15 · Clarendon Heights and Bentonville Community Center

**Completed** · Phase 14 reached GitHub at `8f8d702`. Added 72 measured homes, 74 numbered lots, sidewalk and driveway surfaces, and a new community center with its entrance, roof details and recreation grounds. The revised master passed Blender readback. The optimized file has 209,161 measured parts after instancing. All 17,159 entry points passed the [room test](reports/rooms.json). Desktop and touch navigation passed. The gallery now has 37 rendered views. Added a [portable sandbox](sandbox/BentonvilleSandbox.zip) through LFS.

**In progress** · Validate delivery and provide access to the map locations of footprints without supported heights.

**Next** · Check the remote branch, open the master from a clean GitHub checkout, repeat browser asset checks and verify the archives.

### 16 · Building finder and additional survey coverage

**Completed** · GitHub main received phase 15 at `767afde`. Reprocessed the four site clouds and recovered the complete USGS 15SUA860190 point cloud after interrupted downloads. Compared with phase 15, 253 buildings gained solid survey models, 16 changed and one older estimate lost support. Rebuilt the master, GLB, texture checks, 209,413-part inventory and six affected renders. The remaining cameras retained their phase 15 views. The [gallery](gallery/index.html) passed 37-view navigation and width checks. The [entry report](reports/rooms.json) covers 17,411 shells, 1,954 ground-only building footprints and the additional Crystal Bridges north wing. The [building finder](docs/directory.jpg) opens by number or proximity. The terrain-only fallback preserves unknown heights. Both portable and network builds reconstructed the saved model.

**In progress** · Publish this checkpoint and verify the final commit in a new GitHub checkout. Use [the remote verification script](scripts/verify_delivery.sh) to repeat the checkout and Blender test. Final archive digests and verification results accompany the delivery outside Git.

**Next** · Future revisions need citywide point coverage, verified interiors, surveyed control data and post-construction observation before claiming 2027 conditions. The dated register preserves the city’s estimates.

### 17 · Realism pass 1 baseline

**Completed** · GitHub and the clean checkout matched `f455de2`. The previous delivery check loaded all 317 images and 37 cameras, produced a downtown test frame and rebuilt 167 browser assets. Captured the portable version at six sites and measured four synchronized camera turns at 960 × 600 on Chromium SwiftShader, with 40 samples after warmup. [Baseline data](reports/benchmark_before.json) include frame times and draw counts.

**In progress** · Expand GIS-based roadside, landmark and plant detail, add drive and night modes, and optimize drawing of existing geometry.

**Next** · Measure the same routes again. Check licenses and rebuild all assets and gallery images from the enhanced scene.

### 18 · District details, field evidence and measured extensions

**Completed** · Repeated the baseline from a clean pre-pass build at idle. Verified 13 attributed photos, 8 aerial windows and 65 sampled colors. Reconstructed the West High roof and both missing additions from 2025 returns on a separate Centerton terrain patch. Added surveyed planting sites, habitat samples, two levels of detailed corridors, park fixtures, landmark relief and a routable street network. Cross-checked 30 duplicate parked vehicles and six repeated BCC amenities against the existing model and removed them from the additions. Blender verified all 80,000 ground cover placements and the city canopy now totals 115,000 tree instances. Depth audits passed on both grids.

**In progress** · Review the new camera views, fine-tune materials and finish the Blender, GLB and viewer builds.

**Next** · Repeat browser controls, render checks, matched frame measurements, GitHub verification and portable package checks.

### 19 · Integrated master, GLB and interactive city

**Completed** · Reopened the linked Blender project with factory settings and compared its saved faces to the generated data. Verified 319 images, 115,000 tree placements, nine ground-cover variants, eight lamp positions and separate day and night frames. The GLB has 82,443 closed components before instancing and 312,435 measured parts after expansion. Verified 17,412 sandbox shells and 1,955 ground visits, including the West High terrain and entry. Both packaged and served viewers reconstructed the 92,585,668-byte export. The new driving, habitat, selection and camera tests passed. Updated the museum frontage using the October 2026 photograph and corrected the Peel Mansion and Crystal Bridges roof colors.

**In progress** · Capture final images, review day and night views, repeat desktop and touch navigation on the final export and measure frame times in the same browser as phase 17.

**Next** · Regenerate both galleries, finalize the evidence and documentation, push, then independently verify the remote checkout, regenerated browser files and downloads.

### 20 · District gallery, final browser checks and delivery

**Completed** · Confirmed the phase 19 commit `d5a2eaf` on GitHub. Regenerated the 37 comparison renders, 16 tours and two night renders. Rechecked the revised museum, downtown and Peel Mansion frames. Verified 40 visual review hashes and 68 distinct images including matched sandbox captures. Added the tour gallery, six sliders, three night views and a repeatable browser test. Both galleries passed navigation and layout checks at widths of 320, 390, 768 and 1360 pixels. The local preview server returned 272 expected files with matching bytes.

**Completed** · Corrected collisions on white cars and verified three positions on all 182 added vehicles. Repeated desktop and touch navigation on the new package, together with room, driving, picking, vegetation, camera and asset checks. The matched browser runs measured a median of 1,236.85 ms before and 703.50 ms after on CPU WebGL. See the [acceptance report](VALIDATION.md) for results and [comparison notes](docs/reference_review.md) for remaining discrepancies.

**In progress** · At this checkpoint the final archive generation, remote verification and independent rebuild follow the commit. The [delivery check](scripts/verify_delivery.sh) requires a clean tree and the exact remote revision. The final local receipt at `packages/LOCAL_CHECKS.txt` records the tested revision, archive hashes and fresh checkout evidence outside the tracked tree.

**Next** · Preserve the dated coverage distinctions and the inspection list in [BLOCKERS.md](BLOCKERS.md). Further visual work needs more recent elevation observations and licensed facade references. The present measurements do not establish smooth GPU performance or uniform photographic fidelity.

### 21 · Interior baseline and room design

**Completed** · Resumed on GitHub main at `277c2e1`. Extracted 17,412 envelopes from the shipped GLB. Captured eight original entry views and used six for ten synchronized turns each, with two additional warm-up turns per site. The original portable HTML matches the phase 20 timing record. Median entry-view frame time was 1,343.5 ms on CPU WebGL.

**In progress** · Fit interpretive room studies to the public building outlines. Use public place and land-use evidence for programs, and keep actual private layouts unknown. Use original furniture, positive activities and procedural finishes. Keep the original full footprint available for inspection.

**Next** · Verify the room footprints, optimize the visitor, build the Blender and GLB room assets, then repeat the browser, performance, gallery and checkout tests.

### 22 · Model construction and geometry audit

**Completed** · Assigned 45,381 room studies to 17,412 enterable volumes. Checked all room rectangles including wall thickness against 202,868 model boundary segments and 49,456 pairs of rooms within buildings. No courtyard crossings, wall contacts or overlaps were found in that horizontal check. Floor height and room use remain interpretive. Repeated 544,572 motion probes and sampled the open areas of 41 distinct collision layouts. The 37 GLB studies pass schema, component, texture and camera checks. The master reopened with all four relative libraries, 319 exterior images and 74 packed room textures. The original outdoor geometry report remained unchanged.

**In progress** · Draw the new rooms in the browser, check desktop and touch navigation and compare the six new Blender renders with the same room cameras in the viewer.

**Next** · Time the final build, create the comparison gallery, regenerate the downloads and repeat the independent checkout verification.

### 23 · Furnished visits, comparisons and delivery

**Completed** · Added the one-room viewer, featured directory, original ambient characters and safe activities, touch controls, per-room lighting and full-footprint switch. Desktop and touch navigation and room suites passed. Checked all three interactive galleries at four viewport widths. Rendered six Cycles views, all 37 room studies, eight before and after comparisons and seven exterior views. Matched three downloadable cutaways to their generated bytes. Compared 200 measured frames across the two builds. See [performance, scope and QA](VALIDATION.md#13--realism-pass-2).

**In progress at commit** · Scan this checkpoint, publish main, regenerate the four archives and verify a fresh remote clone. The local delivery receipt in `packages/LOCAL_CHECKS.txt` records the resulting commit hash and post-commit checks.

**Next** · Use the [rebuild guide](docs/rebuild.md#realism-pass-2) to reproduce validation. Actual room surveys, precise ceiling heights and hardware GPU timings remain unresolved. The earlier city coverage limitations still apply.

### 24 · Water and collision baseline

**Completed** · Resumed on main at `37626b0` with a clean working tree. The [replay](sandbox/benchmark_water.py) measured ten synchronized turns per view after two warm-up frames in the existing offline build. The [baseline](reports/tide_before.json) matches the pass 2 HTML digest. The pooled median was 421.25 ms on SwiftShader for the Community Center pool, Lake Bentonville, the Jackson Lake area and Crystal Bridges. Recorded all four entry views. Added Rapier 0.21.0 to the sandbox lockfile.

**In progress** · Stream nearby Rapier geometry for city and interior sweeps, integrate a first-person swimmer, and add an aquatic layer to the master, real-time models and viewer. Preserve the original rendering and geometry checks.

**Next** · Verify closed creek geometry, pool movement and collision behavior, then repeat the benchmark, rebuild packages and verify a clean remote clone.

### 25 · Collision and aquatic geometry

**Completed** · Verified 177 basin volumes and 91 new creek volumes. Opened the five-library master in Blender, reimported the aquatic GLBs and checked geometry and animation. Added the Rapier runtime with 32 m collision tiles, traffic and ground checks, a swept car chassis and collision response. The [browser impact tests](docs/impacts.md) passed seven city and ten fixture approaches, 105 swept paths, 21 additional controls and 100 simulated seconds on I-49. The collision test loaded all 115,000 tree proxies and 7,990 rock shapes in the city with creeks.

**In progress** · Integrate water controls, moving animals, pool and land transitions with the camera, finish the gallery and check the portable build.

**Next** · Compare the new timing run with the recorded pass 2 HTML. Verify the final captures and archives, push main and open an independent GitHub checkout.

### 26 · Swimming, clear water and delivery

**Completed** · Added the [combined GLB](realtime/BentonvilleWater.glb), playable aquatic environments, streamed contact checks, first-person strokes, underwater scenes and [15 gallery views](gallery/tide.html). The final served and portable builds passed browser navigation, room visits, pool and lake tests. A creek climb and walk back into water also passed. Verified the four galleries, image hashes, credits and offline HTML. [Performance results](VALIDATION.md#14--realism-pass-3) show a slower median and a lower 90th percentile on software WebGL.

**In progress at this checkpoint** · Scan the commit and publish to main, regenerate all four download archives, verify a fresh GitHub checkout with LFS in Blender and compare the rebuilt sandbox to the running preview. The local delivery receipt goes in packages/LOCAL_CHECKS.txt after the checks.

**Next** · Measure on a hardware GPU and physical touch device when available. Depth and wildlife remain illustrative. The [scope of testing](BLOCKERS.md#realism-pass-3) leaves other possible routes and edge contacts unverified.

### 27 · Memorial Park entry and repeat performance tests

**Completed** · Phase 26 reached GitHub at `57892e2`. The new six-link preview check exposed a collision with a Memorial Park lane separator. Moved the start into a clear lane and oriented it along the pool. The [Rapier tests](sandbox/check_aquatic.mjs) passed all five outdoor entries and round-trip depth checks plus a 40 m lane traverse. The [six browser routes](sandbox/check_water_links.py) passed, including a forward swim, dive and return to the surface at [Memorial Park](docs/memorial-lane.jpg). The nested clone opened and rendered in Blender. Shortened the Chromium socket path after the impact test hit a Linux path limit there. The city and fixture impact results were identical after the harness change.

**In progress at this checkpoint** · Retain measurements for both benchmark pairs, verify the corrected delivery and all prior checks, scan and push the follow-up commit. Check the archives, compare main against the new remote clone, render the fresh checkout and compare every rebuilt public asset against the running server. The local verification receipt records the commit and package hashes after those steps.

**Next** · The [validation record](VALIDATION.md#14--realism-pass-3) distinguishes simulated depth and movement from the mapped geometry. Contact along other paths and hardware performance remain open for further sampling.

### 28 · Landmark registration and procedural materials

**Completed** · Resumed at `3b18726` and checked the GitHub main branch. Preserved the previous offline HTML, then matched seven view directions to the projected city, LiDAR shells and aerial photography. The first browser survey identified trees blocking the Community Center pond angle. Adjusted that camera and the West High lens framing. The shared model toolkit produced a closed museum study with 77,424 triangles in its first full export. The material generator uses original patterns. The seven photographs remain outside the project.

**In progress** · Tune four registered architectural layers, prepare 8 m and 32 m terrain variants, integrate the site selector and lighting, and retest all seven camera positions.

**Next** · Review renders against the seven supplied views. Check entry, safety labels, culling, geometry, rendering, archives and the full rebuild from GitHub.

### 29 · Four registered campuses in Blender and glTF

**Completed** · Phase 28 reached GitHub at `72b3293`. All 14,414 new components passed the closed-solid test. Verified 267,768 triangles, 98 material batches, 46 embedded images, all 334 scene nodes and the five glTF buffers. The Blender master reopened with all six external libraries and the new seven-camera study. The [site records](reports/campuses.json) retain the existing IDs and the [architectural review](docs/campus_blender.md) documents the seven views.

**In progress** · Integrate daylight, dusk and night in the viewer. Compare the previous and new portable builds with no concurrent rendering. Complete the online and offline interaction tests, gallery and documentation.

**Next** · Retain both timing reports, verify the model and photo chooser, publish the complete viewer and compare with a clean GitHub checkout.

### 30 · Interactive landmarks and comparison gallery

**Completed** · GitHub received the four-campus master at `1c634ed`. Checked each of the seven direct links, per-site downloads, previous and current camera headings, entry and exit at all four sites, safe-zone labels, the 21 rendered views and the local photo chooser. Verified the standalone GLB, 267,768 contact faces and 512 sweeps. The portable and hosted builds matched their source data. The [timing table](VALIDATION.md#15--realism-pass-4) retains the slower software result and the intermediate run.

**In progress at this checkpoint** · Replay desktop and touch tours, recheck water launches and bank exits, scan and push main. Verify the expanded downloads, open the remote checkout with Blender and rebuild the web files from that exact commit. The delivery process records these post-commit results in `packages/LOCAL_CHECKS.txt` alongside the downloadable archives.

**Next** · Hardware GPU measurements, calibrated photography and an independent site survey would resolve the [remaining limitations](BLOCKERS.md#realism-pass-4). The seven private references remain outside the repository.

### 31 · Citywide material and terrain inputs

**Completed** · Verified main at `d9133b5` locally and remotely and preserved the exact portable page for a six-camera baseline. Recovered 3 GB from temporary verification products. Measured 60 software-rendered frames, recorded the six prior views and checked twelve original PBR maps. The USGS 3DEP horizon contains 40,401 samples. It recesses 1,593 locations where it would interfere with the surveyed city relief.

**In progress** · Integrate the street and traffic data, instanced trees, graphics profiles and chase view into the project. Build the new 8 m and 32 m presentations from matching sources.

**Next** · Verify controls, benchmark the release, compare the same camera starts, render, scan, publish and rebuild the GitHub checkout.

### 32 · Shared streets, vegetation and exterior models

**Completed** · Verified the phase 31 push at `7dcb9eb`. Repeated the entire baseline after moving the East Central start 12 m west for a clear lane. Rebuilt both terrain variants of the street layer. The 32 m layer has 115,000 trees, 65,202 fitting and lamp instances and 182 parked-car inserts. Verified 511 nodes and 381 images in the linked city and the 150,039,988-byte single-file export. The new Blender master passed its full opening check, including linked studies and material bindings.

**In progress** · Test the browser integration. A detail swap revealed missing bounds during a graphics preset change. The corrected instance renderer passed the regression and the original frustum checks.

**Next** · Finish matched browser and Cycles shots, validate the four profiles, benchmark and check the historical tours. Rebuild downloads, publish the final viewer and validate from a fresh clone.

### 33 · Street explorer, comparisons and release

**Completed** · Verified the phase 32 push at `7707556`. Integrated the street layers, four graphics settings and automatic detection, summer foliage, terrain horizon, day and night grading, live road users and chase camera. Compared the three drives, the Square, Clarendon Heights and the Ozark foothills. The initial gallery review revealed that a moving car outpaced its cached shadow. The revised contact pass follows all 21 nearby actors in one draw and passed the moving-pose test. Verified the 96,297,557-byte offline ZIP and dedicated lake, diving, shadow-map and water launch checks.

**Validation** · Timed 180 synchronized frames. The six matched starts produced median times of 604.20 ms in the previous release, 949.00 ms on High and 163.15 ms on automatic Low. Verified graphics and drive controls, building entries, visitors, landmark lighting, swimming and gameplay in the desktop and touch tours. All seven landmark links and six water links passed. Checked the six browser pairs and four new Cycles renders, staging, archive hashes and linked model. See the [results](VALIDATION.md#16--realism-pass-5) for remaining limits.

**Release checks** · After committing and pushing, verify the GitHub revision in an independent checkout, open the linked master, render, rebuild the web viewer and validate the downloads. The post-commit receipt lives in `packages/LOCAL_CHECKS.txt` beside the local archives. Remaining work that requires better data and hardware is documented in [limitations](BLOCKERS.md#realism-pass-5).

### 33 · Visibility test follow-up

**Completed** · GitHub delivered revision `a99a73d`, the linked master opened in Blender and the downtown render passed. The separate visibility test omitted the graphics setting that the browser supplies. Added that setting to its test environment and checked the tree boundary on all four presets at three altitudes. The existing 99 poses passed with 17,997,123 triangle checks, 62 matched picks and 38 room picks. The browser bundle and models are unchanged. The initial clone reproduced 403 browser outputs.

**Next** · Repeat the clean checkout, complete test sequence and archive comparison with the updated test. See the local receipt for the result at the published commit.

## Pass 6 · Buildings and streaming

### 34 · Inventory and test baseline

**Completed** · Verified the local and remote release at `46009f8`. Six concurrent GPT-6.3 Astra Ultra workers share the implementation and independent pressure checks. A seventh slot is occupied by the coordinating session. The registry preserves the explorer's 17,412 volume IDs and appends the 1,955 survey IDs. The extra two records beyond the municipal total are the West High site in Centerton and the Crystal Bridges north addition. Measured the prior HTML on all six routes with 60 automatic Low intervals and 60 High intervals. This first repeat ran alongside ongoing work. Use the paired quiet runs for comparisons.

**In progress** · Refine estimated elevations and thresholds against the terrain and Rapier sweeps. Test the streamed interior templates, street approach and exit, collision layers and game package.

**Next** · Compare the finished portable viewer with the original release, verify Blender and tile loads, capture the door walks and publish the combined artifacts.

### 35 · Buildings, interior routes and game tiles

**Completed** · All 19,365 city footprints now have modeled volumes. The two supplemental sites bring the register to 19,367. The final static sweep passed 77,468 threshold tests, 244,348 room exits, 21,024 ascents and 21,024 descents. After repairing the Crystal Bridges roof seam, all 1,797,669 wall samples passed terrain checks. The full report keeps low thresholds, canopy overhangs and original overlapping plans visible. The Blender master passed a fresh open with its eighth library. The packed exterior passed binary readback. The 155-tile package passed all five loader tests and eight browser starts. BTA source remains unchanged.

**In progress** · Verify the final offline and split builds on touch and desktop. Collect the six gallery walks and compare frame times with the previous sandbox under the same conditions.

**Next** · Publish the measured release, clone it independently, render a verification frame and compare the rebuilt files with the served preview.

### 36 · Paired measurements, gallery and delivery

**Completed** · Six High desktop walks, six served Low desktop walks and six Low touch walks passed. All seven landmark links, six water links, both campus tours, swimming, shoreline return, driving, lighting, HDR water and visitor checks passed. The new gallery contains 19 captures from six formerly flat buildings. Both gallery copies passed at four widths. Each version of the sandbox was timed on its own with six synchronized views and two quality settings. Median frame times on SwiftShader moved from 153.15 to 149.00 ms on Low and from 1,014 to 1,006 ms on High. High P90 rose from 1,583 to 1,663.3 ms. The [results](VALIDATION.md) link to both sets of raw data.

**Release verification** · The signed-off runtime inputs are recorded by hash in the [exterior and room report](reports/pressure6.json), [viewer measurements](reports/entries_after.json), [gallery record](reports/entries_gallery.json) and [streaming manifest index](streaming/distribution/release.json). After publication, verify the remote checkout, open the linked Blender master, render a frame, reproduce the browser assets and create the release archives. The generated `packages/LOCAL_CHECKS.txt` records post-commit evidence, including the final Git revision. See [the delivery guide](docs/entries6.md).

**Next** · BTA integration belongs to a future change in its own repository. Retain the known geometry, height and performance limits in [BLOCKERS.md](BLOCKERS.md).
