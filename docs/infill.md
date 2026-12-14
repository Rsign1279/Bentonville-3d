# Additional volumes from airborne measurements

The [infill processor](../scripts/infill.py) starts with the 3,284 unmatched records from the [base city inventory](buildings.md). It tests supplemental USGS 3DEP returns against those footprints in isolation. The base GLB, imagery, DSM and footprint inventory remain intact. See [the pinned selection and per-building measurements](../reports/infill.json) for the total, source campaign, sample support, plan area and modeled roof elevations. The horizontal reference is NAD83 / UTM zone 15N. Elevations use NAVD88 metres.

## Sources

* USGS 3DEP public-domain airborne point clouds. The [elevation notes](elevation.md) document the original surveys and alignment assumptions. The 2015 supplement uses [the Benton County EPT](https://usgs-lidar-public.s3.amazonaws.com/USGS_LPC_AR_Benton_Co_2015_LAS_2017/ept.json). Append `ept-data/{key}.laz` to the EPT directory for each additional node key in the report. Depth 7 and 8 nodes containing previously unsupported footprints were prioritized. Previously sampled nodes are reused from the base gridded cache.
* Recent data come from [AR Western B24 block 1](https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/LPC/Projects/AR_Western_B24/AR_Western_1_B24/0_file_download_links.txt). Additional 1 km tiles were selected by count and area of missing footprints. The report records each URL, SHA-256, acquisition dates and return count. LAZ bytes are reduced in memory to observed maxima and multiple-return flags without replacing the five source tiles of the original model.
* See [the source ledger](../SOURCES.md) for the Arkansas GIS Office terrain and the OpenStreetMap, Arkansas and Microsoft footprints and their terms. Changes include reprojection, filtering, gridding, surface estimation, triangulation and extrusion. The publishers do not endorse these changes.

## Rebuild

Run after the base terrain, buildings and structures steps in the project Python environment.

```sh
python scripts/infill.py
python scripts/infill.py --offline
```

The first command uses the selection in `reports/infill.json`. The second repeats the calculation from the local cache. The supplementary data cache lives in `raw/infill/`. Only use `--select-cache` when intentionally replacing the manifest with a new selection. A new selection requires new validation.

The two outputs are `derived/infill.npz` for the 32 m display terrain and `derived/infill8.npz` for the 8 m master terrain. Each includes local XYZ positions in metres, indexed triangles, face materials, an sRGB palette and material names. The two meshes share roof geometry and differ in foundation depth.

## Measurement and validation

Single-return cells inside the footprint use the same 0.75 m inset and quartile rules as the [base inventory](buildings.md). Recent observations take precedence. Historical returns qualify only if no newer single-return samples were available. They require at least four observations, coverage of 10% of candidate cells, a 75th percentile height of at least 1.95 m and a 90th-to-25th percentile spread below 5.5 m. Additional screening rejects weak support, mixed tree peaks, identified open structures, construction and significant overlap with other building solids. Special sites with a survey-year restriction cannot use historical heights.

Where surface measurements are sufficiently dense, each roof vertex uses the median of the nearest five qualified observations. Sparse coverage and roofs under 50 m² use the observed upper-quartile elevation as a planar approximation. Foundations extend half a metre below the lowest grade sampled at mesh vertices and along boundary segments spaced no more than 1 m apart. Low roof contours that intersect the terrain screening band are replaced by the measured planar approximation or withheld. The script checks positive volume for every solid in both meshes, triangle areas and oriented edge pairing. The neutral wall and roof colors are illustrative. The method cannot rule out trees, changed or demolished structures, datum differences or measurement errors. A historical roof observation does not independently establish the current roof height.

## Results for this selection

The 530 additional historical nodes contain 55,464,547 point records. The eight additional 1 km² tiles contain 101,900,407 points collected on 1–2 January 2025. Four of the latter also supply Clarendon Heights and the community center. The [range download helper](../scripts/usgs_laz.py) checks response status, the exact byte span and the entity tag of each part before assembling a tile. A pinned download must agree with the SHA-256 recorded in the inventory.

The filters retained 616 historical volumes and 714 from recent observations. These add 308,834.2 m² of plan area to the earlier model. Of the 1,330 additions, 1,075 use locally fitted roofs. After the 72 Clarendon homes and the community center replacement, 17,411 of 19,365 consolidated footprints have modeled volumes. The other 1,954 allow [ground visits](ground_visits.md).

The [independent Trimesh read](../reports/infill_check.json) reported 1,330 connected volumes at both pitches. Both assemblies passed the watertight and winding checks. Among 28,753 floor and roof vertex pairs per mesh, minimum embedment exceeded 0.4999 m and minimum roof clearance exceeded 0.86 m. Rerun with `python scripts/verify_infill.py`.
