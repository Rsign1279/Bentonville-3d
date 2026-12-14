# Bentonville changes and planned work

The [site register](../reports/changes.json) covers twelve locations selected from official announcements, municipal records and city bond schedules checked on 14 December 2026 UTC. Four dates in 2027 are **city estimates**. The register provides context for the existing scene. No building, road, bridge or other geometry was inferred from a construction schedule, permit or announcement.

## What each date means

| Site | Dated evidence | Location source |
|---|---|---|
| Tiger Boulevard overpass | [City street schedule](https://www.bentonvillebond.com/streets) estimates a spring 2027 start | Bond project 10 |
| NE J Street interchange | [City street schedule](https://www.bentonvillebond.com/streets) estimates a fall 2027 start | Bond project 11, in-city segment |
| Water Tower Road | [City street schedule](https://www.bentonvillebond.com/streets) estimates an April 2027 start for phase three | Bond project 1, corridor overview |
| SW 2nd and O | [City drainage schedule](https://www.bentonvillebond.com/drainage) estimates April 2027 completion | Bond project 12 |
| Rainbow Curve | [City street schedule](https://www.bentonvillebond.com/streets) lists an August 3, 2026 start and a third-quarter 2028 completion estimate | Bond project 19 |
| AWSOM Whole Health Campus | [Project announcement](https://awsomwholehealth.org/news/groundbreaking-awsom-whole-health-campus) records the September 17, 2026 groundbreaking | Planning record PLA26-0007, distinct from the existing medical school |
| Crystal Bridges | [Museum announcement](https://crystalbridges.org/news/ozark-discovery-canopy-opens-on-the-crystal-bridges-campus) confirms the June 6–7, 2026 museum expansion and the October 12, 2026 playscape opening | [Museum campus](https://www.openstreetmap.org/relation/8240824) as a whole |
| Phillips Park | Planning record LSD26-0005 has a May 5, 2026 commission date. The record alone cannot establish construction or completion. | City planning polygon |
| Walmart Home Office | The city lists occupancy certificates for permits COM20-0061, COM20-0060, COM20-0059 and COM20-0066, finalized January 22, 2026 | The Always building anchors the four-building group |
| Bud’s Preserve | Occupancy certificate on record for COM24-0009, finalized May 28, 2026 | Point inside the mapped Onyx Coffee building |
| 300 E Central Avenue | Occupancy certificate on record for COM22-0048, finalized November 6, 2026 | Point inside the mapped mixed-use garage |
| SW I Street hangars | Occupancy certificates on record for COM24-0040, COM25-0010, COM24-0032 and COM24-0031, finalized May 21, 2026 | First hangar in the four-record group |

The four occupancy entries use the permit field `FINALED` and require `STATUS = CO ISSUED`. The city may issue a certificate or the tenant may open on a different day. The record links in the JSON return only the relevant fields. Building names and types come from the mapped footprints.

## Coordinates and checks

The [processor](../scripts/changes.py) requests NAD83 / UTM 15N (EPSG 26915) and clips each planning or bond area to Bentonville's limits. It places a representative point inside the largest remaining part. A point on a long project corridor need not coincide with an individual construction site. Each of ten new commercial permit points must fall inside its corresponding OSM footprint. The museum uses the existing [landmark anchor](landmarks.md). Coordinates in `local` are easting minus 391,000 m and northing minus 4,025,000 m. The two decimal places preserve placement during export. No centimetre accuracy is claimed.

Run after preparing the city boundary, OSM building layer and landmark register. The snapshot cache under `raw/changes/` is excluded from Git.

```sh
python scripts/changes.py
python scripts/changes.py --offline --check
```

The first command downloads missing records and writes the register. The second repeats the checks using only cached inputs and compares all twelve entries. On a fresh checkout with the prerequisites and no snapshot cache, use `python scripts/changes.py --check` to compare the records with the services. A change in wording, geometry, status or source availability may require a new review. Never relabel a forecast as completed without evidence.

## Sources and rights

* City of Bentonville GIS Department (#COBGIS) publishes the [bond project areas](https://gis.bentonvillear.com/arcgis/rest/services/Hosted/Bond_Projects/FeatureServer/0), [planning items](https://gis.bentonvillear.com/arcgis/rest/services/Planning/Community_Development23/MapServer/323) and [building permits](https://gis.bentonvillear.com/arcgis/rest/services/Planning/Community_Development23/MapServer/188). The public services and their metadata state no separate open redistribution license. This register contains selected factual observations, source links and local site references. The full datasets, municipal project boundaries, drawings and web pages are excluded. Confirm terms for any wider reuse.
* City of Bentonville bond pages, AWSOM Whole Health Campus and Crystal Bridges retain rights in their respective announcements and materials. The notes summarize discrete facts. This project incorporates no articles, source pictures or design renderings.
* © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The [Geofabrik extraction](roads.md) supplies building names, types and footprint checks. Keep applicable attribution and share-alike obligations. See [all project sources](../SOURCES.md).
