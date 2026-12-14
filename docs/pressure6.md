# Building movement and placement tests

The [pressure report](../reports/pressure6.json) covers the [directory](volume6.md) in full. It counts the 19,365 city buildings, West High in Centerton and the separate Crystal Bridges north wing as 19,367 entries. Each has a unique source key. The test checks the signed entrance crossing, fitted room routes, exit and exterior landing for each entry. Frame time and browser rendering require separate browser tests.

## What the tests found

The first exterior capsule sweep stopped at 84 entrances. Tree contact envelopes accounted for 65 of those. Changes to the entrance ranking, terrain sampling and approach selection cleared the obstructions. A second check found that a single straight sweep could miss a high curb or a grazing corner when the viewer split the same move into east and south steps. The final approach selection samples the width and height of the path and falls back to a shorter start when needed.

At Crystal Bridges, entry 16, the original terrain rose above the wall at 77 of 3,216 boundary samples. The generated view lifts the affected part of the roof and its matching wall vertices while preserving the footprint, peak elevation, foundation and copper roof. The largest local adjustment is 1.565 m. This fits the displayed shell to the coarse terrain. It does not alter the original survey or establish a new measured height.

The [audit](../scripts/pressure6.py) intersects all 25,133 projected roof triangles at Crystal Bridges with the original terrain triangles. Within each polygon the difference between elevations is linear, so checking the vertices captures the extremes. Across 119,247 intersection vertices, the minimum clearance rose from −0.805 m to +0.138 m. The audit also verifies matching oriented edges across material seams.

## Results by illustrative use

All 19,367 entries passed the motion tests at all four speeds. The combined count adds terrain support, street and path clearance and trunk clearance. Source plan overlaps, projected foliage and low openings are reported separately. The JSON also groups results by mapped building type and mesh layer.

| Use | Sites | Motion passed | Combined passed | Low at door |
|---|---:|---:|---:|---:|
| Home | 11,998 | 11,998 | 11,998 | 4 |
| Generic | 6,131 | 6,131 | 6,131 | 16 |
| Work | 478 | 478 | 478 | 1 |
| Shop | 231 | 231 | 231 | 0 |
| Shed | 129 | 129 | 129 | 2 |
| Café | 87 | 87 | 87 | 0 |
| Civic | 80 | 80 | 80 | 0 |
| Workshop | 64 | 64 | 64 | 0 |
| Garage | 61 | 61 | 61 | 1 |
| School | 60 | 60 | 60 | 0 |
| Hangar | 22 | 22 | 22 | 0 |
| Fitness | 11 | 11 | 11 | 0 |
| Gallery | 5 | 5 | 5 | 0 |
| Exhibit | 3 | 3 | 3 | 0 |
| Reading | 2 | 2 | 2 | 0 |
| Community Center | 1 | 1 | 1 | 0 |
| Bentonville High | 1 | 1 | 1 | 0 |
| Discovery | 1 | 1 | 1 | 0 |
| Market | 1 | 1 | 1 | 0 |
| West High | 1 | 1 | 1 | 0 |
| **Total** | **19,367** | **19,367** | **19,367** | **24** |

There were 77,468 successful entrance trials and 19,367 clear return positions. Of the exterior approaches, 171 used a shorter start of 1.25 m. The exterior solver ran 2,181,829 continuous shape casts. Inside, all 61,087 rooms passed 244,348 exit trials. The solver checked 51,308 links across ordinary room landings and 5,256 stair connections. It completed 21,024 climbs and 21,024 descents. Each of the 55,831 rooms outside the stair halls had a solid prop, window, door, wall and ceiling probe at every speed. The [room checks](rooms6.md) also test other starting views.

## What moved through the model

