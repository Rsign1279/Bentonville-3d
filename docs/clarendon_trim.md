# Clarendon Heights exterior finishes

The residential trim layer adds relief to the [72 measured envelopes](clarendon.md). Every finish is an **illustrative surface pattern**. Panel locations, sizes, colors, trim profiles and repetitions do not establish the positions of private windows, doors, rooms or floor levels. No buildings, wall openings or interiors are added. The same limitation applies to the measured construction frame on lot 37.

## Placement

Each strip follows a vertical wall in the corresponding saved building mesh. The top course follows the changing roof elevation at each measured edge. Floor-level trim follows the terrain lattice. Light casings, sills, rails and blue-gray panels repeat where the wall has enough uninterrupted width and height. The master adds a dark reveal, a raised header and a contrasting drip edge.

A wider, paneled finish suggests a garage on 65 homes. Its placement uses the [driveway traces](clarendon_roads.md) from the July 2025 USDA NAIP orthophoto. The script projects each same-lot trace onto candidate walls. It requires an outward-facing driveway with at least 8 m of projected depth and a near edge within 2.4 m of the wall plane. At least 3 m of panel width and 1.95 m of height must fit. The remaining seven homes receive no such finish. The report lists lot numbers, panel widths and signed nearest driveway distances. No new source data is used. See [imagery credits and terms](refreshed_imagery.md) and [data sources](../SOURCES.md).

## Rebuild and check

After creating the building meshes and terrain lattices, run these from the project root in the project Python environment.

```bash
python scripts/clarendon_trim.py
python scripts/clarendon_trim.py --check
```

The builder reads the shared driveway coordinates from `scripts/clarendon_roads.py`. It writes `derived/clarendon_trim.npz` for the 32 m terrain, `derived/clarendon_trim8.npz` for the 8 m terrain and the [finish report](../reports/clarendon_trim.json). The separate check reads the saved meshes, verifies oriented edges, positive volumes and three positive dimensions, then intersects a segment through the thickness of each piece with the actual wall triangles' vertical profile.

| Version | Closed pieces | Triangles | Pieces intersecting a wall | Minimum inset |
| --- | ---: | ---: | ---: | ---: |
| Real time | 14,829 | 177,948 | 14,829 | 21.4 mm |
| Master | 30,411 | 364,932 | 30,411 | 20.4 mm |

A separate plan intersection check against the 72 roof outlines found exactly one host house for every component. No piece intersects a neighboring house. An isolated rebuild reproduced both mesh archives and the report byte for byte.

Pieces intentionally overlap the wall and may layer over one another. Each component is closed individually. A packing test with the project glTF writer produced two batches and 2,491,272 bytes of position and index data for real time.
