# Building register and entry positions

The [register](../reports/volume6.json) connects the [source inventory](buildings.md), the [existing GLB](../realtime/Bentonville.glb), and the [additional building models](../sandbox/skin6.js). It covers **19,365 city buildings** and keeps West High, in Centerton, in the same directory. The north addition at Crystal Bridges has its own model entry because it crosses a survey cutoff. Counting that addition separately gives 19,367 entries.

| Directory numbers | Coverage | Source of model geometry |
|---|---|---|
| 1–17,411 | Existing city buildings, including 72 Clarendon homes | Upward GLB faces, matched to the GIS inventory |
| 17,412 | West High | Separate [campus survey](west.md) |
| 17,413–19,366 | 1,954 city buildings previously available as ground visits | Mapped plans, estimated heights and modeled roofs |
| 19,367 | Crystal Bridges north addition | Separate mapped plan, estimated height and modeled roof |

The additional roofs represent a design estimate. They do not supply new observations of the sites. Public mapping includes garages, roof structures, construction sites, sheds and other small features. A model entry makes no claim about current occupancy, actual openings, interior access or permission to enter a property.

## Reading a record

The array `buildings` retains the directory order. The first record has `id` 1. The string `key` is the stable source identifier for this inventory, with `r8240824-north` for the addition. `layer` records the source mesh family or `visits` for the new models. `kind` is the illustrative use from the [use rules](interior_uses.md). `type` is a coarse building category, often just `yes`. The register omits address fields and raw tag dictionaries.

All coordinates use local metres. Recover NAD83 / UTM zone 15N and NAVD88 elevation using east = 391000 + x, north = 4025000 − z and elevation = 350 + y. Coordinate precision is for geometry alignment. The [terrain and surveys](elevation.md) have greater uncertainty.

| Fields | Meaning |
|---|---|
| `rings`, `area` | Closed [x,z] loops with the counterclockwise exterior first in numerical x,z coordinates, then any courtyard holes. Area in m² excludes holes. |
| `start` | A point [x,z] inside the plan with clearance from its walls. |
| `door`, `normal`, `edge`, `width` | [x,y,z] at the wall threshold, outward unit vector [nx,nz], zero-based exterior edge index, and clear opening width. The exterior approach at distance d is [x + d·nx, z + d·nz]. |
| `entrance`, `trigger` | Placement method and optional distance to the [entry trigger](../sandbox/portals6.js). The default is 0.8 m. Building 8574 uses 1.05 m to clear the projecting school facade. |
| `base`, `top`, `height` | Bottom and peak elevations in local y, then peak height above the selected threshold. A basement or foundation can extend below ground. |
| `roof`, `eave`, `edgeY`, `doorTop` | Roof form, eave reference elevation, exterior wall heights in local y paired with the exterior ring, and interpolated elevation above the door centerline. The additional models use a conservative eave line for openings. Sloping roof ends can rise above it. |
| `source`, `estimate` | Height provenance. The optional estimate stores the initial prediction before raising a roof to clear high ground. |

## Preserving existing measurements

The [generator](../scripts/volume6.py) reconstructs rings from the projected GLB roof edges. It checks each indoor start against the GIS layer and verifies areas, including holes. An independent match by bounding-box center, layer and peak elevation recovers each base from the [dimensions table](../reports/dimensions.csv). Every existing shell has one distinct match. The original roof meshes retain their measured or previously inferred profiles. The `roof` field for these shells is a broad rendering category. Only the new `visits` models use it to generate a roof.

The 17,412 existing models have different kinds of evidence. See [base heights](buildings.md), [supplemental lidar](infill.md), [Clarendon](clarendon.md), [the community center](bcc.md) and [West High](west.md) for acquisition details. In particular, Microsoft values are machine estimates, `levels` uses a storey conversion, and Clarendon lot 37 records a frame at the observation date. The `lidar2025` category includes that frame.

The [earlier ground visits](ground_visits.md) had already been clipped against the source survey plans. The generator checks them again against the actual GLB outlines and earlier visits. Where they overlap, the earlier entry takes priority and the later entry keeps the largest component after a 2 mm separation allowance. The resulting 36 adjustments remove 38.316 m² from the rounded visit plans. All 1,955 additions together occupy 964,308.729 m² and have zero positive-area intersections with any other entry. The pre-existing GLB still has 63 pairs with positive projected overlap, totaling 703.601 m² of pairwise intersection. The following check separates shared source boundaries from actual source intersections.

### Review of the 63 existing pairs

The [GIS overlap report](../reports/overlap.json) and the unrounded GLB give different answers at shared edges. An independent check matched 122 connected shell meshes to the dimensions table, welded landmark material seams and intersected each pair with Manifold3D in double precision. Volumes include footings. The table sums pairs, so it does not measure a union.

| Source geometry and register overlap | Pairs | Register area, m² | Common GLB volume, m³ |
|---|---:|---:|---:|
| Shared source boundary only | 14 | 0.096 | 0.619 |
| Source intersection, under 1 m² | 28 | 7.238 | 33.496 |
| Source intersection, 1 to under 10 m² | 14 | 58.748 | 268.519 |
| Source intersection, at least 10 m² | 7 | 637.519 | 3,925.415 |
| **Total** | **63** | **703.601** | **4,228.048** |

