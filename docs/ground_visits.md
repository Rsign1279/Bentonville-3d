# Ground visits at footprints with unknown heights

[Ground visits](../reports/ground_visits.json) let the sandbox place a visitor within a mapped footprint when a roof height cannot be supported. A visit supplies only a plan boundary and a starting point. It establishes neither a measured floor level nor an actual doorway, interior layout, roof, wall or permission to access the real property.

Run `python scripts/ground_visits.py` from the project Python environment after refreshing the modeled inventory, infill, Clarendon, community center and remaining guide layer. The exporter compares [the fused inventory](buildings.md) with `coverage.complete_model()`. It verifies the order and exterior coordinates against `derived/remaining.npz`. Regenerate both the visit data and the sandbox after changing measured coverage.

Each record in `sites` has a source `id`, closed `rings` with the outer boundary first and any holes following, a `start` coordinate and `area` in square metres. The exporter subtracts overlapping modeled footprints and keeps the largest connected polygon. The area comes from that polygon before coordinate rounding. The point approximates the center of the largest inscribed circle to a 25 mm search tolerance. Each coordinate pair is east minus 391,000 and 4,025,000 minus north in NAD83 / UTM zone 15N metres, rounded to 1 mm. Numerical precision does not imply survey accuracy.

## Visiting a location

Use **B** or the building icon in the sandbox. Select **Walk nearest footprint without a roof** or type a model number between 17,412 and 19,366. A gold line and north-up plan indicate the walkable boundary. **See from above** moves the camera over the site. Select the ground in a mapped footprint to see its two spans and the unknown height label.

## Current results

The export includes 1,954 unresolved buildings and the separately mapped Crystal Bridges north wing. The 1,955 start points have a minimum clearance of 0.6184 m. After subtracting 619.755 m² of overlap from 28 sites the summed ground visit area is 964,347.561 m². Three interior rings are retained. Source features can overlap one another.

## Phase 15 snapshot

All counts below are as of phase 15. Later acquisitions can move footprints from this list into the measured model.

* 2,206 unresolved buildings and the separate 5,030.671 m² Crystal Bridges northern addition, `r8240824-north`, give 2,207 sites with three holes. The addition uses the same mapped footprint and acquisition cutoff as the main museum model.
* Subtracting 619.755 m² of overlap on 28 sites leaves 1,055,561.182 m² of visit areas. This sum can include overlap between unresolved features.
* JSON round-trip checks verified all starts strictly inside their polygons and outside all modeled plans. Minimum start clearance was 0.6184 m. No resolved intersection remained after a 1 mm inset of each rounded boundary.
* A separate JavaScript crossing test found 2,207 unique valid starts and zero consecutive duplicate vertices. The largest difference between rounded-coordinate area and the exported area was under 0.187 m².

The [source ledger](../SOURCES.md) and [building inventory](buildings.md) describe the OpenStreetMap, Microsoft and Arkansas GIS Office inputs and licenses. © OpenStreetMap contributors, ODbL 1.0. Preserve upstream credits and database terms when redistributing the derived plans.
