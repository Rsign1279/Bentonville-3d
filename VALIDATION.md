# Acceptance report · 13 December 2026

**Overall result — partial reconstruction.** The terrain covers the municipal extent. The independent comparisons fall short of the requested position and height thresholds. Complete building volume, fully modeled streets and photographic fidelity remain unverified. Use this model for visual context and investigation.

## 1 · Coverage

| Check | Result | Evidence |
|---|---|---|
| Municipal area | 92,722,644.51 m², four polygon parts in EPSG 26915 | [Extent](reports/extent.json) |
| Master and coarse terrain | 0 m² missing in the extent. Both solids cover 109,264,896 m² including a boundary apron. | [8 m](reports/ground8.json) · [32 m](reports/ground32.json) |
| Imagery | 116 tiles cover the boundary plus 250 m. No wholly black or white city blocks in the 5.12 m scan. | [Input census](reports/inputs.json) · [Raster check](reports/ortho_check.json) |
| Street and path network | 12,076 visible-surface route lines as inspection guides. 7,122 street lines, 4,954 walking and cycling lines. The 230 exclusions include proposed works, construction, tunnels and indoor corridors. | [Routes](reports/routes.json) |
| Municipal street comparison | 129,174 length-weighted probes at intervals ≤ 5 m on 4,594 city records covering 633.98 km. 83.481% within 2 m and 94.534% within 5 m of a model street axis. Name and class were not required for this proximity test. | [Coverage](reports/coverage.json) |
| Building inventory | 19,293 consolidated footprints. 16,009 solids, 82.98% by count and 82.50% by summed plan area. 3,284 unresolved footprints plus the separate museum extension remain as inspection outlines. | [Fusion](reports/footprints.json) · [Solids](reports/structures.json) |
| Canopy | 82,200 estimated sites. Only 176 of 5,141 municipal tree pins are within 5 m. The model misses street trees and includes uncertain older crowns. | [Forest](reports/forest.json) |

The master uses an 8 m grid sampled from a 1 m DEM. The DEM was exported from the 0.5 m state source. Coverage refers to plan area, not native resolution everywhere. The LiDAR surface returns cover 27,142,334 of 92,722,494 city cells at 1 m, including 4,971,548 from five recent tiles. The other observed cells use decimated 2015 data.

| Reference | Eligible footprints | Overlap any merged footprint by ≥ 20% of smaller | Any positive overlap with solid | Solid intersection over union ≥ 50% |
|---|---:|---:|---:|---:|
| OSM | 17,053 | 17,053 | 14,511 | 14,499 |
| Microsoft | 17,751 | 17,751 | 15,876 | 15,602 |
| AGIO | 18,027 | 18,027 | 15,687 | 15,372 |

The three inventories share source features. A match may be many-to-one. These numbers do not establish that every physical building is present. The [solid comparison](reports/coverage.json) uses the footprint associated with each emitted solid. The current GLB omits unresolved guide outlines. Neither model contains citywide geometric curbs, lane paint, sidewalks or verified widths. Ground photos carry much of this information visually. The master includes editable linework and roughness masks for 965 parsed width tags and 172 water areas.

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

[Open the comparison atlas](gallery/index.html) locally. It pairs 30 aerial and three eye-level renders with 30 north-up 2023 USDA image windows. [Per-view notes, coordinates, source URLs and JPEG digests](reports/views.json) record the individual reviews. Map labels denote site context. The camera projects a different perspective. NAIP cannot verify the appearance of a vertical facade or a street-level sight line.

[Image registration](reports/registration.csv) matched the state ground texture with NAIP. Of 30 windows, 26 had sufficient spatial support. Median fitted center shift was 0.700 m and the largest was 1.853 m. Only 822 of 999 supported-window inlier correspondences were individually under 2 m. The dome, Walmart Home Office, Handcut Hollow and Slaughter Pen had insufficient support. [Candidate matches](reports/tie_points.csv) include rejected observations. The same NAIP windows helped reject vegetation in clearings.

Revisions included the surveyed plaza rim, fixed-height texture charts on the two front elevations, a less obstructed courthouse camera, removal of a tree spike at Compton Gardens, and exclusion of preconstruction campus heights. The seasonal profile on the square may be temporary. Landmark roofs are approximate, facades repeat, captured vehicles and shadows lie in the imagery, the dome has no shell, and the new Walmart campus remains incomplete. No claim of hyperrealism or complete architectural reconstruction is supported.

## 4 · Technical review

* [Blender file check](reports/master.json) opened the saved master with factory settings, loaded its two relative libraries, decoded 317 distinct image files and compared serialized vertices, triangles and face material indices with the build. All 33 cameras and five prototype references were present. The gallery was rendered with Cycles on CPU.
* [Master terrain](reports/mesh_ground8.json), [buildings](reports/mesh_structures.json), [street assets](reports/mesh_furniture.json) and the five crown prototypes passed directed-edge pairing, repeated-pair, nonzero triangle area and signed volume tests. The optional GIS wire guides are intentionally open. They are excluded from rendering.
* [Wall probe results](reports/solid_controls.json) cover 796,157 locations. No tested wall base was above terrain. No wall top was buried at a tested point. The maximum deviation of the upper-quartile roof value from the stored design value was under 0.00004 m. This checks serialization only.
* [Cross-object overlap](reports/overlap.json) found 49 solid pairs with positive plan overlap above 0.001 m², totaling 703.41 m², and 45 pairs with shared boundary lines. None of the overlapping pairs had nominal roof levels within 1 cm. Shared walls and intersections can still create artifacts. Absence of z-fighting, hidden self-intersections, floating subcomponents and all normal errors has not been proven.
* [Optimized GLB](reports/realtime.json) passed schema, buffer, texture and instancing readback and a separate Trimesh import. All 316 embedded images decoded. Connected-solid checks include orientation. There are 1,243,592 stored triangles and 82,200 tree instances. The minimum tested base embedment was 0.349998 m. No sustained frame-rate benchmark was performed.

## 5 · Delivery

See [progress](PROGRESS.md) and [blockers](BLOCKERS.md) for Git and fresh-checkout results. Local verification is distinct from remote publication.

## 6 · Reproduction and opening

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

The [sandbox](sandbox/README.md) uses the same GLB. SHA-256 checks matched both the eight served pieces and the embedded single-file build against [the original report](reports/realtime.json). Its walking surface matched all 213,408 upward terrain triangle centers and the building projection agreed with 136,014 samples at GLB coordinate precision. The tests cover point queries. Trees and small street features have no collision geometry.

Chromium loaded the 30-destination menu and supported movement, height changes, reset, switching modes and jumping to the Walmart Museum and Crystal Bridges. The portable build was exercised as a single served HTML file on a 390 × 810 touch viewport. This browser restricts direct file navigation, so the test used a loopback server serving only that file. Actual phone hardware and local file policies may differ.