Of the 14 shared-boundary pairs, 13 produce thin slivers in the GLB. Pair 7871/7873 appears only after register rounding. All 49 source intersections have common modeled volume. The seven largest pairs account for 90.6% of the register area in the table, in descending order 5680/5709, 14/9114, 6209/6227, 11742/11747, 8912/9161, 2868/2982 and 5506/5520. The maps alone cannot distinguish attached wings from a footprint error or a change between surveys.

A trial in memory gave priority to OpenStreetMap, then Microsoft, then AGIO, with larger plans first within a source. For the 49 source intersections, all lower-priority solids remained connected after Boolean subtraction. Cutting the corresponding plans retained every start and full-width indoor approach. However, 36 bounding boxes changed by over 1 cm and 11 plans lost over 10% of their area. A separate derived mesh could resolve the intersections while preserving the original files. It would need rebuilt wall finishes and dimension checks. This register preserves the original shells and identifies the affected pairs for review.

## Estimating the remaining heights

The model compares each missing-height site to lidar-based examples using location, log footprint area, broad use group and residential classification. It takes the median peak above grade of 11 closest examples in that combined space. The full candidate pool contains 11,444 models with peaks between 2.2 and 32 m above the interior reference point. Estimated peaks have a 3.2 m minimum. The upper terrain edge sets a second minimum with 2.9 m clearance. Sixteen roofs needed that adjustment by more than 1 cm. Foundations extend 0.52 m below the lowest sampled perimeter point. The perimeter sample spacing is at most 3 m.

The new models have 876 gable, 669 hip, 230 flat and 180 shed roofs. The rules use plan size, use class, available height and footprint complexity. The roof builder aligns the pitch with the plan and clips the planes to the footprint and holes. Form and pitch are illustrative.

For a repeatable accuracy check, the generator withheld 1,147 eligible examples whose directory numbers end in 1, rebuilt the search index on the others, and predicted the held-out heights. Absolute error had a **median of 0.612 m** and a **90th percentile of 2.352 m**. These figures measure agreement with available modeled peaks at known locations. Nearby buildings may share a construction type or acquisition error. The test cannot establish accuracy at the 1,955 previously unresolved locations.

## Doors and clearance

The generator snaps five doors to existing entrance artwork at the Walmart Museum, courthouse, Bentonville High, West High and community center. The front school block is directory number 8574, separate from landmark 10. Another 6,406 openings use the project's [illustrative porch positions](verges5.md). The remaining 12,956 use road or apron direction, wall length, clearance and slope. All door locations are model choices.

Heights follow the sandbox's 32 m terrain lattice. The courthouse threshold follows the [top stair](../reports/facade_depth.json). The ranking penalizes low roof edges, tree crowns, garage panels, poles, fences, vehicles, verge fittings and surface water. Physical testing exposed additional conflicts at a curb, a campus path and a low tree, so the generator selects different edges for entries 7216, 8829 and 19313. The [movement test](../sandbox/pressure6.mjs) checks the final geometry including the special approaches at the creek and school.

The serialized plans pass independent full-width sweeps for every door. From 1 cm off the wall, the entire width stays outside all building plans through 3.15 m outward and inside exactly the selected plan through 1.95 m inward. The narrowest opening is 0.96 m. The smallest start-point clearance is 0.618 m. These horizontal tests exclude props, terrain and foliage. A clear footprint does not guarantee an unobstructed walk from the street.

At 24 existing doors the roof edge is less than 1.90 m above the threshold. Twenty-one use Microsoft height estimates. The [facade renderer](../sandbox/skin6.js) can add a raised entrance hood on low Microsoft proxies. Entries 16083, 16086 and 17263 use 2015 infill measurements and retain low openings. Interior transitions use a trigger and do not imply full standing headroom in those shells.

## Reproduce the checks

Run the register audit from the project root with the [Python environment](rebuild.md). It uses the checked-in JSON reports without GIS caches.

```sh
.venv/bin/python scripts/volume6.py --check
```

For regeneration, complete the [city build](rebuild.md), including supplemental lidar, the separate campuses, current vegetation, [creeks](water.md), [verges](verges5.md), the dimensions CSV, room and use reports, and ground visits. Materialize the LFS assets and prepare the sandbox dependencies. The shell export supplies the same roof edges and number order as the browser.

```sh
mkdir -p .tmp/p2
node sandbox/shells.mjs
.venv/bin/python scripts/volume6.py --replay
```

The replay compares the entire register byte for byte. Omit `--replay` to write a replacement. Regenerate downstream entry, collision, interior and streaming products whenever the register changes.

See the [source ledger](../SOURCES.md) and [building data terms](buildings.md) for inputs and attribution, including © OpenStreetMap contributors under ODbL 1.0, Microsoft Global ML Building Footprints, Arkansas GIS Office, City of Bentonville and USGS 3DEP.
