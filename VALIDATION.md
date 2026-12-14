# Acceptance report · 13 December 2026 · Central time

**Overall result — partial reconstruction.** The terrain covers the municipal extent. The independent comparisons fall short of the requested position and height thresholds. Complete building volume, fully modeled streets and photographic fidelity remain unverified. Use this model for visual context and investigation.

## 1 · Coverage

| Check | Result | Evidence |
|---|---|---|
| Municipal area | 92,722,644.51 m², four polygon parts in EPSG 26915 | [Extent](reports/extent.json) |
| Master and coarse terrain | 0 m² missing in the extent. Both solids cover 110,628,864 m² including a boundary apron. | [8 m](reports/ground8.json) · [32 m](reports/ground32.json) |
| Imagery | 151 terrain tiles from 59 requests covering the terrain. Every JPEG and roughness image decoded. | [July 2025 sources](reports/imagery2025.json) · [Raster checks](docs/refreshed_imagery.md) |
| Street and path network | 12,076 visible-surface route lines as inspection guides. 7,122 street lines, 4,954 walking and cycling lines. The 230 exclusions include proposed works, construction, tunnels and indoor corridors. | [Routes](reports/routes.json) |
| Municipal street comparison | 129,174 length-weighted probes at intervals ≤ 5 m on 4,594 city records covering 633.98 km. 83.481% within 2 m and 94.534% within 5 m of a model street axis. Name and class were not required for this proximity test. | [Coverage](reports/coverage.json) |
| Building inventory | 19,365 consolidated footprints. 17,411 solids, 89.91% by count and 86.78% by summed plan area. 1,954 unresolved footprints plus the separate museum extension remain as inspection outlines. | [Current results](reports/coverage.json) · [Base](reports/structures.json) · [Supplement](reports/infill.json) · [New homes](reports/clarendon.json) |
| Canopy | 115,000 instances, including [32,881 additions](reports/plantings.json), plus 373 Community Center plantings. Of 5,141 municipal pins, 2,712 now lie within 5 m of a modeled stem. The inventory helped position them. This is a consistency check. | [Planting method](docs/plantings.md) |

The master uses an 8 m grid sampled from a 1 m DEM. The DEM was exported from the 0.5 m state source. Coverage refers to plan area, not native resolution everywhere. The baseline LiDAR surface returns cover 27,142,334 of 92,722,494 city cells at 1 m, including 4,971,548 from five recent tiles. The other observed cells use decimated 2015 data. The [additional survey pass](docs/infill.md) samples unresolved buildings separately.

| Reference | Eligible footprints | Overlap any merged footprint by ≥ 20% of smaller | Any positive overlap with solid | Solid intersection over union ≥ 50% |
|---|---:|---:|---:|---:|
| OSM | 17,053 | 17,053 | 15,678 | 15,663 |
| Microsoft | 17,751 | 17,751 | 16,831 | 16,499 |
| AGIO | 18,027 | 18,027 | 16,682 | 16,311 |

The three inventories share source features. A match may be many-to-one. These numbers do not establish that every physical building is present. The [solid comparison](reports/coverage.json) uses the footprint associated with each emitted solid. The current GLB omits unresolved guide outlines. Both models include [closed pavement sections](reports/paving.json), sidewalk edges and a [partial sample of raised road markings](reports/markings.json). Only 968 route widths come directly from source records. The remaining 11,108 use local median estimates. The master includes editable linework and roughness masks for 965 parsed width tags and 172 water areas.

## 2 · Position and height

The samples were selected geographically before testing residuals. [Methods and sources](docs/controls.md) explain the datum correction and matching rules. Distances below are absolute and use strict cutoffs. Independent surveyed roof heights were unavailable. The two height tests measure disagreement with other estimates or with a different acquisition.

| Control | N | Median | 95th percentile | Maximum | Under the requested limit |
|---|---:|---:|---:|---:|---:|
| [Named intersections vs city GIS](reports/street_controls.csv) | 64 | 1.35 m | 3.68 m | 8.53 m | 44 / 64 under 2 m |
| [Landmark corners vs Microsoft vertices](reports/landmark_controls.csv) | 28 | 2.34 m | 35.59 m | 53.44 m | 13 / 28 under 2 m |
| Same corners to nearest outline edge | 28 | 0.89 m | 35.59 m | 53.44 m | 18 / 28 under 2 m |
| [Recent roof heights vs 2015 LiDAR](reports/lidar_comparison.csv) | 64 | 7.49% | 53.17% | 142.23% | 36 / 64 under 10% |
| [LiDAR-derived roofs vs Microsoft estimates](reports/height_controls.csv) | 64 | 36.70% | 133.97% | 207.73% | 8 / 64 under 10% |
| [Terrain vs monument sheets](reports/terrain_controls.csv) | 15 | 0.239 m | 0.570 m | 0.808 m | Vertical terrain check only |

![Spatial distribution of control checks](reports/control_map.svg)

[All control statistics](reports/control_summary.csv) include outliers. A street name mismatch accounts for a 215 m discrepancy in the full set. Differences at the library and The Momentary reflect outline segmentation as well as possible location errors. A repeated survey can capture demolition, renovation or grading. The newer and older height samples share a ground model. Treat disagreements as unresolved until checked against current surveys.

[Supplemental check](reports/lidar_ground.json) sampled 7,921 class-2 ground returns. The master and real-time terrain had 95th-percentile vertical differences of 0.316 m and 1.208 m. Two and 164 points respectively exceeded 2 m. A common data lineage limits this to a simplification check.

## 3 · Visual review

[Open the comparison atlas](gallery/index.html) locally. It pairs 32 aerial and five eye-level renders with 30 USDA image windows from 2023 and two from July 2025. The newer ones share the flight used for terrain texturing. [Per-view notes, coordinates, source URLs and JPEG digests](reports/views.json) record the individual reviews. Map labels denote site context. The camera projects a different perspective. NAIP cannot verify the appearance of a vertical facade or a street-level sight line.

[Image registration](reports/registration.csv) matched the original 2023 state ground texture with 2023 NAIP. These residuals describe the earlier imagery only. Of 30 windows, 26 had sufficient spatial support. Median fitted center shift was 0.700 m and the largest was 1.853 m. Only 822 of 999 supported-window inlier correspondences were individually under 2 m. The dome, Walmart Home Office, Handcut Hollow and Slaughter Pen had insufficient support. [Candidate matches](reports/tie_points.csv) include rejected observations. The same NAIP windows helped reject vegetation in clearings.

Revisions included the surveyed plaza rim, fixed-height texture charts on the two front elevations, a less obstructed courthouse camera, removal of a tree spike at Compton Gardens, and exclusion of preconstruction campus heights. The seasonal profile on the square may be temporary. Landmark roofs are approximate, facades repeat, captured vehicles and shadows lie in the imagery, the dome has no shell, and the new Walmart campus remains incomplete. No claim of hyperrealism or complete architectural reconstruction is supported.

## 4 · Technical review

