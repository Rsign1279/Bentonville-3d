# Street trees, forest gaps and ground vegetation

Run `python scripts/plantings.py` from the repository root after the [forest](forest.md), [3DEP infill](infill.md), [street profiles](paving.md), Clarendon clearance and `scripts/refresh.py` passes. Keep the airborne tile caches and process [2025 NAIP](refreshed_imagery.md) with `python scripts/refreshed_imagery.py --city`. The [placement checks](../reports/plantings.json) record counts, elevation sources, distance tests and hashes. The original 82,119 entries remain byte-for-byte equal within each array in `derived/full_trees.npz`. The new sites follow those entries in the same format as [the original forest](forest.md).

## Locations and evidence

The [City of Bentonville GIS Department (#COBGIS) tree inventory](https://gis.bentonvillear.com/arcgis/rest/services/Parks/Parks_Recreation18/MapServer/0) and OpenStreetMap provide candidate trunk coordinates. This pass prioritizes those observations when local texture, green response, canopy shade and available airborne observations support them. It also searches for local peaks in elevated multi-return 3DEP cells. The latest available local campaign takes precedence. Peaks from older sparse 2015 tiles need stronger July 2025 spectral support. The imagery is resampled to the same 1 m grid. Shadows and grass can produce false positives, and a canopy peak can be offset from the trunk.

Airborne heights use the local return above bare earth. When a registered tree has no reliable height, the model uses the original forest's median height-to-radius ratio and an equivalent circle derived from the visible foliage fraction. Radius is further constrained by observed height and clearance from buildings and neighboring crowns. Generic broadleaf forms predominate. Explicit needleleaf tags and inventory identifications of selected conifers inform the alternate form. These are illustrative native-region forms. A species or individual tree cannot be confirmed from this process alone.

The selection excludes mapped pavement, roofs, water, several managed or disturbed land uses and the separately modeled Clarendon and Community Center sites. Registered stems take precedence. The script spreads remaining choices across 32 m cells, preferring sites by streets, paths or parks before adding extra trees in dense stands. The final budget is 115,000 stems. Only new points undergo these placement tests. The report compares inventory distances before and after, checks the saved bases against the triangulated ground and tests circular crown clearance against buildings and other stems. The inventory is used for selection, so distances to it measure coverage only.

## Habitat samples

These are potential ground-cover patches, not a species survey. Strong green pixels with smooth local illumination and little elevated structure indicate grass. Textured groups with low airborne vegetation suggest shrubs. Bright, textured, nearly neutral patches near water or in mapped bare rock suggest possible stones. Some banks may instead contain concrete or gravel. Each placement uses a qualifying pixel center, chosen from 16 m cells for grass, 8 m for shrubs and 5 m for rock. The script excludes nearby trunks and built or wet surfaces and removes duplicates between cells. Estimated patch extent depends on the area of nearby qualifying pixels. Individual leaves, flowers and stones within patches are procedural.

The headerless [habitat file](../reports/habitat.bin) contains 6 bytes per record in little-endian order. The same data in `derived/habitat.npz` use metres directly for `x`, `y` and `extent` and one unsigned byte for `kind`.

| Byte | Type | Interpretation |
|---|---|---|
| 0 | signed int16 | Local easting × 2 |
| 2 | signed int16 | Local northing × 2 |
| 4 | unsigned byte | 1 grass, 2 shrub, 3 rocky ground candidate |
| 5 | unsigned byte | Extent in decimetres |

Add (391000, 4025000) m to local east and north to obtain EPSG 26915. In the browser positive north is negative Z. Sample the rendered terrain for height. The script verifies the packed data against the original coordinates, the compressed NPZ arrays and a gzip round trip in memory.

## Streaming and checks

The current run added 32,881 trees in 152 one-kilometre grid squares. Those include 2,206 municipal tree locations and 23 OpenStreetMap points. Of the added trees, 9,557 are within 15 m of streets, 7,948 within 15 m of paths or trails and 7,182 in mapped parks, gardens and similar areas. These categories overlap. Of the added heights, 4,315 use recent airborne measurements, 26,650 use the older survey and 1,916 use the crown proxy. Confirming a green patch in newer imagery cannot verify an older height.

[The browser module](../sandbox/habitat.js) indexes 232,844 patches in 48 m cells. It draws clumps of solid curved blades, flower heads, leafy shrubs and faceted stones. Nearby companions use separate ground samples. The textured material receives sunlight and ambient light and has no emissive component. The script chooses the nearest eligible patches up to 48 m for grass, 62 m for stones and 82 m for shrubs. Only shrubs cast shadows. A 60,000-triangle ceiling bounds the eight instanced draws. The viewer may show fewer samples, especially along dense edges. Plants can appear or disappear when the observer moves beyond each range.

Run `node sandbox/check_habitat.mjs` after installing the sandbox dependencies. The test visits 290 actual sample coordinates on a sloping test surface, then stresses the budget with synthetic dense samples kept in memory. It checks 399 closed prototype components for paired edges, positive volume, finite attributes and nondegenerate triangles. The largest draw total in this test was 59,958 triangles. This test does not assess photographic likeness or independently survey ground cover.

## Attribution

- City of Bentonville GIS Department (#COBGIS) supplied municipal boundaries, streets, trails and the inventory. The service has no explicit open redistribution license. This analysis includes transformed estimates.
- © OpenStreetMap contributors, [ODbL 1.0](https://www.openstreetmap.org/copyright), via Geofabrik Arkansas. Tree points, land use, access and water masks. Building exclusion also uses Microsoft Global ML Building Footprints under CDLA Permissive 2.0 and the Arkansas composite structure layer. The [source register](../SOURCES.md) gives contributor and service terms.
- USGS 3DEP Benton County 2015 and Western B24, public domain. Arkansas GIS Office elevation supplies the base reference. USDA National Agriculture Imagery Program, FPAC-BC GEO Branch, [July 2025 mosaic](https://apps.geo.fpac.usda.gov/geo-imagery/rest/services/naip/conus_naip/ImageServer), public domain with attribution.
- The retained forest includes derived Meta and World Resources Institute 2024 High Resolution Canopy Height Maps under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), source imagery © 2016 Maxar. The project's [change notes and citations](forest.md) cover the original canopy processing.