- **Entry and exit.** The [headless test](../sandbox/pressure6.mjs) loads the city and creek GLBs, the additional collision shells, four campus meshes, verge contacts and habitat. It runs the production [Rapier sweeps](../sandbox/physics.js), ground and water queries, [portal triggers](../sandbox/portals6.js) and [room solver](../sandbox/rooms6.js) in Node. It reproduces the viewer’s horizontal step order, 0.21 m outdoor substep limit, normal 3 m approach and 1.25 m return position with fallbacks. On each crossing a room takes over at its interior entry pose. These are linked spaces. There is no continuous path through the closed exterior triangle mesh. Browser controls, moving traffic, graphics and animation are outside this test.
- **Four speeds.** Frames last 50 ms. Outdoor walking and sprinting use 3.4 and 9.01 m/s. The 30 and 90 m/s runs use both accelerated walking steps and swept vehicle chassis directed at walls and doors. Drive and flight modes must never open a portal. The driver’s steering and lane controller are outside the pressure test. Downward flight probes target a roof triangle centroid at each speed.
- **Wall contacts.** The test targets the longest exposed wall away from the entrance, retaining the longest original edge as a separate probe when it differs. It records which obstacle stopped each primary cast. A cast that starts in contact is distinct from a moving collision. An intervening tree or structure can stop an approach before the wall. Before the terrain adjustment at entry 16, three probes passed above the submerged wall. The footprint guard still blocked walking there. After the correction all 172 additional probes across 43 sites stopped. The final report includes the exposed wall contact fractions at Crystal Bridges and records any missed casts separately.
- **Indoor routes.** The test creates every assigned room and exercises every exit at every speed. It walks across the landing to each internal door. It climbs and descends each flight, tests both rails, rejects skips over multiple risers and checks 3.06 m total rise. Stair support comes from the stepped profile. Other rooms use Rapier. The test checks occupied furniture or actor bounds and sends sphere casts toward a solid prop, pane, wall, door leaf and ceiling. An intervening obstacle can intercept a cast. The high speeds inside are collision probes, with walking substeps for navigation. Cars cannot enter rooms. The normal indoor control speed is 1.8 m/s times the plan scale.
- **Headroom.** The report identifies 24 wall edges with less than 1.90 m above the chosen threshold, before decorative hoods. See [door heights](volume6.md) and [indoor scaling](rooms6.md). A successful transition does not establish full-sized physical clearance at every point.

## Geometry checks and corrections

The [geometry audit](../scripts/pressure6.py) reads the original GLB arrays and uses the registered exterior rings and courtyard holes in local metres. Its checks cover the following geometry.

| Check | Evidence |
|---|---|
| Support | 1,797,669 boundary samples with at most 1 m between them. Compare the actual terrain with footing height and the interpolated upper wall edge. The repaired variable footings use their individual rim heights. |
| Roads | 224,493 upward source triangles for street paving, Clarendon access and driveway aprons. Originally 731 sites intersected 41,678.274 m² of paving. The final exposed surfaces have zero positive-area intersections. |
| Paths | 164,257 upward source triangles for walks, cycle surfaces, trails and sidewalks. Originally 273 sites intersected 6,639.179 m². Final exposed surfaces and both added landings clear the plans. |
| Trees | All 115,000 city trunk centres and conservative bark radii clear the plans. The separate municipal layer retains 8,880 trunk triangles after removing three conflicting trees from the generated view. All retained bark clears the plans. |
| Canopies | 497 source crowns project over 483 footprints. A projected overhang does not establish a contact in three dimensions. This diagnostic is separate from the trunk test. |
| Adjacent buildings | 63 pairs in the original GLB involve 122 sites and 703.601 m² of positive projected overlap. All 1,955 additional plans clear the other plans. The report retains these source intersections separately from the terrain, street and trunk checks. |

The [runtime adjustments](../sandbox/pressure6.js) take effect before the ground and physics indices are built. They leave the original city GLB intact.

- The [surface cuts](../reports/trim6.json) replace intersecting upward faces with the triangulated exterior remainder, interpolating elevations on each original triangle. The 2 mm setback allows for float32 precision. Underlying pavement foundations, vertical sides, paint and separate bridge components are outside the exposed-surface test. No road centreline or route graph is moved.
- The same data adjust 189 grey roof vertices at Crystal Bridges and the 30 matching wall vertices along the seam. They lower affected footing vertices at 4400, 6248, 11441 and 13413, and raise affected cap vertices at 753, 2863 and 7669. These are adjustments for the 32 m sandbox terrain. The generator samples cap edges every 5 cm or less and adds 12 cm to measured deficits on the seven regular shells. Entrance slabs provide support over a creek at 19313 and over the raised school frontage at 8574.
- The [tree cuts](../reports/treecuts6.json) omit municipal inventory objects 2500, 2501 and 2509 from the generated layer because their stems intersect the newly represented plan at 18953. The generator checks each isolated trunk and its four crown lobes before omitting their triangles. The source inventory retains the observations.

## Reproduction

Use the project root, installed sandbox dependencies, a populated Python environment and materialized GLBs. The pressure runner reads the checked-in cuts and register.

```sh
node sandbox/pressure6.mjs
```

The command writes the JSON and returns a failure status for any missed movement test or unresolved placement error. For separate runs use `--inside`, `--outside` and `--support`, then `--assemble`. Assembly checks the input hashes, reads the three results in `.tmp` and repeats the plan audit. Recompute all stages if the code or inputs change. The optional `.venv/bin/python scripts/pressure6.py --build` regenerates the surface and tree cuts after the [terrain build](rebuild.md).
