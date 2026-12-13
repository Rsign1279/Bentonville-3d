# Building inventory and estimated roof elevations

## Rebuild

Run from the project root with the documented Python environment. First run `scripts/limits.py` and follow the [OSM extraction](roads.md) and [terrain and lidar](elevation.md) instructions. The historical and current surface manifests must match the cached lidar tiles. The building processor reads their single-return flags alongside elevation.

```sh
python scripts/buildings.py --fetch
python scripts/buildings.py
```

The first step downloads two Microsoft tiles, checks SHA-256 and queries the AGIO envelope in batches of 500. It checks page lengths, total count and unique object IDs. AGIO is a live service and can change. The second step writes `derived/buildings.parquet` and [reports/footprints.json](../reports/footprints.json). The optional `--provisional` switch skips lidar for early inspection. It overwrites those two products, so rerun without the switch before exporting. Local caches remain outside version control.

## Sources and terms

* © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), via Geofabrik. See [roads.md](roads.md) for the snapshot, repairs and datum operation. OSM-derived databases are subject to the ODbL. These scripts document how to reproduce the transformations. Preserve attribution on produced works.
* Microsoft [Global ML Building Footprints](https://github.com/microsoft/GlobalMLBuildingFootprints), [CDLA Permissive 2.0](https://cdla.dev/permissive-2-0/) per the publisher. Tiles [023113001](https://minedbuildings.z5.web.core.windows.net/global-buildings/2026-02-03/global-buildings.geojsonl/RegionName=UnitedStates/quadkey=023113001/part-00087-4feead82-d499-422b-94cb-c036c212127a.c000.csv.gz) and [023113010](https://minedbuildings.z5.web.core.windows.net/global-buildings/2026-02-03/global-buildings.geojsonl/RegionName=UnitedStates/quadkey=023113010/part-00160-4feead82-d499-422b-94cb-c036c212127a.c000.csv.gz) are dated February 3, 2026. The version date differs from observation dates. Tile key plus one-based line number identifies a feature. Heights are machine estimates in metres. Missing, negative and very low estimates occur.
* Arkansas GIS Office [BLDG_FOOTPRINTS_COMPOSITE, layer 54](https://www.geostor.arkansas.gov/arcgis/rest/services/FEATURESERVICES/Structure/FeatureServer/54). The layer credits Microsoft, DHS, FIMA, FEMA’s Response Geospatial Office, Oak Ridge National Laboratory, USGS and Arkansas GIS Office. AGIO combines Microsoft polygons and supplemental FEMA features. The [Arkansas GIS Hub](https://geodata.gis.arkansas.gov/) links to [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) as its licensing page. The individual service metadata provides attribution without a separate license grant. Retain upstream terms and check with AGIO before redistributing source data. Here polygons were spatially selected and de-duplicated.
* [USGS 3DEP and Arkansas GIS Office elevation](elevation.md). USGS data are public domain. The state service does not specify separate terms. Lidar elevations were sampled, filtered and normalized by the terrain as described below.
* Evaluated and excluded the public [USACE National Structure Inventory API](https://www.hec.usace.army.mil/confluence/nsi/technicalreferences/latest/api-reference-guide). The [NSI field documentation](https://www.hec.usace.army.mil/confluence/nsi/technicalreferences/latest/technical-documentation) identifies the footprint source as the origin of `bldheight`. The 16,529 positive heights in the exploratory city query all cited Bing. This is unsuitable as independent verification of Microsoft estimates. No NSI attributes are included or redistributed. No separate license was established for its third-party inputs.

## Reconciliation

Coordinates are NAD83 / UTM zone 15N in metres. AGIO returns this CRS directly. Microsoft and OSM use the ESRI 108190 operation documented in `scripts/georef.py`. Positive-area intersection with the municipal polygon retains the complete footprint, including buildings crossing the boundary. One proposed OSM building is excluded. The extractor keeps construction and ruins tags, so their current condition needs field review.

Priority is OSM, then Microsoft, then AGIO. When adding a source, a footprint overlapping at least 20% of the smaller footprint in an earlier source is suppressed. Within each source the larger outer footprint wins when more than half the smaller one overlaps. This preserves the original shapes and can merge adjacent structures or retain obsolete features. The retained 19,293 polygons comprise 17,049 OSM, 1,644 Microsoft, 573 AGIO/FEMA and 27 AGIO/Microsoft. There are 81 pairs with some residual plan-view overlap, at most 18.91% of the smaller footprint.

| Input | Eligible footprints | Overlap at least 20% of smaller | Intersection over union ≥ 50% | Intersection over union ≥ 80% |
| --- | ---: | ---: | ---: | ---: |
| OSM | 17,053 | 17,053 | 17,049 | 17,049 |
| Microsoft | 17,751 | 17,751 | 17,387 | 15,947 |
| AGIO | 18,027 | 18,027 | 17,625 | 16,149 |

These tests compare the merged GIS layer with its source layers. They cannot establish present-day coverage or check buildings missing from all three. A footprint with an unknown height still contributes to the GIS comparison. The report gives separate counts for overlaps with known or estimated heights.

## Height inference

The algorithm selects pixel centres inside the footprint after a 0.75 m inset. It uses the full footprint if the inset leaves less than 12 m². Each acquisition is processed separately. Single-return surface maxima are converted to above-ground metres by subtracting the 1 m bare-earth DEM. Historical octree density varies across the city.

For ordinary lidar estimates at least four cells must remain at least 1.5 m above ground and represent half or more of the observed single-return cells. Current tiles additionally require observations on 30% of candidate cells to avoid replacing an older estimate with a small patch at a tile boundary. The selected 75th percentile must be between 1.8 and 55 m. The interquartile range may be up to 3.8 m, or 12 m on complexes over 1,500 m² with at least 30 elevated samples. These are heuristic screens. A tall object may be a tree or tank and some genuine roofs fail the tests. The 25th, 50th, 75th and 90th percentiles describe the accepted elevated returns. They cannot establish individual roof ridges or architectural details.

The priority order for `height_source` is as follows.

1. `lidar` uses the 2024–2025 campaign where tiles were acquired.
2. `osm` uses a numeric height tag.
3. `lidar2015` uses the older decimated survey. New construction or grading can make this stale.
4. `microsoft` uses the highest intersection-over-union match at or above 50%, with estimated height at least 1.8 m.
5. `levels` uses the [OSM Simple 3D Buildings](https://wiki.openstreetmap.org/wiki/Simple_3D_Buildings) nominal conversion of 3 m per tagged storey. This yields a proxy.
6. `lidar2015_sparse` uses exactly three historical observations, each at least 1.8 m high and spanning less than 1 m. This is a low-support estimate.
7. `microsoft_partial` uses a broader or partitioned Microsoft polygon covering at least 80% of the target, with intersection over union of at least 20% and height at least 1.8 m. This assumes a shared roof and may miss a separate storey or wing.

Otherwise height remains null. [The machine-readable inventory](../reports/footprints.json) records how many heights came from each source. No source provides a complete survey of current roofs.

## Inventory versus scene

The inventory includes 16,019 preliminary height values and 3,274 nulls across the merged polygons. The preliminary values can describe a previous occupant of the site. For example, the 2015 campaign predates the new Walmart Home Office. The mesh stage applies the landmark vintage rules and may use more detailed measurements on individual sites. Use the [structure report](../reports/structures.json) for the count of modeled solids.
