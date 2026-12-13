# Spatial and height controls

Run `python scripts/controls.py` after building the road, terrain and building geometry and landmark index. The script uses Poppler's `pdftotext` command. Run `python scripts/controls.py --survey-only` to fetch and parse the survey sheets separately. All planar coordinates in these reports use NAD83 / UTM zone 15N (EPSG 26915) in metres. Positive signed differences mean model minus comparator. Counts apply strict inequalities to unrounded values. The percentile summaries use NumPy's linear quantile interpolation.

![Mapped street and building comparisons](../reports/control_map.svg)

## Coordinates

Municipal service outputs use direct `outSR=26915`. The WGS 84 longitude and latitude inputs from OpenStreetMap and Microsoft use [Esri operation 108190](https://pro.arcgis.com/en/pro-app/latest/help/mapping/properties/pdf/geographic_transformations.pdf), followed by projection to UTM. Run `python scripts/georef.py` to compare a city street vertex (OBJECTID 3) served in both coordinate systems. At that vertex the generic PROJ default transformation produced a 0.96 m offset. The explicit transformation reproduces the city's own conversion within 1 mm. Individual imagery and GPS capture epochs remain uncertain.

## Intersections

[Street sample](../reports/street_controls.csv) compares the model road coordinates from © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under ODbL 1.0 to the [City of Bentonville transportation centerlines](https://gis.bentonvillear.com/arcgis/rest/services/Transportation/NewWorldCenterlines18/MapServer/0). City centerlines are a separate comparison layer. The service provides public read access without an explicit open redistribution license. The repository includes selected measurement results, with the full source kept in the rebuild cache.

1. Include named, through-traffic street classes in the OSM input and named city roads. Normalize cardinal directions and street suffixes. Within each dataset, look for an exact shared vertex in the city with at least three incident segments and exactly two distinct normalized street names.
2. Retain each unordered pair of names occurring at exactly one such point in each network. Verify every OSM junction against its exported construction vertex in `derived/routes.npz` within 1 mm. Measure the stored route coordinates.
3. Start at the point nearest the mean model position. Repeatedly take the point farthest from the already selected set until 64 sites have been chosen. No reference distances drive selection. Report the full set as well.
4. Measure Euclidean distance to the municipal point. Different carriageways, edits, alignments and naming conventions can all affect results. The largest full-set discrepancy involves SW Lexington Avenue and SW Chestnut Hill Road. OSM labels the road at the city's intersection Southwest Whitmarsh Road and places the Lexington junction farther north. This remains in the aggregate.

The route build inserts every crossing of an 8 m grid edge or triangle diagonal. Samples at one quarter, one half and three quarters of every segment showed a maximum vertical departure of 1.444 m with the earlier 6 m densification and 0.000181 m or less after splitting. [Route statistics](../reports/routes.json) record the final count and maximum. Conformity to the mesh does not establish bridge deck elevation.

The first run used the generic datum operation. The sample had a 1.968 m median and 34 of 64 under 2 m. The switch to Esri's documented transformation was checked against the city's own projection service. No offset inferred from the street residuals was applied to the geometry.

## Surveyed elevations

[Terrain sample](../reports/terrain_controls.csv) uses [City of Bentonville GPS control inventory, layer 19](https://gis.bentonvillear.com/arcgis/rest/services/Planning/Community_Development23/MapServer/19) and the associated official monument sheets, for example [mark 7](https://gis.bentonvillear.com/mgweb/linkedcontent/GPSpoints/7.pdf). The sheets are dated December 31, 2019 and April 17, 2024. The city publishes the sheets for public access without an explicit open license. The script obtains them from the city and extracts measurements locally. The PDFs are excluded from version control.

Convert the printed NAD83 Arkansas North coordinates from EPSG 3433 and the NAVD88 elevation from US survey feet using 1200/3937 m per foot. Of 21 marks, all 15 within the city are used. Mark 1A and mark 54 have map pins more than 8 m from the printed positions. The sheet controls every sample, irrespective of the offset. Barycentric interpolation evaluates both the 8 m and 32 m terrain triangles read from `derived/ground*.npz`. The interpolated values must agree within 0.1 mm with the terrain sampler. A monument cap may sit above grade. Terrain errors do not measure building-height accuracy.

## Landmarks

[Corner sample](../reports/landmark_controls.csv) includes all indexed OSM building landmarks with a Microsoft footprint match at 50% or greater intersection over union. Take the unique exterior vertices farthest in each diagonal direction. Locate each point on the saved roof mesh within 1 mm and measure from the stored vertex. The distances to the nearest Microsoft exterior vertex and edge test two different aspects of agreement. A long simplified edge can have a nearby outline and distant vertices. The pass flag uses the stricter vertex distance. Large disagreements at The Momentary and the public library suggest differences in outline coverage, acquisition date or segmentation. Neither source establishes a surveyed corner. The origins of some OSM traces may overlap with Microsoft imagery.

## Building heights

[Geometry checks](../reports/solid_controls.json) use the actual vertex array from `derived/structures.npz`. Each modeled height equals the 75th percentile of that solid’s roof vertex elevations minus its reference grade, the median sampled terrain around the footprint. Foundation depth stays out of this calculation. The reported deviation from nominal roof level checks serialization and mesh shaping, separately from the external comparisons below. The script also checks every roof and foundation node and tests the top and bottom of every wall where it crosses a terrain triangle edge, including courtyard walls. A wall whose top meets the ground can indicate hillside embedment, a change in grade or a mapping disagreement. These tests do not rule out intersections elsewhere on the face interiors.

[Height sample](../reports/height_controls.csv) includes only standard-confidence LiDAR-derived model heights paired with Microsoft estimates. Three-return historical estimates and partial Microsoft footprint matches are excluded. Microsoft heights used to construct buildings are excluded from this comparison. Use the same 1.8 m minimum Microsoft height as in the model, before drawing a spatially spread sample of 64 building interior points by the junction method. The [summary](../reports/control_summary.csv) also includes all eligible estimates and all positive estimates, even sub-centimetre Microsoft values. Absolute percentage difference uses the Microsoft estimate as denominator. Near-zero estimates can dominate averages. Microsoft estimates and LiDAR represent different epochs and potentially different roof statistics. This measures cross-source disagreement. Independent surveyed roof heights would be necessary to certify an absolute accuracy of 10%.

[LiDAR repeat measurements](../reports/lidar_comparison.csv) provide an additional check where newer LiDAR determined the model height and an accepted 2015 value also exists. The point clouds are separate acquisitions. The ground model and measurement footprint are shared, and a building can change substantially over a decade. Use the 2015 height as the denominator and the same spatial selection procedure within the overlap region. This sample has a different geographic distribution from the Microsoft comparison.

[Building sources and licensing](buildings.md) and [elevation sources](elevation.md) describe the model inputs.
