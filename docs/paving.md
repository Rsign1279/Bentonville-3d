# Street, sidewalk, bicycle and trail solids

Use `python scripts/paving.py` from the project root after preparing the [OSM and City GIS layers](roads.md), [building inventory](buildings.md), modelled footprints and both terrain lattices. The script writes `derived/paving.npz` at the 32 m terrain posting, `derived/paving8.npz` at 8 m and the [paving QA report](../reports/paving.json). Run `python scripts/paving.py --readback` to repeat the connected-volume, midpoint and plan-intersection checks on the existing arrays.

The geometry uses local right-handed XYZ in metres. Add (391000, 4025000, 350) for NAD83 / UTM zone 15N easting and northing, and NAVD88 elevation. Each NPZ contains float32 vertices `v`, counter-clockwise triangle indices `f`, per-face color indices `mat`, sRGB bytes `colors` and material names `names`. Preserve shared indices across materials. A handful of coincident boundary vertices belong to separate solids and must remain topologically independent.

## Source selection

© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), via the Geofabrik Arkansas snapshot described in [roads.md](roads.md). The model selects 12,076 city-clipped segments covering 1,548.109 km of mapped linework. It excludes proposed ways, construction, indoor corridors and tunnels. Of the retained ways, 196 have a bridge or boardwalk tag. They follow the terrain because the data used here do not establish deck heights, ramp grading or underpass clearances. Steps use a sloped profile. The crossing order is a display approximation.

Credit the City of Bentonville GIS Department for [NewWorld Centerlines](https://gis.bentonvillear.com/arcgis/rest/services/Transportation/NewWorldCenterlines18/MapServer/0). This layer provides supplemental width and lane attributes. The service offers public access and states no explicit open redistribution license in its layer metadata. No municipal database is distributed here. Consult the city before redistributing its records. Ground heights follow the [project terrain](elevation.md).

The script preserves OSM positions. A city centerline match requires a normalized street-name match and at most 6 m between the OSM midpoint and nearest city line. Width selection is reproducible in `routes()`.

1. Direct OSM widths cover 966 segments. The two additional positive matched city widths, on Southwest Autumn Hills Road and Southwest Velena Avenue, are interpreted as 27 feet (8.2296 m) each. Zero city values are treated as missing.
2. For motor roads lacking width, the script prefers observed local OSM medians for matching road class and lane count, then the corresponding lane-count median. The city layer supplies 1,412 missing lane counts. These are attribute matches only.
3. Where lanes are absent on service, residential, unclassified and track ways, one-way, driveway, drive-through and alley segments use the 4 m single-lane median. Others use the 8 m two-lane median. This assumption can overstate parking aisles, farm tracks and other narrow ways. Trail surface, highway class and deck-type medians fill the remaining gaps. A median is an estimate and does not certify a surveyed width.

## Vertical profile

The actual lengths and turns originate from the mapped ways. The widths, synthetic pavement tones, burial depths and surface offsets are reconstruction choices. The mapped walk edge provides a vertical curb face where a raised sidewalk abuts the road. Standalone curb paths, gutters, ramp tapers, individual stair risers and subsurface construction layers remain unverified. The curb material also colors exposed walk edges away from roads. It cannot serve as a curb inventory.

| Surface | Source segments | Median width | Top above terrain | Bottom below terrain | Total thickness |
| --- | ---: | ---: | ---: | ---: | ---: |
| Streets and vehicle access | 7,109 | 8.00 m | 0.065 m | 0.180 m | 0.245 m |
| Walks, sidewalks and pedestrian ways | 3,217 | 1.20 m | 0.145 m | 0.210 m | 0.355 m |
| Bicycle paths | 1,198 | 3.05 m | 0.095 m | 0.240 m | 0.335 m |
| Natural trails | 552 | 0.30 m | 0.050 m | 0.270 m | 0.320 m |

The deck edge at adjacent sidewalk and street surfaces differs by 80 mm. The algorithm simplifies centerlines by up to 0.13 m, buffers each by its selected half width, dissolves overlaps and prioritizes streets, walks, bicycle paths, then natural trails. A nominal 15 mm separation avoids coincident vertical surfaces between classes. Processing uses 512 m windows with margins, a 10 mm plan grid and a 1 mm coordinate grid for the terrain intersections. Tiny disconnected window fragments below 0.025 m² are dropped. Each deck is split along the terrain grid and its southwest-to-northeast diagonals, triangulated, joined across windows and closed with reversed lower faces and vertical sides.

## Verification and limits

The 32 m model contains 1,511,132 triangles in 3,044 connected solids. The 8 m version contains 4,317,752 triangles in 3,046 solids. In both models each edge has exactly one opposite partner, every triangle has positive area, and every connected solid has positive signed volume. At the centroids of all upward triangles the maximum error relative to the requested vertical offset on the matching terrain was below 0.42 mm. About 2.14 m of the 2,924 km total perimeter lies on processing-window boundaries.

All 12,076 segment midpoints intersect a saved deck at both resolutions. Of these, 10,849 meet their own surface class. The precedence rule at crossings and overlapping strips affects the others. This test does not establish continuous coverage along every segment or independent geographic accuracy.

Before overlap removal, 911 swept ways intersect 562 modelled footprints in plan, giving 1,044 way–building pairs. Of those, 672 involve service ways. The summed pairwise area is 35,461 m², including possible double counting. Aprons, entrances, covered areas, source-date mismatches and uncertain widths can all contribute. These are potential clashes. Removing every intersection would also cut mapped approaches and covered access, so the build retains the source layouts.
