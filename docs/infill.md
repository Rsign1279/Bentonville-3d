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

The 530 additional historical nodes contain 55,464,547 point records. The three new tiles contain 38,105,787 points collected on 1–2 January 2025. The filters recovered 633 volumes from historical returns and 445 from the newer survey. Together these add 217,620.5 m² of building plan area, bringing the modeled count to 17,087 of 19,293 (88.57%). The remaining 2,206 records still lack supported solids. Of the 1,078 additions, 830 use locally fitted roof surfaces.

An independent Trimesh read reported 1,078 bodies and positive watertight volumes at both pitches. All connected components span three dimensions. Minimum east, north and vertical extents across the components are 2.130, 2.191 and 2.013 m respectively in the display model. Those extents include foundations. Across 20,883 paired floor and roof vertices per mesh, minimum sampled embedment was 0.4999 m and minimum roof clearance exceeded 0.86 m.