* [Blender file check](reports/master.json) opened the saved master with factory settings, loaded its five relative libraries, verified 74 packed room textures and decoded 319 distinct exterior image files and compared serialized vertices, triangles and face material indices with the build. All 37 cameras, five canopy prototypes and nine ground-cover prototypes were present. The gallery was rendered with Cycles on CPU.
* [Master terrain](reports/mesh_ground8.json), [buildings](reports/mesh_structures.json), [street assets](reports/mesh_furniture.json) and the five crown prototypes passed directed-edge pairing, repeated-pair, nonzero triangle area and signed volume tests. The optional GIS wire guides are intentionally open. They are excluded from rendering.
* [Wall probe results](reports/solid_controls.json) cover 796,157 locations. No tested wall base was above terrain. No wall top was buried at a tested point. The maximum deviation of the upper-quartile roof value from the stored design value was under 0.00004 m. This checks serialization only.
* [Cross-object overlap](reports/overlap.json) found 49 solid pairs with positive plan overlap above 0.001 m², totaling 703.41 m², and 107 pairs with shared boundary lines. None of the overlapping pairs had nominal roof levels within 1 cm. Shared walls and intersections can still create artifacts. Absence of z-fighting, hidden self-intersections, floating subcomponents and all normal errors has not been proven.
* [Optimized GLB](reports/realtime.json) passed schema, buffer, texture and instancing readback and a separate Trimesh import. All 320 embedded images decoded. Connected-solid checks include orientation. There are 4,511,140 stored triangles and 115,000 tree instances. The minimum tested base embedment was 0.349998 m. See the synchronized software rendering measurements below.

## 5 · Delivery

See [progress](PROGRESS.md) and [blockers](BLOCKERS.md) for Git and fresh-checkout results. Local verification is distinct from remote publication.

## 6 · Original phase 10 reproduction and opening

A separate working directory started with the processing scripts, dependency manifest, the DSM and EPT selections and a copy of the cached inputs. The offline build passed through the controls stage. The cross-object overlap test ran separately on this reconstruction. Results matched across the following checks.

| Compared products | Result |
|---|---|
| Binary glTF | Byte-for-byte match, SHA-256 `06b8b19ec2ce445bfd8a0a3e2def501b75e7396089eb028878ab200f69a01f29` |
| Master geometry | All eight mesh hashes in [master.json](reports/master.json) matched, covering vertices, triangle indices and material assignments |
| Textures | All 302 terrain images and 14 finish images were byte-identical. The EXR header changed. Blender measured a maximum absolute difference of 0.0 across all decoded sky channels. |
| Comparison outputs | The 30 annotated maps and 41 files in `reports/` matched byte for byte. The separate gallery step creates the other report, `views.json`. |
| Clean local Git clone | At the phase 9 checkpoint, a clone without local Git shortcuts passed Git and LFS integrity checks, GLB readback and a factory-settings Blender open. Cycles rendered a 544 × 340 downtown test frame. |

The offline run did not repeat the online DEM comparison or all 33 final renders. It does not establish continued upstream availability. [Delivery verification](scripts/verify_delivery.sh) repeats the clean clone, readback and test frame checks and verifies the remote commit when run in remote mode.

## 7 · Browser sandbox and GitHub clone

GitHub main matched the phase 10 commit `162945e` after the LFS transfer resumed. A separate GitHub clone passed Git and LFS checks, GLB validation, factory-startup Blender verification and a 544 × 340 downtown render.

The first [sandbox](sandbox/README.md) used the phase 10 GLB. SHA-256 checks matched both the eight served pieces and the embedded single-file build against the phase 10 report. Its walking surface matched all 213,408 upward terrain triangle centers and the building projection agreed with 136,014 samples at GLB coordinate precision. The tests cover point queries. Trees and small street features have no collision geometry.

Chromium loaded the 30-destination menu and supported movement, height changes, reset, switching modes and jumping to the Walmart Museum and Crystal Bridges. The portable build was exercised as a single served HTML file on a 390 × 810 touch viewport. This browser restricts direct file navigation, so the test used a loopback server serving only that file. Actual phone hardware and local file policies may differ.


## 8 · Historical results for phase 11

The [optimized readback](reports/realtime.json) counted 25,774 stored connected components. Every component had positive east, north and vertical span, positive signed volume, nonzero triangle area and exactly one oppositely oriented mate per edge. Expanding the trunk and crown components at the 82,200 tree positions produces [190,166 measured parts](reports/dimensions.csv). The [measurement notes](docs/volumes.md) explain the units and limits. The tests also sampled all 17,087 building bases. The minimum sampled embedment was 0.349998 m. The master and optimized [supplemental meshes](reports/depth.json) passed per-component extent, volume and edge checks.

* All 12,076 selected route midpoints reached a pavement mesh at both grid spacings. Of those, 10,849 had the same material classification. Grade separation is incomplete. The [paving test](docs/paving.md) found 1,044 potential route-to-building overlaps before dissolving the strips, including driveway approaches.
* The [water check](reports/water.json) found positive coverage of 172 mapped areas by 177 closed shells. The assumed 125 mm profile is a display surface. Lake depth is unknown.
* The [paint and vehicle check](reports/markings.json) covers 1,670 crossing bars, 10 paver sections, 94 yellow segments and 51 parked vehicles near the square. Their components have real thickness. Placement and size are approximate.
* A street-level review revealed a second inscription behind raised lettering. We corrected the below-grade texture coordinates and added four solid backing plates. The courthouse and Walmart Museum [detail audit](reports/facade_depth.json) now covers 583 parts. An updated browser check showed single inscriptions. The square walking camera was moved past the newly modeled parking row.
* Browser checks loaded the city at desktop width and the single-file build at 390 × 810 with touch emulation. The viewer can enter walking mode at 1.68 m, fly, reset and jump to the museum, courthouse and Crystal Bridges. Estimated material thicknesses and procedural details do not establish survey accuracy.

## 9 · Historical results for phase 12

[The inspector test](sandbox/check_inspect.mjs) sampled 1,262 triangle hits on 676 distinct parts across all 17 landmark solids and all feature families, including street furniture, vehicles and instanced trees. All centers agreed within 0.000051 m and all axis spans within 0.000001 m of the saved CSV. The table has 190,166 unique keys. Every row has three positive dimensions and a positive volume. These tolerances check internal agreement at the table's rounding precision. They do not establish the real-world accuracy of the shape.

In Chromium the [Walmart Museum selection](docs/sandbox.jpg) measured 25.90 × 28.86 × 15.81 m including the foundation. A street-level selection picked out the projecting canopy separately from the building and a parked vehicle. Touch emulation selected a close-up tree and dismissed the panel. The movement test waited for an updated height reading because software rendering can skip frames under load. Switching to Walk and Fly, dragging, keyboard movement and landmark jumps passed.

[The packaging check](scripts/package_sandbox.py) recovered the same 80,374,472 bytes from 13 compressed parts in both versions. The SHA-256 value was `384a894d6d76a706f1553029e41cd4cdf37a141b1f8d0a0d325cc8ac1d77aeb0`. The ZIP passed CRC and payload comparison. Both builds have 30 aerial destinations. A separate browser test loaded all 33 regenerated views and their reference maps, stepped through each and checked horizontal layout at 1,360, 768, 390 and 320 pixels. The [updated visual observations](docs/observations.json) record remaining mismatches, particularly seasonal canopy density, the new campus and the unmodeled dome.

