# Constraints and workarounds

The cloud user lacks root-directory write permission even with command escalation. The build runs in a private mount namespace with the checkout at `/BentonvilleReplica`, backed by `/workspace/BentonvilleReplica` on the host. No system installation is required. Rebuild scripts work relative to the checkout.

## GitHub delivery

The existing GitHub authentication worked for the initial Git and LFS transfers. The last confirmed remote checkpoint was `76e75f7` on [main](https://github.com/Rsign1279/Bentonville-3d/tree/main). Later attempts returned upstream HTTP 503 errors for Git and the Git LFS verification and batch endpoints. USGS and other unrelated services also returned HTTP 503. Repeated attempts, including slower transfers, did not resolve the connection failure. A successful remote upload and fresh GitHub clone of the finished assets remain unverified. No credentials were changed. The local commits, Git LFS objects and portable history archive preserve the work.

## Source availability and time differences

* The Arkansas ground service supplied continuous coverage. The 0.5 m product was resampled to 1 m and meshed at 8 m and 32 m for memory and rendering limits. These grids smooth short slopes and small features.
* Historical LiDAR downloads stopped at 738 of 2,255 candidate octree nodes. Five current 1 km² tiles were available. Five further tiles returned HTTP 503 after seven attempts each. Observed 1 m surface cells cover about 29% of the city. [Acquisition manifests](docs/elevation.md) preserve the successful selection. Alternate heights come from tags or footprint estimates. Missing heights remain unresolved.
* A 2023 aerial photograph cannot show the completed Walmart Home Office campus or the current Crystal Bridges expansion. The model suppresses preconstruction heights where identified. [Landmark notes](docs/landmarks.md) detail the remaining omissions. No verified, reusable street-level image set was obtained. A Walmart Museum reference request failed with HTTP 503. Procedural walls and the two custom elevations are interpretations.
* Explicit width tags cover only part of the route network. No complete curb, sidewalk, marking or street fixture survey was available. Mapped furniture uses approximate shapes. Tree survey heights and species are sparse. The [canopy estimates](docs/forest.md) miss many street trees.
* City GIS services do not state a separate redistribution license. Raw municipal layers and working downloads are excluded. See the [rights ledger](SOURCES.md) before redistribution.

## Accuracy and modeling limits

The [acceptance report](VALIDATION.md) includes every sampled control and visual review. Road and landmark checks exceed 2 m at multiple locations. Repeated airborne observations and Microsoft height estimates disagree by more than 10% for many buildings. Neither supplies an independent current survey of roof heights. The model leaves 3,284 footprints without volumes and 49 building pairs have overlapping plan areas. Mesh and file checks passed for the properties tested. Complete absence of interpenetration, z-fighting and airborne components remains unverified. A fully surveyed, current and photorealistic city would require new observations and further modeling.
