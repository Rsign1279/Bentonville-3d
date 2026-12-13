# Orthophotography and registration

## Surface texture

The [Arkansas GIS Office Digital Orthoimagery Program 2023 image service](https://gis.arkansas.gov/arcgis/rest/services/ImageServices/IMAGERY_9IN_2023/ImageServer) supplies statewide 9-inch aerial photographs. Its [ArcGIS catalog record](https://www.arcgis.com/home/item.html?id=d6f9216a30814a9f8075a96a9c11d9ff) credits the Arkansas GIS Office and identifies the work as free of known copyright restrictions, permitting copying, modification and distribution even for commercial purposes. The [machine-readable record](https://www.arcgis.com/sharing/rest/content/items/d6f9216a30814a9f8075a96a9c11d9ff?f=json) has the terms in the `licenseInfo` field.

Run `python scripts/ortho.py` after `raw/limits.geojson` exists. It requests ImageServer exports in NAD83 / UTM zone 15N (EPSG 26915), sampling the imagery at 0.32 m/pixel over the city plus a 250 m margin. Each export covers 1,280 × 1,280 m, with subdivision on persistent server errors. It records the received JPEG bytes in a local cache. It creates an RGB, north-up, tiled JPEG-compressed BigTIFF at `derived/ortho.tif`. Areas beyond requested tiles are black. The script checks every response, the union of export footprints against the buffered city and a sample inside every assembled tile. The output `derived/ortho.json` records grid bounds, source-tile SHA-256 digests and area outside the requested tile union. Compression, reprojection and the interpolation performed by the state service limit effective detail. The grid spacing does not establish absolute accuracy.

After the building and water layers are available, run `python scripts/ortho_check.py` to produce the [pixel coverage check](../reports/ortho_check.json). The check reads all 16 × 16 pixel blocks intersecting the limits and counts fully black, fully white and other uniform RGB blocks. It writes center locations and colors to `derived/solid_blocks.csv`. A flat color alone is inconclusive. Bright roofs and still ponds can appear uniform at this scale.

The scan found no fully black or fully white blocks among 3,557,516 tested. Of 2,275 uniform-color block centers, 2,183 fell in mapped buildings and 75 in mapped water. Inspection of 51.2 m crops around the 17 remaining centers showed bright structures and ponds. The check detects common missing-imagery artifacts but cannot rule out every local error.

## Separate aerial reference

The [USGS National Map NAIP Plus service](https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPPlus/ImageServer) provides the comparison photographs. Credit USGS, USDA, The National Map, National Agriculture Imagery Program (NAIP). USDA NAIP is [public domain with attribution](https://registry.opendata.aws/naip/). See also the [USGS EROS NAIP archive](https://www.usgs.gov/centers/eros/science/usgs-eros-archive-aerial-photography-national-agriculture-imagery-program-naip). The service publication date of March 12, 2025 differs from the flight dates. The Bentonville-area service inventory returned 20 primary tiles credited to USDA-FSA-APFO, with nominal 0.30 m resolution. Nineteen have acquisition date September 30, 2023 and one has October 19, 2023. The inventory also contains overview layers.

Run `python scripts/references.py` after generating `derived/landmarks.json`. It checks the service inventory and requests north-up 1,024 px JPEGs covering 512 × 512 m, in the same CRS as the texture. The reference centers snap to a 16 m grid. Georeference each image using its actual edge bounds in `derived/references/index.json`, which also records the request URL and SHA-256 digest. The program caches the raw responses locally and writes the references to `derived/references/<id>.jpg`. It uses no API key. For an exact rerun, retain the local cache because service imagery can change.

## Cross-source check

Run `python scripts/registration.py` after both downloads. OpenCV SIFT extracts up to 6,000 features per image on a common 0.5 m grid. To reduce repetitive matches, the script requires reciprocal nearest descriptors, a distance ratio under 0.8 in each direction and at most one match per 5 m grid cell. It then fits a 2D similarity transform with RANSAC at a 3 m residual tolerance. The fit is used only for diagnostics. No geometry or imagery is adjusted. A site requires at least eight inliers and at least 5% convex hull coverage to report an offset.

- [Registration summaries](../reports/registration.csv) give the estimated offset from ADOP to NAIP at each image center, east and north components in metres, scale and **unadjusted** median and 95th percentile separations of inlier pairs. `under_2m` counts inliers whose raw separations are below two metres.
- [Feature pairs](../reports/tie_points.csv) include all candidates with both original UTM positions and the inlier flag. Each site's window is processed independently. Overlapping windows may show the same feature repeatedly.

This is a relative comparison between aerial products. Local parallax, differences between flights, shadows and foliage affect matches. Some features can be false matches and a common absolute bias would be invisible. The test cannot certify survey accuracy, building heights, facade appearance or the correctness of every modeled footprint.

The checked build produced 1,997 candidate pairs in 30 windows. Twenty-six windows had sufficient support. Dome, Handcut Hollow, Walmart Home Office and Slaughter Pen did not. For the supported windows the median fitted center offset was 0.700 m, with a maximum of 1.853 m at Vaughn. Only 822 of 999 supported-window inlier pairs had raw separations under 2 m. Large mismatches can survive two-point fits in low-support windows. Exclude those windows from aggregate offsets.

## Interpretation of the 30 aerial pairs

Run `python scripts/ortho_pairs.py` to reproduce the local reference sheets. Each pair shows the Arkansas texture on the left and the USDA photograph on the right. Both cover the same 512 m square. These image comparisons help distinguish genuine land-use change from possible modeling errors. Render review is a separate check.

| Sites | Observations from paired overhead views |
| --- | --- |
| Square, downtown, courthouse, Walmart Museum, museum hotel | Matching blocks and roof outlines surround the square. Tree crowns obscure more of the central plaza in NAIP. |
| Crystal Bridges, dome | The sequence of curved roofs across the water is recognizable. The excavated area immediately north changes between flights, as does construction southeast of the museum. |
| Home office, medicine | Large areas under construction. Roof and foundation extents differ substantially between the two flights. Neither image alone describes a completed campus. |
| High school, Thaden | The high school has a connected complex beside athletic fields. The separate angular roof groups and branching paths at Thaden line up across the two products. |
| 8th Street, Momentary | The large rectangular market roof and adjacent parking align. Ground disturbance east of the market and landscaping south of the Momentary change. |
| Compton Gardens, Greenway, Greenway North, Greenway South | The routes pass through a wooded strip, under the highway and alongside residential and commercial blocks. Leaf-on canopy obscures sections. |
| Coler, Handcut Hollow, Slaughter Pen | Road crossings and clearings help locate the trails. Fine trail alignments are difficult to distinguish through the trees. |
| Library, Peel Mansion | Consistent street grids. Downtown leaf cover increases in NAIP. Grading changes are visible near the parking lot south of Peel Mansion. |
| Citizens Park, Memorial Park, Orchards Park, Osage Park, Cornerstone Ridge | The circular drive, ball diamonds, footpaths and distinctive pond shorelines provide common landmarks despite water color and seasonal vegetation changes. |
| Fairgrounds, Vaughn, Wishing Springs | The fairground field has different activity. Building and pavement completion has advanced at Vaughn and Wishing Springs. |
