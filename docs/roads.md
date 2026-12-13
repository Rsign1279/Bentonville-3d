# Transportation, amenities and associated reference layers

Run `python scripts/roads.py` after `python scripts/limits.py`. Use `--only osm` or `--only city` to run one source family. The raw downloads and intermediate GeoParquet files stay out of Git.

## OpenStreetMap

© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). [Geofabrik Arkansas extract](https://download.geofabrik.de/north-america/us/arkansas.html), replication time 2026-12-12T21:21:21Z. The [dated PBF](https://download.geofabrik.de/north-america/us/arkansas-261212.osm.pbf) matched the download from the latest endpoint by the provider's MD5. The script checks SHA-256 `2501e29455ce687b25d782fa6d9e899e893007cdcb369f1c68846cccc87a4f10`. Geofabrik rotates its daily snapshots. If necessary, obtain an alternative Arkansas extract and pass `--pbf raw/alternative.osm.pbf`. A different date changes the result and requires new validation.

The script is the reproducible transformation for the OSM-derived databases. Those databases remain available under ODbL 1.0. Keep attribution with any published renders or other produced works and preserve applicable share-alike obligations when distributing derivative databases. OSM tags are observations volunteered by contributors. Geometry quality, survey dates and tag coverage vary.

Osmium builds multipolygons and linework, retaining source element IDs and tags. Coordinates go from WGS 84 to NAD83 / UTM zone 15N, EPSG 26915, via the ESRI 108190 operation in `scripts/georef.py`. Unknown collection epochs and WGS 84 realizations limit absolute accuracy. Water, woods, land use and road lines are clipped to the city. Building and part polygons retain the whole intersecting geometry and nodes retain point coordinates. The state parser skipped 5 empty building rings and 9 geometry creation failures before city filtering. A second pass compares nearby raw closed building ways against assembled IDs. It recovered one city building, Bentonville Community Center (w751973534), by repairing a twice-traced ring to one polygon of 5,810.82 m². The other skipped objects are statewide counts and their local effect is unknown. The source does not establish completeness. Building polygons larger than about 2 km extending into town from outside the expanded bounding box could be missed by the first-vertex prefilter.

The initial city extract contained 11,971 highway ways in 12,306 clipped segments including proposals, construction and tunnels. Width was tagged on 1,010 segments, lanes on 1,024 and surface on 5,747. Missing attributes stay null in the database. Building heights were directly tagged on only 3 of 17,054 footprints, and 193 had levels. Also extracted were 27 building parts, 172 water polygons, 20 wooded or scrub polygons, 1,646 land-use or amenity polygons and 3,796 selected point features. Layer overlaps are possible.

## City of Bentonville GIS Department

These are separate public ArcGIS reference layers in the city's [GIS catalog](https://gis.bentonvillear.com/arcgis/rest/services). The services provide public query access. No explicit open redistribution license was found in the layer metadata. Credit the City of Bentonville GIS Department (#COBGIS) and consult the city for permission before redistributing these databases. No raw municipal downloads are included here.

* [NewWorld Centerlines](https://gis.bentonvillear.com/arcgis/rest/services/Transportation/NewWorldCenterlines18/MapServer/0) supplies a reference for intersection checks. The initial extract had 4,594 features with lane counts and 13 with road width.
* [Sidewalks and trail linework](https://gis.bentonvillear.com/arcgis/rest/services/Parks/Parks_Recreation18/MapServer/158) includes 7,747 records, including 6,425 sidewalks and 337 painted crossings. Width appears on 185. The service label mentions natural surface trails, while the returned records also cover paved connectors and sidewalks.
* [Tree inventory](https://gis.bentonvillear.com/arcgis/rest/services/Parks/Parks_Recreation18/MapServer/0) contains 5,141 intersecting trees, including 53 reported heights and 47 species entries. This is a sparse municipal inventory.

A spatial envelope and ID-ordered pages restrict downloads to relevant fields and areas. ArcGIS projects to EPSG 26915 directly. City features retain their complete geometry when intersecting the limits, avoiding false endpoints on the boundary. Public data can change during a rebuild.