## 10 · Earlier survey updates and building access

* [Clarendon Heights](docs/clarendon.md) has 74 platted lots and 72 confirmed residential sites. The extraction used 147,638 airborne returns for 71 roofs and the frame on lot 37. The July aerial shows a house there, but its final roof shape is unknown. Each home matched exactly one numbered residential lot. All 72 [driveway aprons](docs/clarendon_roads.md) have pavement and all municipal road axes inside the subdivision lie within street meshes at both resolutions. Distances from apron to associated roof projection average 0.640 m, with a maximum of 2.789 m. The [exterior trim audit](reports/clarendon_trim.json) verified 14,829 real-time and 30,411 master components intersect their designated walls. The trim is illustrative.
* [Bentonville Community Center](docs/bcc.md) replaces the earlier footprint extrusion. Four roof fits used 36,175 LiDAR observations. The enclosure covers 5,462.15 m² and has 485 separate architectural components. The [3,626 site components](docs/bcc_site.md) include eight netted courts, 88 vehicle proxies and 373 planting positions. Of these, 266 heights use nearby canopy estimates. The two terrain resolutions passed the site support checks.
* [GLB readback](reports/realtime.json) found 45,183 closed connected solids before instancing. The [dimension table](reports/dimensions.csv) has 209,413 parts including the expanded trunk and crown pairs. All have positive volume and three positive spans. All 17,411 sampled foundations reached the terrain. [Inspection checks](sandbox/check_inspect.mjs) covered 1,493 hits on 888 distinct parts with no mismatches. Maximum span discrepancy was below 0.000001 m. These are checks for agreement between files.
* [Indoor geometry checks](reports/rooms.json) passed for all 17,411 modeled buildings with 34,822 interior movement tests and two exterior rejection points per building. Low ceilings required a lower camera in 338 shells. The lowest eye height was 1.061 m. The community center uses 1.68 m. The [browser](docs/entry.md) provides one walkable floor per shell. No measured floor plans or private interiors were available.
* Desktop Chromium entered lots 37 and 72, the community center and the Walmart Museum. A 390 × 810 emulated touch viewport entered lot 1 and the center from a single local HTML response. Both checked Walk and Fly, exit, 2026 records and a 2027 estimate. The tests found 44 destinations and no page errors. The gallery test stepped through all 37 views and checked widths of 1,360, 768, 390 and 320 pixels. The [37 visual observations](docs/observations.json) record remaining differences. The terrain apron was extended to remove a gap at the subdivision.
* The portable sandbox and server copy each reconstructed 83,194,284 GLB bytes from 14 compressed pieces. SHA-256 was `decdedfe32996dc6e75bb873bb04b01370a90c179f9d2b2dbc8f5e9328c9817e`. The portable ZIP passed CRC and member comparisons. Desktop and touch results describe a software-rendered test environment.
* The [project register](docs/changes.md) reproduced 12 distinct in-city points from cached official records. The four entries dated 2027 are estimates. Aerial photographs date to July 2025. Neither permits nor project dates were used to invent completed geometry.

## 11 · Previous delivery with additional 2025 LiDAR and access to sites without heights

[Supplemental roof processing](docs/infill.md) now includes eight USGS AR Western B24 tiles, four shared with the detailed sites. The fifth newly incorporated tile, 15SUA860190, was assembled from verified byte ranges and yielded 14,190,514 records. Relative to commit `767afde`, 253 footprints gained supported solids, 16 previous solutions changed and one historical estimate (`AGIO1575875`) no longer met the screening rules. The [independent surface check](reports/infill_check.json) tested 28,753 vertical pairs at each mesh resolution. The other 616 historical solutions still carry 2015 evidence. Full-city LiDAR coverage remains incomplete.

Each of the 1,954 unresolved building footprints and the separate north addition at Crystal Bridges has a [ground visit](docs/ground_visits.md). The exporter checked that each start lies within its own polygon and outside every modeled building. Twenty-eight sites needed clipping against existing solids. All 1,955 starts passed against the exported collision mesh. The [movement check](reports/rooms.json) accepted all 7,820 test steps and rejected two outside points per site. The ground outline follows topography. These visits supply no evidence for an enclosed building or its height.

The 17,411 modeled entries and the 1,954 other sites account for all 19,365 consolidated inventory identifiers. The extra north addition belongs to the existing museum identifier. These figures concern access to the inventory. They do not establish a complete real-world building census.

The [browser test](sandbox/check_browser.py) passed on the served desktop build and on the portable HTML using touch emulation. Both entered ground site 18,114, went above it, reselected its 19.86 × 18.12 m outline with height displayed as unknown, visited the north wing by number and entered a nearby 3D building. The six camera views rechecked after the LiDAR update were the two community center views, the two Clarendon views, Citizens Park and the Walmart Museum street view. The gallery navigation check passed again at all four widths.

## 12 · Realism pass 1

### Geometry and coverage

In the master, the [tree pass](reports/plantings.json) adds 32,881 instances across 152 kilometre grid squares. The [understory](reports/understory.json) includes 56,467 grass patches, 21,500 shrubs and 2,033 possible rock deposits. The offline GLB has a [155-site subset](reports/grove.json) of this small vegetation and rock detail. In the sandbox a spatial index of 232,844 [candidate patches](docs/plantings.md) replaces that subset. The test visited 290 real sites and exercised a dense test fixture. The maximum of 59,958 submitted triangles stayed under the 60,000 cap.

The [dimension audit](reports/dimensions.csv) enumerates 312,435 closed parts after expanding 115,000 trunk and crown pairs and removing their prototypes from the count. [GLB readback](reports/realtime.json) checked 82,443 connected solids before instance expansion. The [cross-file audit](scripts/realism_check.py) verifies triangle counts, signed volumes, paired edges, minimum axis spans, textures, lamp centers, site counts and survey hashes for the new assets. It checks seven added layers against the two mesh resolutions used in the pipeline. A separate selection test found zero dimension mismatches on 1,519 distinct parts.

[The room test](reports/rooms.json) exercised 34,824 moves within 17,412 open building shells and 7,820 moves in 1,955 ground visits with zero failures. The West High School building in Centerton appears only in the separate site count. Its terrain does not connect to Bentonville. City building coverage and the independent accuracy results in sections 1 and 2 remain partial. Interior access simulates the space within the modeled walls. It does not recreate private rooms or verify real entrances.

### Interactive checks

