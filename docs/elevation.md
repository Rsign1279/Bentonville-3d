# Elevation and airborne lidar

## Ground

The [Arkansas GIS Office DEM_HALF_METER_2026 ImageServer](https://gis.arkansas.gov/arcgis/rest/services/ImageServices/DEM_HALF_METER_2026/ImageServer?f=pjson) publishes a 0.5 m bare-earth surface. The service names 2026 as its release year. Its public service metadata contains no copyright statement and does not specify a separate license. Credit the Arkansas GIS Office and USGS 3DEP. The government [USGS 3DEP data](https://www.usgs.gov/3d-elevation-program) are public domain. No raw state tiles are distributed.

The script requests bilinear Float32 exports on a 1 m NAD83 / UTM zone 15N grid (EPSG:26915) for 374 contiguous 1 km squares around the city. In the build, every pixel in the 17,000 × 22,000 rectangle passed the finite elevation range check. The elevation range over that bounding rectangle was 303.422–425.885 m. The mesh spacing is specified separately by the scene builder.

The [USGS AR_Western_B24 source-resolution DEM near the public square](https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/OPR/Projects/AR_Western_B24/AR_Western_1_B24/TIFF/USGS_OPR_AR_Western_B24_15SUA910250.tif) is explicitly tagged NAD83(2011) / UTM zone 15N and NAVD88 metres with GEOID18. The USGS 0.5 m raster averaged to 1 m and the state service differed by 0.0022 m median absolute deviation, 0.0108 m at the 95th percentile and 0.1714 m maximum across this 1 km² tile. This supports a NAVD88 interpretation of the state data and is a consistency check on likely related sources. The comparison cannot measure absolute survey accuracy.

## Above-ground surfaces

USGS 3DEP [Benton County 2015](https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/LPC/Projects/AR_Benton_2015/AR_Benton_Co_2015/metadata/USGS_LPC_AR_Benton_2015_15SUA915245.xml) was acquired December 2–4, 2015. The [AWS Open Data EPT](https://usgs-lidar-public.s3.amazonaws.com/USGS_LPC_AR_Benton_Co_2015_LAS_2017/ept.json) stores horizontal positions in EPSG:3857 and elevation in NAVD88 metres. The extractor selects octree nodes to depth 8 where they intersect the buffered city and the local elevation range, reprojects XY with PROJ and retains observed maximum elevation per 1 m cell rounded to centimetres. At this depth the cloud is decimated. The source selection manifest records every node actually used and its return count.

USGS 3DEP [AR_Western_B24, block 1](https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/LPC/Projects/AR_Western_B24/AR_Western_1_B24/metadata/USGS_LPC_AR_Western_B24_15SUA910250.xml) spans March 16, 2024 through March 24, 2025. The [National Map file index](https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/LPC/Projects/AR_Western_B24/AR_Western_1_B24/0_file_download_links.txt) supplies the LAZ URLs. Each 1 km tile uses NAD83(2011) / UTM zone 15N, NAVD88 metres with GEOID18. Coordinates are placed on the EPSG:26915 municipal grid without a separate realization offset. The script keeps native returns and records tile dates from GPS time. The latest acquired tiles replace the corresponding 2015 tiles in the combined DSM.

Both campaigns are USGS public-domain data. USGS disclaims warranties, requests acknowledgment and requires changes to be disclosed. Neither these derived rasters nor the mesh are endorsed by the USGS. Both processors exclude withheld points, ASPRS noise classes 7 and 18, and returns outside 250–520 m. Cells without a usable return remain NaN. Multi-return flags are evidence of vertical structure. Maxima may represent roofs, canopies, wires or other objects. Subtracting a more recent DEM from historical returns can include grading and construction changes. Do not interpret such differences as surveyed building heights.

## Reproduction

Run from the project root after preparing the limits and Python dependencies.

```bash
python scripts/elevation.py
python scripts/elevation_check.py
python scripts/ept.py --selection reports/ept_nodes.json
python scripts/lidar.py --mode historical
python scripts/lidar.py --mode download --selection reports/dsm.json
python scripts/lidar.py --mode assemble
```

Run in a clean working directory to match the published selection. Omit the selection options to attempt additional EPT nodes or all current 1 km LAZ tiles if bandwidth and disk permit. Requests are resumable at the file level. The archived node selection takes precedence for reproducing the delivered model. Download speed and service availability vary.

The rasters in `derived/` share a 1 m north-up grid beginning at easting 380000 and northing 4034000. The terrain is `dem.tif`, the decimated historical maximum surface is `dsm2015.tif` and the combined surface is `dsm.tif`. Per-tile entries in `reports/dsm.json` identify the south-west easting and northing, survey year, number of in-boundary cell centres and count with actual returns. The current tiles also have source URLs and SHA-256 checksums.

## Coverage of this build

The ground raster is gap-free. The lidar surface used for above-ground measurements has partial coverage. A network outage interrupted the 2015 EPT transfer after 738 of 2,255 candidate nodes. The reduced historical surface has observed returns in 22,317,794 of 92,722,494 municipal cell centres. Return density varies by location and octree depth.

Five current 1 km² tiles contain 70,794,432 points acquired between January 2 and March 6, 2025. They give 4,971,548 valid cells out of 5,000,000 inside these tiles. After replacing historical tiles the observed citywide count is 27,142,334 (29.27%). The usable 2025 tiles have lower-left coordinates (391000, 4025000), (391000, 4026000), (391000, 4027000), (392000, 4025000) and (392000, 4026000). The remaining requested current tiles returned upstream HTTP 503 errors. A roof or tree outside this sample requires other evidence.

## Ground consistency audit

Run `python scripts/lidar_check.py` after the grid and LAZ downloads. The script checks the SHA-256 digest of each modern source and picks the closest non-withheld class-2 return to the centre of each 25 m cell, ignoring elevation during selection. It bilinearly samples the 1 m DEM and evaluates both triangulated terrain lattices at the same XY. The residual is the modeled elevation minus the return elevation.

Of 8,000 cells, 7,921 contained an eligible observation. See [the aggregate report](../reports/lidar_ground.json). All quantities below are vertical distances. These checks quantify terrain simplification over the sampled downtown area. The returns likely share source data with the DEM, so independent survey checks are still needed.

| Surface | Median absolute error | 95th percentile | Maximum | Above 2 m |
| --- | ---: | ---: | ---: | ---: |
| 1 m working DEM | 0.009 m | 0.053 m | 0.681 m | 0 |
| 8 m terrain | 0.047 m | 0.316 m | 2.529 m | 2 |
| 32 m terrain | 0.150 m | 1.208 m | 6.445 m | 164 |
