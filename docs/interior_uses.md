# Selecting interior themes

An interior theme describes the type of activity shown when a visitor enters a 3D building. The room arrangements, belongings and people are original illustrations. No private floor plans, resident names or street addresses are included in the [theme register](../reports/interior_uses.json). The register does not verify occupancy, tenancy, hours of operation or access.

## How the map was matched

The [extractor](../sandbox/shells.mjs) opens the exterior GLB using the same building entry code as the sandbox. The [classifier](../scripts/interior_uses.py) projects every indoor starting point back to NAD83 / UTM zone 15N using east = 391,000 + X and north = 4,025,000 − Z. Each of the 17,411 city points lies inside exactly one modeled footprint. Every city footprint was matched once. The largest difference between projected GLB plan area and footprint area was 0.0243%. Both come from the same source model, so this measures consistent ID assignment only.

[West High](west.md) in Centerton is stored separately as building 17,412. Its shell is checked against the additional terrain patch, mapped school footprint and saved building area. The [ground visits](ground_visits.md) without modeled heights stay outdoors.

## Evidence

Both `kinds` and `basis` in the register use index `building ID − 1`. The names and featured venue entries use the one-based number from the building finder. Each basis code identifies the strongest applicable evidence chosen by the classifier.

| Code | Buildings | Basis |
|---|---:|---|
| V | 29 | Reviewed public venue, campus or display focus |
| C | 72 | [Clarendon Heights](clarendon.md) residential lots |
| T | 207 | Use-specific OpenStreetMap tags on the building |
| B | 3,618 | OpenStreetMap building type |
| P | 77 | Activity point inside the footprint, excluding ties |
| A | 65 | Specific mapped activity area containing the indoor start |
| Z | 7,829 | Broader land use near that point |
| U | 5,515 | Unclassified shells with a size-based illustrative theme |

Reviewed venues and residential survey evidence take precedence. Explicit residential building types remain residential even if a business is mapped there. A contained café or shop point can refine a broad commercial classification. Land-use estimates exclude buildings under 45 m², standalone roofs, ruins and buildings marked under construction. Where land-use polygons overlap, a specific activity takes priority, then the smaller area. Land use can misidentify an outbuilding or mixed-use space. The [room program](../sandbox/studio/catalog.js) selects demonstration rooms for the theme. A small footprint can require a compact substitute.

The featured sites include the [Bentonville High School main building](https://www.openstreetmap.org/way/952075842), [West High School building](https://www.openstreetmap.org/way/651787776), [Community Center](https://www.openstreetmap.org/way/751973534), [Scott Family Amazeum](https://www.openstreetmap.org/way/533182186), [public library](https://www.openstreetmap.org/way/424950621), [Walmart Museum](https://www.openstreetmap.org/way/211198877) and [Crystal Bridges](https://www.openstreetmap.org/relation/8240824). The [VBT Fieldhouse](https://www.openstreetmap.org/way/866141116) contains a mapped restaurant, so its visitor experience uses a café. The [SW I Street hangar](https://www.openstreetmap.org/way/1565385888), [Onyx Coffee at Bud’s Preserve](https://www.openstreetmap.org/way/1419319373) and [mixed-use parking garage](https://www.openstreetmap.org/way/1335273981) correspond to buildings in the [dated site register](changes.md).

## Rebuild and verification

The following uses the [cached GIS build](rebuild.md), including the modeled inventory, 3D terrain and streets, OSM building, point and land-use layers, [Clarendon](clarendon.md) and [Community Center](bcc.md) meshes and npm dependencies in the sandbox directory. Run from the project root.

```sh
mkdir -p .tmp/p2
node sandbox/shells.mjs
.venv/bin/python scripts/interior_uses.py
.venv/bin/python scripts/interior_uses.py --replay
node sandbox/fit_interiors.mjs --check
.venv/bin/python scripts/verify_layouts.py
```

On a checkout without GIS caches, run `python3 scripts/interior_uses.py --check` to verify the saved register, the GLB digest and featured assignments. The independent [rectangle audit](../scripts/verify_layouts.py) needs only the locally extracted shells, validation dependencies and tracked files. It rebuilds full polygons including courtyards, checks every rotated room against its building and original edges, then checks every pair of rooms in that building for contact or overlap. Padding includes 30 mm outside each wall face, even on reduced plans. The 202,868 GLB roof edges preserve nine courtyard holes. Two Community Center wings meet along a submillimetre seam, so the audit checks the original edges in addition to the combined polygon. The audit is horizontal. Room heights, measured roof elevations and architectural ceiling clearances are separate quantities.

## Room export checks

Run `python scripts/verify_interiors.py` with the project requirements installed. The [saved audit](../reports/interior_audit.json) summarizes the exported rooms. When intentionally regenerating the assets, use `--report` after export to update the saved results. The [verifier](../scripts/verify_interiors.py) validates glTF structure, camera pose and clearance from collision rectangles, scale, the six enclosure surfaces, accessors, colors, image references, vertex normals, triangle orientation, closed edges, positive signed volumes and an independent mesh load. It checks each component separately using the stored triangle ranges. UV seams are rejoined within each part at up to two micrometres. No vertices are joined across separate objects. Measurements use metres, square metres and cubic metres.

The [catalog](../reports/interior_models.json) gives submitted triangles and draw calls for each entry camera. The audit counts every stored triangle, including parts outside the initial camera view. These checks certify the exported room studies. They do not prove that every possible arrangement avoids intersections or that private spaces look like the illustrations.

## Attribution

© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), via [Geofabrik Arkansas](https://download.geofabrik.de/north-america/us/arkansas.html), replication of December 12, 2026. The theme register uses derived classifications with the same attribution and share-alike obligations. No raw extract is distributed. [Building sources](buildings.md) and [the project source ledger](../SOURCES.md) document the footprint, municipal and elevation layers used for matching. The National Structure Inventory is excluded.