* The [driving test](sandbox/check_driving.mjs) found supporting pavement at all 202,651 probes across 15,067 segments on the [585.04 km graph](docs/driving.md). Obstacles blocked 221 centerline samples. The simulated downtown and I-49 drives passed 3,450 frame checks. After correcting white vehicle collisions, all 546 probes on the 182 additional parked cars were blocked as intended.
* The [visibility audit](reports/visibility.json) covers 99 camera positions and 17,997,123 face comparisons. The partition preserved all 4,202,952 oriented triangles it received across 12,477 draw packets. Cell and distance filtering leave only a subset active. [The test](sandbox/check_visibility.mjs) compares picking to the source geometry. Draw limits can cause visible changes in vegetation, trim and distant buildings.
* [Chromium desktop and touch tests](sandbox/check_browser.py) exercise movement, entry, exit, the building finder, Clarendon homes, survey visits, West High, day and night and driving on I-49. A responsive [gallery check](scripts/check_gallery.py) covers 37 atlas views, 25 district pages, six split controls and four screen widths. The [68-image test](scripts/realism_check.py) decodes the 37 atlas renders, 16 tours, two Blender night renders, twelve comparison captures and the sandbox night view. It checks distinct hashes, resolution, image variation and unusually bright magenta pixels.

### Browser frame timing

[Baseline report](reports/benchmark_before.json) and [updated report](reports/benchmark_after.json) use the same machine, Chromium 156.0.8078.79 and SwiftShader CPU rendering at 960 × 600. The [benchmark](sandbox/benchmark.py) serves the self-contained HTML locally. The baseline uses the viewer from `f455de2`. The updated file has SHA-256 `ae8e51ad4d9ce040d1e7751636d083c50429b30984574a5debfe774d3e0a5bbc`. The run used two warm-up turns followed by ten measured camera turns per pose. Each frame waits on a one-pixel WebGL readback. The table reports median milliseconds per frame. The final row pools all samples.

| Fixed view | Before, ms | After, ms | Time saved | Captures |
|---|---:|---:|---:|---|
| Clarendon Heights | 787.10 | 301.70 | 61.7% | [Before](docs/realism/clarendon_before.jpg) · [After](docs/realism/clarendon_after.jpg) |
| Community Center | 1,617.80 | 585.60 | 63.8% | [Before](docs/realism/bcc_before.jpg) · [After](docs/realism/bcc_after.jpg) |
| Crystal Bridges | 1,071.40 | 749.25 | 30.1% | [Before](docs/realism/crystal_bridges_before.jpg) · [After](docs/realism/crystal_bridges_after.jpg) |
| Bentonville Square at eye level | 1,614.35 | 812.10 | 49.7% | [Before](docs/realism/square_walk_before.jpg) · [After](docs/realism/square_walk_after.jpg) |
| **All 40 frames** | **1,236.85** | **703.50** | **43.1%** | [Matched screenshots](docs/pass1-comparison.jpg) |

The pooled nearest-rank 90th percentile went from 1,733.4 to 840.3 ms. Median submitted triangles went from 2,536,264 to 557,282, while median draw calls rose from 296.5 to 400.5. Time from navigation through the first settled scene measured 12.37 s before and 10.44 s after. These are single runs. The reciprocal of the median changed from 0.81 to 1.42 frames per second. Software rendering is still slow. No hardware GPU frame rate or consistent mobile smoothness has been verified.

### Visual review

