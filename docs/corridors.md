# Interstate, arterial and Greenway details

Build with `python scripts/corridors.py` after [paving](paving.md) and [observed markings](markings.md). The script writes separate closed meshes for 32 m and 8 m ground grids. The [report](../reports/corridors.json) includes contributing way IDs, trail marker IDs, section lengths and tests for each mesh.

## What the mapped data supports

* On I-49, OSM travel direction and lane counts determine stripe offsets. Each carriageway has yellow left and white right edges inset 0.42 m. The 2,577 white lane dividers are 3.05 m dashes at a nominal 12.2 m pitch. Nine mapped bridge segments receive paired 0.79 m high concrete edge barriers. The model follows the on-grade deck, including at bridge sites. It lacks vertical separation at interchanges.
* The other strokes follow lane-counted trunk, primary and secondary roads plus tertiary ways with explicit widths. Yellow indicates opposing traffic and dashed white indicates lanes traveling together. Where directional tags are absent, even lane totals are divided equally. Ambiguous odd totals and roundabouts are skipped. The 6.5 m approach inset leaves room at junctions.
* Named two-way Razorback Greenway bicycle paths at least 2.75 m wide get 1.5 m center dashes. Eight OSM milestone points supply miles 31 through 38. Each post sits on the path, 0.18 m inside the modeled right edge relative to its mapped direction. The raised mile numerals face both directions.

These are design approximations anchored to the road database. Paint spacing, exact alignment, colors, concrete profiles and post designs have no independent field verification. The model cuts back around the [aerial-derived features](markings.md) and favors higher-priority strokes where widths would overlap. Paint uses a nominal 12 mm visible relief and triangular 40 mm buried key to stay readable in real time. Actual pavement paint is thinner.

## Checks

Each model has 10,317 closed positive-volume solids. The real-time model uses 147,586 triangles and 2,018,640 bytes of binary GLB payload. The master uses 315,932 triangles. Tests against the actual deck triangles checked all retained stroke top corners and face centers, totaling 103,638 and 215,290 tests respectively. Both builds omitted 22 candidate strokes after geometric and support checks. The minimum sampled paint clearance was 4 mm. All eight post centers intersected bicycle deck triangles in both meshes. These checks cover the modeled road surfaces and provide no independent positional accuracy estimate.

## Credits

[Transportation sources and dates](roads.md) include © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), and width and lane references from [City of Bentonville GIS](https://gis.bentonvillear.com/arcgis/rest/services) (#COBGIS). The [DEM](elevation.md) credits Arkansas GIS Office and USGS 3DEP, with USGS data in the public domain. The pre-existing paint exclusion mask incorporates Arkansas GIS Office [ADOP 2023](ortho.md). See the [source register](../SOURCES.md) for terms. The state DEM and city services do not specify separate redistribution licenses.
