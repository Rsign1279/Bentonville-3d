# Constraints and workarounds

The cloud user lacks root-directory write permission even with command escalation. The build runs in a private mount namespace with the checkout at `/BentonvilleReplica`, backed by `/workspace/BentonvilleReplica` on the host. No system installation is required. Rebuild scripts work relative to the checkout.

## GitHub delivery resolved

The initial Git and Git LFS transfers stalled at `76e75f7` with upstream HTTP 503 responses. Once service resumed, the history passed a fresh secret scan and the Git LFS transfer completed for all 341 historical objects. The [main branch](https://github.com/Rsign1279/Bentonville-3d/tree/main) advanced to the phase 10 commit `162945e`. A new GitHub clone passed Git and LFS integrity checks, GLB readback, Blender opening and a downtown test render. The later phase 11 update reached GitHub at `b4de3c0`. Phases 12–14 also reached GitHub through `8f8d702`. Transient HTTP 503 responses required retries.

## Source availability and time differences

* The Arkansas ground service supplied continuous coverage. The 0.5 m product was resampled to 1 m and meshed at 8 m and 32 m for memory and rendering limits. These grids smooth short slopes and small features.
* The initial historical LiDAR download stopped at 738 of 2,255 candidate octree nodes. Five current 1 km² tiles were incorporated into the initial 1 m surface. That surface covers about 29% of the city. A second, footprint-only pass used 530 more historical nodes and eight additional January 2025 tiles, four shared with the two detailed sites. Its [1,330 new volumes](docs/infill.md) include 616 buildings with older observations. The USGS server interrupted two large transfers. Partial HTTP requests recovered the prioritized 15SUA860190 tile. The other missing heights remain unresolved. [Acquisition manifests](docs/elevation.md) preserve the successful selection. Alternate heights come from tags or footprint estimates.
* The current aerial layer dates to July 2025. It predates some work on the Walmart Home Office campus and the Crystal Bridges expansion. The [2026 records and 2027 project estimates](docs/changes.md) provide context. A citywide survey of 2027 conditions cannot exist yet. The model suppresses preconstruction heights where identified. [Landmark notes](docs/landmarks.md) detail the remaining omissions. No verified, reusable street-level image set was obtained. A Walmart Museum reference request failed with HTTP 503. Procedural walls and the two custom elevations are interpretations.
* Explicit width tags cover only part of the route network. No complete curb, sidewalk, marking or street fixture survey was available. Mapped furniture uses approximate shapes. Tree survey heights and species are sparse. The [canopy estimates](docs/forest.md) miss many street trees.
* City GIS services do not state a separate redistribution license. Raw municipal layers and working downloads are excluded. See the [rights ledger](SOURCES.md) before redistribution.

## Building access

The sandbox supports all 17,411 modeled shells. The other 1,954 mapped footprints have [ground visits](docs/ground_visits.md) and lack measured building volumes. Verified plans for room divisions, upper storeys, interior fittings and door locations were unavailable. The walkable interior uses the exterior footprint. Lot 37 in Clarendon Heights was still being built during the January 2025 survey. The center’s window layout, the house trim and many planting heights are approximate. See [the indoor guide](docs/entry.md).

## Accuracy and modeling limits

The [acceptance report](VALIDATION.md) includes every sampled control and visual review. Road and landmark checks exceed 2 m at multiple locations. Repeated airborne observations and Microsoft height estimates disagree by more than 10% for many buildings. Neither supplies an independent current survey of roof heights. The model leaves 1,954 footprints without volumes and 49 building pairs have overlapping plan areas. Mesh and file checks passed for the properties tested. Complete absence of interpenetration, z-fighting and airborne components remains unverified. A fully surveyed, current and photorealistic city would require new observations and further modeling.