[The 40-frame review](docs/reference_review.md) compares the final renders with the [credited sources](CREDITS.md). Aerial windows supplement 13 licensed Commons photographs. The source audit checked all 13 photo records and eight July 2025 USDA windows, including 65 color observations. The downtown storefront now has the pale wall, raised red letters and striped awning seen in the October 2026 view. The revised Peel Mansion roof and Crystal Bridges gallery colors are visible in the overhead views. Explore the remaining two untimed comparisons at [Memorial Park](gallery/pass1.html#compare-memorial-park) and [the Greenway](gallery/pass1.html#compare-greenway).

The [remaining discrepancies](BLOCKERS.md) include false tree placements, a filled-in museum span, missing architectural recesses and uncertain grade separation. Eight mapped lamps and illustrative window emission support the night scenes. The city has uneven detail, and the available imagery cannot establish full photographic fidelity or verified 2027 conditions.

## 13 · Realism pass 2

### Room coverage and geometry

The exterior city hash and [open-shell entry checks](reports/rooms.json) remain unchanged. The [use register](docs/interior_uses.md) describes the evidence behind the assignments. Entry 17,412 is the separate West High site in Centerton. The 1,955 outline visits still lack modeled volumes. All assigned rooms are interpretations of a possible use. See [limitations](BLOCKERS.md#realism-pass-2).

| Test | Result |
|---|---|
| [Layout fitting](reports/interior_layouts.json) | 17,412 volumes with 45,381 rooms. 45,347 at design size, 34 scaled to 80–95% horizontally. |
| [Independent plan audit](scripts/verify_layouts.py) | 202,868 boundary segments including courtyards and 49,456 room pairs. Wall thickness included. Minimum outward clearance 0.014622 m, minimum separation 0.029978 m. No contact or overlap in plan. |
| [Movement and occupancy](reports/interior_walk.json) | 544,572 motion steps. All 458,693 sampled open grid points across 41 collision layouts were reachable from entry. 55,412 character placements, 66,878 signs and 107,021 lights summed across assignments. Only the current room is drawn. |
| [GLB geometry](reports/interior_audit.json) | 37 modular studies, 491 meshes, 23,315 solids, 1,127,148 triangles and 74 embedded textures. Verified oriented edge pairs, areas, signed volumes, cameras and asset hashes. |
| [Assembly](scripts/assemble_building.py) | All assignments and 37 hashes checked. Built 12 examples in memory. Compared the three school and community cutaway files byte-for-byte with new assemblies. |
| [Blender](scripts/open_check.py) | Master reopened with four relative libraries. 37 linked room scenes with 74 packed textures. Rendered six room cameras in Cycles at 960 × 600. |
| [Browser controls](sandbox/check_browser.py) and [visits](sandbox/check_visitors.py) | Desktop and touch suites passed. Walk, fly, drive, entry, room switching, shell, night, exit and ground visits covered. The new tours visited 22 rooms across both schools, the center and the public library with 81 occupants on each platform. |
| [Galleries](scripts/check_gallery.py) | 113 pages across three galleries at widths of 320, 390, 768 and 1,360 pixels, including 14 comparison sliders. [Image audit](scripts/indoor_check.py) checked 66 unique captures, renders and repeat exterior views. |

### Default entry performance

Chromium 156.0.8078.79 used SwiftShader CPU WebGL at 960 × 600. The [indoor replay](sandbox/benchmark_inside.py) opens the same six building numbers in each version, warms up with two turns and measures ten keyboard turns per location with a one-pixel synchronized readback. The original X-ray camera drew the city through translucent walls. The new camera starts inside a furnished scene, with the city retained in memory and excluded from the draw. These are default entry comparisons. Camera positions and visible content differ. The exterior run uses four matched poses.

| Median frame time in ms | [Before](reports/indoor_before.json) | [After](reports/indoor_after.json) |
|---|---:|---:|
| Bentonville High School | 2,336.15 | 60.15 |
| West High School | 1,155.35 | 64.80 |
| Community Center | 317.90 | 63.90 |
| Clarendon Heights home | 381.90 | 64.20 |
| Public library | 1,601.90 | 59.55 |
| Crystal Bridges | 2,275.90 | 61.90 |
| **All 60 indoor frames per run** | **1,343.50** | **61.70** |
| [Outdoor baseline](reports/benchmark_after.json) and [repeat](reports/exterior_after.json), 40 frames per run | 703.50 | 691.15 |

Indoor median time fell 95.4%. The nearest-rank 90th percentile went from 2,365.0 to 74.3 ms. Median submitted triangles fell from 388,120 to 24,540 and calls from 312 to 13.5. Outdoor p90 went from 840.3 to 821.4 ms. Outdoor work remained at 557,282 triangles and 400.5 calls at the median. The 1.8% outdoor change is small enough to be run-to-run variation. Time to the first settled scene was 12.74 and 16.75 s for the indoor tests and 10.44 and 11.26 s for the outdoor tests. Load times are single observations. The before HTML hash matches the prior outdoor run. Both after reports identify the exact HTML in the current portable ZIP. A hardware GPU and physical mobile device remain untested.

### Visual comparisons

The [eight comparisons](gallery/interiors.html#compare-bhs) show each default view before and after. [Furnished scenes](gallery/interiors.html#tour-classroom) use the geometry exported to GLB. [Cycles renders](gallery/interiors.html#cycles-pool) show the classroom, West gym, pool, living room, gallery and cafe with softer bounce light and a different exposure. The furniture arrangements and sign content carry through to Blender. The simplified characters, repeated room designs and simulated lighting remain apparent. These comparisons test consistency and detail. No interior survey photographs are claimed.

## 14 · Realism pass 3

### Collision and driving

[Rapier 0.21.0](docs/physics.md) sweeps the oriented chassis, walking capsule, flight camera and outdoor swimmer against nearby geometry. The [collision tests](sandbox/check_physics.mjs) indexed 4,403,300 faces in 111,361 populated tiles, including 217,872 terrain faces and 9,768 boundary triangles. At most 16 collision tiles stayed resident. The test found 115,000 tree envelopes and 7,990 stone shapes with the creek mask. The city run covered 15,171 continuous casts, 2,755 obstacle probes and 3,450 clear travel frames. The [room tests](sandbox/studio/check_solids.mjs) checked 24,361 colliders across 41 layouts and 301 entrance sweeps.

The [Chromium impact report](reports/impacts.json) passed all seven approaches to city geometry at 30 m/s and ten isolated obstacles at 55 m/s. A building, tree, lamp, two cars and two terrain slopes of 56.4% and 62.1% grade were tested on temporary lanes over the city. The 10 mm wall and 135 m mountain profile belong to the isolated tests. The [course](docs/impacts.md) also passed 105 independent sweeps and 21 controls. The assisted driver advanced 2,365.08 m in 100 simulated seconds on the real I-49 route with no impacts.

No tested high-speed approach passed through its target. This evidence applies to those paths. Continuous casts, braking and recoil use a controlled vehicle on the road graph. Foliage envelopes, step height, room props and movement between selected destinations have the [limits described here](BLOCKERS.md#realism-pass-3). Neither arbitrary contact sequences nor pixel-perfect camera clearance everywhere can be guaranteed.

### Water and movement

* The [creek supplement](reports/creeks.json) turns 81 mapped ways into 91 closed volumes alongside 177 existing basin solids. Seven ways have usable widths. The rest use display widths. The [combined real-time city](realtime/BentonvilleWater.glb) retains the existing city mesh. The [Blender water library and three aquatic exports](docs/aquatic.md) add 4,853 closed components across 476,480 triangles in the basin, lake and pool models. The lake animation includes 22 fish and two pond sliders. The pool has two ladders.
* The [water tests](sandbox/check_aquatic.mjs) covered 18,400 surface triangles, 55,200 depth and surface samples, 525 deck overrides, five outdoor destinations, wildlife and culling. Room entry provides the indoor pool. [Swim logic](sandbox/check_swim.mjs) passed 7,760 steps, two automatic ascents, blocked ascent recovery, blocked and clear banks, both ladders and both ends of all eight indoor lanes. The [shoreline replay](sandbox/capture_water.py) climbed out, checked wet clothing and eye height, turned back and walked into the creek.
* The [gallery](gallery/tide.html) has 15 views including three Cycles renders and four comparisons. The browser checked all 19 distinct water images, navigation, the comparison controls and the three earlier galleries at four widths. The pool gained visible lane targets, ladder geometry and surface lighting. The lake gained a visible bed and light patterns. The comparison uses the original viewpoints. The animation and lighting are visual interpretations. There are no surveyed depths, currents or clarity data. Interactive collision and swimming run in the web and portable sandbox.

### Synchronized browser performance

The [replay](sandbox/benchmark_water.py) ran on Chromium 156.0.8078.79 with SwiftShader software WebGL at 960 × 600. Each version performed two warm-up turns and ten measured turns at each of the four starting views. A one-pixel readback synchronized each frame. The lake tests reuse the Osage Park menu slot to set the same positions on both builds, so its name appears in the screenshots. Heading during a turn can vary with elapsed time. The before HTML matches the pass 2 build. The after HTML digest matches the new offline archive.

| Frame time in ms | [Before](reports/tide_before.json) | [After](reports/tide_after.json) | [Repeat before](reports/tide_before_repeat.json) | [Repeat after](reports/tide_after_repeat.json) |
|---|---:|---:|---:|---:|
| Community Center pool median | 98.50 | 88.95 | 62.85 | 97.85 |
| Lake Bentonville median | 403.05 | 437.85 | 396.05 | 419.55 |
| Jackson Lake area median | 430.10 | 714.10 | 426.60 | 430.05 |
| Crystal Bridges median | 744.50 | 667.15 | 753.70 | 657.85 |
| **Median across 40 frames** | 421.25 | 470.80 | 412.75 | 427.05 |
| **90th percentile** | 746.50 | 730.30 | 757.40 | 659.00 |
| Time to first settled scene in seconds | 10.97 | 11.79 | 10.09 | 12.15 |

Across both runs combined, the 80 frames per build had a median of 418.25 ms before and 433.65 ms after (+3.7%). The nearest-rank 90th percentile went from 757.40 to 714.40 ms (-5.7%). Median submitted triangles changed from 347,369.5 to 243,676.0 and draw calls from 309.0 to 284.0.

Jackson Lake had a slow stretch in the first after run during a local repository check. I repeated both builds sequentially with other project tests idle and kept both sets of readings. The captured screenshots accompany the first runs. The [visibility check](sandbox/check_frustum.mjs) examined 329,064 vertices of 13,711 skipped instances across 40 camera poses. These are slow software-renderer frame times. The tests do not establish smooth performance on a physical phone or hardware GPU.

### End-to-end checks

[City navigation](sandbox/check_browser.py), [furnished visits](sandbox/check_visitors.py) and [swimming](sandbox/check_swimming.py) passed in desktop and emulated touch Chromium sessions on the final build. Both schools, the Community Center and library remained accessible. The swimmer changed strokes, moved forward, dived, consumed and recovered air, climbed out with wet sleeves, reentered the pool, returned to land and visited the lake. The desktop swimming run used the served model. The 390 × 810 touch run loaded the single-file HTML by itself over loopback. These checks do not exercise direct file URLs or real touch hardware. [Rebuild steps](docs/rebuild.md) include delivery, gallery, geometry and interaction checks.

### Memorial Park entry regression

The initial outdoor launch point, a triangle centroid, touched a lane separator and Rapier refused entry. The corrected start sits between separators four and five and faces along their measured axis in the mesh. [The outdoor tests](sandbox/check_aquatic.mjs) require a clear entry, dive and return for all five outdoor sites plus 40 m of clear forward sweeps at Memorial Park. [Browser checks](sandbox/check_water_links.py) opened all six links on the running preview and swam forward, dived and resurfaced in the outdoor pool. [See both Memorial Park views](docs/memorial-lane.jpg).

The nested Git checkout exceeded the Linux path limit for Chromium's local socket on the first impact-test replay. Moving the socket higher in the project's temporary directory kept every case and measurement identical. Only the test script digest changed in the impact report.

## 15 · Realism pass 4

### Landmark review

The [seven camera records](reports/campuses.json) use the project's local metre frame. [View the web comparisons](docs/campus-comparison.jpg) or the [Cycles series](docs/campus-plates.jpg). Photo numbers correspond to the order in the request. The supplied images were viewed privately for layout and appearance. The [local comparison page](gallery/campuses.html) places a selected photo beside a rendered image without transferring the file. The two museum photographs show different construction stages. The current expansion appears in both model views.

| Photo | Review against the supplied view | Source check |
|---|---|---|
| [1](docs/campuses/cycles/crystal_dusk.jpg) | The near glazed span, clerestory roof to the left, ribs and warm bridge lighting follow the dusk aerial. The ravine edge, tree density and foreground creek remain approximate. | [Museum](docs/crystal4.md) roof projection covers 98.16% of the mapped north addition with 92.99% intersection over union. |
| [2](docs/campuses/cycles/crystal_day.jpg) | The copper arcs, courtyard and court approach retain the permanent campus layout. The older spans retain solid foundations. | The same site controls apply in daylight. |
| [3](docs/campuses/cycles/bcc_entry.jpg) | Red curb, lamps, benches, planting, brick piers and roof edge follow the arrival view. The glass enclosure projects farther under the canopy. | [Center](docs/bcc4.md) canopy retains the measured slope. |
| [4](docs/campuses/cycles/bcc_pool.jpg) | Kept the rear windows and red slide legible between trees by shifting the camera. Spray is static and the planting differs. | The modeled 30.99 m flume has a 0.101 m median shell residual across 221 selected LiDAR returns. |
| [5](docs/campuses/cycles/bhs_aerial.jpg) | The two school blocks, lot distribution and stadium align with the near-vertical photograph. Parked cars are sparser. | [BHS](docs/bhs4.md) checks 74 control endpoints against the existing exterior rings. |
| [6](docs/campuses/cycles/bhs_entry.jpg) | Lettering, masonry courses, framed green glazing, gate and curb match the character of the street view. The façade and camera location are inferred. | The exterior detail uses the existing footprint and elevation estimates. |
| [7](docs/campuses/cycles/west_court.jpg) | Main entrance, two rows of windows, white band, roof units and diagonal bus markings are in place. Distant terrain ends at the Centerton patch. | [West](docs/west4.md) derives 58 straight runs from the existing wall triangles. |

These checks measure agreement with the modeling inputs. They do not add independent accuracy samples to the earlier city tests.

### Geometry and contact checks

* [Independent GLB readback](scripts/check_campus_models.py) finds 14,414 closed, positively oriented components and 267,768 triangles across 98 material batches with 46 embedded images. Four architectural layers reference existing building IDs 16, 17339, 10 and 17412. Animated controls, detailed interiors and lighting changes remain viewer features.
* [Assembly readback](sandbox/check_assembly.mjs) loads the five relative GLB buffers and the optional [packed export](scripts/campus_glb.py). Both expose 334 nodes and 115,000 locations with aligned crown and trunk transforms. The single-file exterior is 114,959,332 bytes and includes 366 images. Its SHA-256 is `3da8fc3722a1cddd7ab74a1da0ec26138ef38a43c9096dacaa30c6497fcb5fe9`.
* [Contact checks](sandbox/check_campus_contacts.mjs) compare 803,304 ordered corners, read back Rapier vertex and index arrays, and cast one short ray toward each triangle. A nearer surface can intercept a ray. The 512 additional sweeps exercise walking, flight, driving and swimming, including clear and overlapping starts. The tiled index visited 123 tiles with 16 resident. This is a sampled movement check.
* [Blender checks](scripts/open_check.py) loaded the six relative libraries and verified 319 external images and all 37 original exterior cameras. The [campus library](docs/campus_blender.md) has seven additional cameras, 14 unique packed procedural maps and 18 light-responsive materials. The seven Cycles frames use 16 samples at 1,200 px width.

### Performance and navigation

The [baseline](reports/campus_before.json) came from the exact HTML in `3b18726`. The [revision](reports/campus_after.json) uses the shipped standalone HTML. Each run used Chromium and SwiftShader at 960 × 600, a 58° vertical lens and daylight on both builds. [The browser test](sandbox/check_campuses.py) replayed matching headings at seven poses, with two warm-up frames and ten timed turns each. Times include a synchronous pixel read and browser scheduling. These timings represent software rendering on this machine. The separate 1,280 px captures used the fitted reference lenses, with dusk for the first revised image.

| Camera | Before median ms | After median ms | Before p90 ms | After p90 ms | Peak calls before / after | Peak triangles before / after |
|---|---:|---:|---:|---:|---:|---:|
| Museum north | 834.70 | 1125.35 | 903.4 | 1208.3 | 396 / 421 | 657,168 / 735,112 |
| Museum pond | 823.45 | 1053.85 | 854.4 | 1096.3 | 442 / 467 | 724,607 / 802,551 |
| BCC entry | 452.70 | 607.05 | 512.6 | 674.5 | 353 / 378 | 378,715 / 442,351 |
| BCC pond | 327.10 | 421.95 | 339.6 | 461.9 | 316 / 341 | 316,424 / 380,060 |
| BHS aerial | 472.90 | 532.45 | 521.9 | 599.3 | 706 / 731 | 430,963 / 498,567 |
| BHS entrance | 338.85 | 531.45 | 392.5 | 611.8 | 318 / 343 | 238,236 / 305,840 |
| West High | 208.55 | 349.80 | 229.5 | 417.1 | 67 / 90 | 152,804 / 211,388 |
| **All 70 frames per build** | **452.70** | **575.75** | **835.3** | **1110.3** | 706 / 731 | 724,607 / 802,551 |

The [first revision](reports/campus_initial.json) measured 566.10 ms median and 1151.2 ms p90. I moved opaque campus details ahead of underlying surfaces, rendered the sky last among opaque elements and reduced redundant anisotropic filtering. Mean frame time moved from 694.12 ms in this intermediate build to 675.13 ms in the final run. The baseline mean was 504.53 ms. The final median changed by +27.2% from the previous release. First ready time in these runs was 14.02 s before and 14.04 s after. The software renderer did not reach interactive frame rates. Results vary under load and cannot predict performance on a hardware GPU.

All seven poses fit the 1,550-call and 1,350,000-triangle ceilings. At each matched pose the limits also cap increases at 128 calls and 130,000 triangles over that pose's prior peaks. [The delivery check](scripts/campus_delivery.py) verifies the histories, the extra draw probes at the photographed lenses, all 21 images, the package and its embedded layers. The runtime streams one nearest campus within 1,200 m, retaining two in cache. The original distant shells, instanced tree culling, shared textures and room atlases remain active. Collision geometry is available before detailed images stream in.

The [interior checks](reports/campus_after.json) entered the museum, center and both schools and returned to the camera. The rooms and visitors loaded and the three safe-zone labels matched. The [limitations](BLOCKERS.md#realism-pass-4) describe the absence of a separate mission or save system in the source checkout.

All seven [direct links](sandbox/check_landmark_links.py) launched the matching detailed model as the sole requested campus bundle. At each stop a pointer drag changed the heading, R restored it and L opened the selector. The [offline gallery check](scripts/check_campus_gallery.py) passed at 1,440, 768, 390 and 320 px. It exercised all 21 images, keyboard and history navigation, a local file chosen from the rendered fixtures, replacement, rejection of unsupported media and object-URL cleanup with networking disabled. The preview staging check verified 214 gallery files.

## 16 · Realism pass 5

### What was compared

Both portable pages used the same six destination inputs and daytime lighting mode. The recorded starting compass bearings agree. They include three drives, two pedestrian views and one hill panorama. The new driving views follow the travel lane and trail the car. The lens and camera position differ from the original driver’s seat. East Central was moved approximately 12 m west in **both** runs to avoid a tree at the new lane start. The earlier trial is retained in the phase 31 history. The screenshots are project output. No part of the supplied visual reference is included.

[Interactive comparisons](gallery/world.html) · [Contact sheet](docs/world-comparison.jpg) · [Baseline data](reports/world_before.json) · [Updated data](reports/world_after.json) · [Checks](scripts/world_delivery.py)

### Synchronized browser performance

The [browser test](sandbox/check_world.py) uses the same headless Chromium and SwiftShader renderer for all three runs. At each stop it warms up the view with two turns, then records ten pointer turns with a one-pixel WebGL readback and a count of submitted calls and triangles. Every figure is a wall-clock frame time, including scheduling and GPU synchronization. These are short samples on shared hardware. Frame times for an extended cross-city drive, high speed streaming and physical GPUs remain unverified.

| View | Bearing | Before at 960 × 600 | High at 960 × 600 | Auto Low at 576 × 360 |
|---|---:|---:|---:|---:|
| Southwest Twining | 002° | 520.85 ms | 1021.65 ms | 183.95 ms |
| East Central | 272° | 888.65 ms | 1608.65 ms | 215.75 ms |
| Interstate 49 | 133° | 247.55 ms | 702.70 ms | 102.15 ms |
| Square | 256° | 818.90 ms | 870.85 ms | 169.30 ms |
| Clarendon Heights | 036° | 590.80 ms | 1095.00 ms | 164.85 ms |
| Ozark foothills | 355° | 641.60 ms | 746.10 ms | 78.55 ms |
| **Median** | | 604.20 ms | 949.00 ms | 163.15 ms |
| **90th percentile** | | 937.00 ms | 1590.70 ms | 225.40 ms |
| Peak draws | | 444 | 453 | 255 |
| Peak triangles | | 575,517 | 595,284 | 458,224 |

High increased median frame time by 57.1% at the same output size. Automatic selected Low on this machine. Low reduced median frame time by 73.0% while rendering 36% as many pixels. It also lowers the scene radius and skips dynamic sun shadows and full-screen lens effects. The updated page loaded in 14.10 s compared with 13.95 s previously. Software rendering still falls short of smooth play. Each timed view stayed within the 1,550-draw and 1,350,000-triangle limits. Map refreshes and other poses may exceed those sampled maxima.

### Geometry, appearance and interactions

* [Blender](docs/world_blender.md) retains the original cameras and checks. A factory open verified the master and linked assets including the street study, 335 surface bindings, 12 packed finish maps and six new cameras. The 8 m detail layer contains 181 batches and 178,654 instance transforms. A reference run compared these to the input GLB. Near and far tree selection summed to 115,000 at both Twining and the hill camera. Four 1200 × 675 Cycles renders use 16 samples each.
* The [world export](scripts/world_glb.py) contains 511 nodes and 381 images. The [reader test](sandbox/check_ozarks.mjs) verified the new layer, linked glTF and single-file 150,039,988-byte GLB. The web terrain layer contains 180,516 instances, including 115,000 tree locations, 65,202 street fittings and lamp lenses and 182 parked details. The road and terrain sampling differ between Blender and the web. The test checks the two variants separately.
* The [street-edge test](sandbox/check_verges.mjs) sampled 76 views and verified wire endpoints within 5 cm in plan of their modeled supports. The [forest test](sandbox/check_woodland.mjs) checked 12 detail variants. The [traffic test](sandbox/check_traffic.mjs) exercised 27,443 directed travel segments, 12,371 footway segments and 104 signal approaches. The [occlusion test](sandbox/check_occlusion.mjs) independently ray-tested 5,040 hidden vertices and switched geometry in a live batch.
* The [drive tests](sandbox/check_motoring.mjs) cover the orbit arm, wheel motion, lane alignment, impacts and camera lag. Additional browser checks exercise preset switching, day-to-night contrast, a stop after accelerating, the C key and camera control, and the portrait lens. The [road launch test](sandbox/check_scenic.py) observes the sizes of the two real High shadow passes and exercises lake refraction while diving.
* Initial review identified a missing bounding box after a level-of-detail swap, aliased rear-glass lines, an obscured vehicle on touch displays and missing road shadows. The corrected batcher initializes new bounds when needed. The glass now uses filtered shader detail, the portrait camera has a longer arm, and the shadow calculation handles flat-shaded surfaces without vertex normals. Surface and underwater shaders account for linear color during post-processing.

In the first full pass, the I-49 image showed a moving car separated from a cached shadow. The final [contact pass](sandbox/contacts.js) follows live traffic and walking poses in one instanced draw. The player uses a separate chassis contact. The benchmark and screenshots above use this revision. [Performance notes](docs/perf5.md) include the per-view figures and the exact test protocol.

See [open limitations](BLOCKERS.md#realism-pass-5) and [data credits](CREDITS.md#world-rendering). The earlier GIS error measurements, incomplete footprint coverage and documented licensing qualifications still apply. No new ground survey was performed.

### Review of the six browser pairs

| View | Visible change in the High capture | Remaining limitation |
|---|---|---|
| East Central | The car sits in the right lane. Tree shade crosses the pavement and pedestrians are visible by the sidewalk. | Lane and pedestrian activity use simulated timing. |
| Southwest Twining | The dark pavement, segmented drives, shrubs and mailboxes read separately from the lawns. | Planting is sparse and the same finishes repeat between houses. |
| I-49 | Reflected sunlight catches the rear glass. The two cars ahead have contact shadows directly beneath them. | The median and verge still look soft at this distance. |
| Square | A lamp, street activity and surface variation frame the existing storefronts. | The simpler parked vehicles have angular silhouettes. |
| Clarendon Heights | Branches and finer leaves have replaced the coarse tree crown. The sidewalk is divided into slabs. | Several roof ridges show the triangular source mesh. |
| Ozark foothills | Fine canopy detail and atmospheric haze separate the foreground trees from the distant ridge. | From this altitude the tree spacing and the gaps between crowns remain visible. |

These comparisons use the previous and current renders. No camera calibration or photographic accuracy score was derived from the supplied example.

The [visibility test](sandbox/check_visibility.mjs) executes the viewer's tree code in a separate JavaScript environment. The clean rebuild exposed a missing graphics setting in that test environment. The original 640 m High setting now drives all 99 camera poses. The test additionally probes just inside, on and outside the reach of each preset at ground level, 30 m and 4,000 m, including the 4,850 m cap. All 36 boundary samples and the original 17,997,123 face checks passed.

## 17 · Buildings and streaming

### Coverage

The [register](reports/volume6.json) assigns a source key, exterior, height and working entry to every consolidated building in the city inventory. City totals exclude the West High campus in Centerton and the north addition at Crystal Bridges. The previous 17,411 city shells plus 1,954 newly modeled city footprints account for **19,365 of 19,365**. Adding the two supplemental records yields 19,367 sites for testing.

The 1,955 new estimates include 876 gables, 669 hips, 230 flat roofs and 180 shed roofs. A flat roof has a full volume underneath. Holding out 1,147 eligible existing buildings gave a median absolute height error of 0.612 m and a 90th percentile error of 2.352 m against modeled peaks. The [method](docs/volume6.md) does not establish current survey accuracy for the additions. The historical evidence and original height gaps remain in earlier sections.

### Pressure and clearance

Six concurrent subagents used the six available worker slots. They split registry and plan validation, facade geometry, interiors, movement and placement, tile geometry and game compatibility. Repeated runs covered affected systems as defects were repaired. The exhaustive coverage comes from code executing the production movement and geometry functions. It does not represent six independent browser visits to each building after every edit.

| Check | Result | Scope |
|---|---:|---|
| [Movement and placement by use](docs/pressure6.md) | 19,367 / 19,367 | 20 assigned uses and 37 source tags, including unclassified buildings |
| Entrance approaches | 77,468 / 77,468 | 3.4, 9.01, 30 and 90 m/s with a 50 ms timestep |
| Outdoor wall, roof and door probes | 77,468 per category | Rapier contacts and vehicle sweeps. Only a walking player triggers an entrance. |
| Room exits | 244,348 / 244,348 | 61,087 fitted rooms, four speeds |
| Room and stair connections | 56,564 | 51,308 other links and 5,256 stair flights |
| Stair climbs and descents | 21,024 each way | Both landings and all 18 treads per flight |
| Terrain support | 1,797,669 / 1,797,669 | Boundary samples no more than 1 m apart |
| Exposed streets and paths | 0 positive-area contacts | 224,493 street triangles and 164,257 path triangles checked before clipping |
| Tree trunks | 0 remaining intersections | 115,000 woodland trees and 8,880 retained municipal bark triangles |
| [Graphics and collision alignment](docs/tiles6.md) | 294,478 / 294,478 | All exported entrance, shell and landing triangles including winding |

The first exterior pass found 84 obstructed approaches. The final pass uses a shorter starting distance at 171 sites. The original Crystal Bridges low edge failed the terrain check at 77 boundary points. Correcting the joined roof and wall positions cleared all 119,247 intersection samples against the terrain, with a minimum margin of 0.138 m. Those repairs apply to the sandbox terrain and derived game representations.

[The complete ledger](reports/pressure6.json) includes separate diagnostics for 63 original pairs with plan overlap, 483 sites beneath projected crowns, and 24 low entry edges. A passed trial tests a particular route or sweep. It does not certify every approach angle or moving vehicle interaction. [Room dimensions and scaling](docs/rooms6.md) include 95 reduced horizontal fits and 1,584 reduced vertical envelopes. Private layouts, real door accessibility and correspondence between room windows and actual exterior windows remain unverified.

### Assets and port

The master reopened in Blender 4.3.2 with the new 11-batch, 294,178-face layer fitted to the 8 m surface. The standalone packed glTF has 524 nodes and 381 embedded images. The [game package](streaming/distribution/release.json) contains 155 spatial tiles with two visual levels, 632 collision meshes with 2,938,256 triangles, 15,067 road segments, 31,353 lanes, 16,782 sidewalk segments, 527 controls, 18,402 water records and 19,367 door records. All five compatibility tests passed, including 22 cross-tile doorway cases. Chromium rendered all eight spawn points using the actual loader. See [the integration plan](docs/BTA6.md) for the remaining host application work. BTA was inspected read-only.

### Interactive checks and performance

The [six street and room walks](gallery/entries.html) started in the portable High viewer. Browser automation approached each doorway with forward input, tested its light switch, and backed out without choosing a room. A second desktop run exercised 2863, 19256, 3, 8574, 19313 and 19367 on the served Low build. Touch input covered 17493, 17508, 17971, 17424, 8574 and 19313. The [19 captures](reports/entries_gallery.json) are from the final portable HTML. The gallery passed at four screen widths. The older galleries, water and campus launch links, swimming, driving, walking, flying, mobile layouts and scene controls have separate regression checks.

Chromium 156.0.8078.79 used ANGLE SwiftShader on the same four-core cloud CPU allocation. The [baseline](reports/entries_before.json) is the unmodified portable viewer at `46009f8`. The [new measurements](reports/entries_after.json) use the released viewer. We ran them serially after browser checks. Each row covers 60 synchronized frames per version, ten at each of three drive views, two walks and one aerial view. The short samples measure software rendering, including GPU synchronization. They do not predict frame times on a dedicated GPU.

| Preset and resolution | Median before | Median after | Change | P90 before | P90 after | Peak draw calls after | Peak triangles after |
|---|---:|---:|---:|---:|---:|---:|---:|
| Automatic Low, 576 × 360 | 153.15 ms | 149.00 ms | -2.7% | 187.30 ms | 181.10 ms | 278 | 459,274 |
| High, 960 × 600 | 1,014.00 ms | 1,006.00 ms | -0.8% | 1,583.00 ms | 1,663.30 ms | 565 | 598,402 |

Both measurements retain the previous draw limits of 1,550 calls and 1,350,000 triangles. The software renderer remains below an interactive game frame rate even at Low. Try automatic quality first on a hardware-accelerated WebGL 2 device. These outdoor samples do not measure every street, room or a running BTA game.

The [reproduction steps](docs/entries6.md) include the paired measurements, package assembly and tests. The full raw acquisition preflight declines a new download when the disk already exceeds 70% usage. The cached offline preflight from the world stage passed. The release uses the existing source inventory.
