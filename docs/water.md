# Water geometry

The water layer gives the mapped ponds, reservoirs, basins and lake three-dimensional surfaces, sidewalls and undersides. It uses the 172 water polygons from © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). [The source ledger](../SOURCES.md) covers the Arkansas GIS Office 2023 ADOP imagery, the state elevation model, USGS 3DEP, and the Microsoft, OSM and Arkansas building polygons used as exclusions.

## Rebuild

Run `python scripts/water.py` from the project root in the Python environment after [OSM extraction](roads.md), [footprint reconciliation](buildings.md), [terrain preparation](elevation.md) and [orthophoto assembly](ortho.md). It writes `derived/water.npz` for the 32 m grid, `derived/water8.npz` for the 8 m grid, and a [geometry report](../reports/water.json). Both files use the local east, north and up coordinates of the Blender model.

## Method

1. Dissolve overlapping source polygons. Their unique area is 608,818.71 m². Remove areas covered by 11 intersecting building footprints, with 1 cm of wall clearance. This allows the Crystal Bridges spans to retain their existing closed foundations in the model. Round plan coordinates to a 2 mm grid to avoid submillimetric bevels when writing single-precision vertices.
2. Sample RGB values from the state orthophotography within each resulting area. Use a 1 m inward buffer where possible to reduce shoreline contamination. Sort by median-color luminance and form six material groups with representative median colors. Keep the 19 intermittent basin records in a separate group. The seasonal appearance of these basins may change. The dark edge material uses the fifth percentile of the non-intermittent samples.
3. Clip the polygons to each ground triangle and apply constrained Delaunay triangulation. Sample the same terrain surface at every resulting vertex. Generate an upper surface 25 mm above terrain, an underside 100 mm below terrain, and sidewalls at exterior boundaries and holes. The 125 mm thickness is a visualization choice to keep the surface in contact with the ground and below the other raised decks. The polygons follow local terrain slopes. **No measured lakebed or hydrological depth is available.** Signed volumes refer only to the rendered geometry.

## Checks

All 172 source areas overlap the result. Union and clipping produced 177 separate solids covering 605,511.17 m². The shortest oriented plan width was 0.818 m. Each solid passed checks for positive extents, watertightness, winding, minimum face area, positive signed volume, expected Euler characteristic and agreement between footprint area and volume divided by thickness. The saved arrays were decoded and compared with the generated geometry.

| Terrain spacing | Triangles | Surface probes | Minimum clearance | Maximum clearance |
|---|---:|---:|---:|---:|
| 32 m | 27,236 | 50,666 | 24.966 mm | 25.025 mm |
| 8 m | 95,884 | 232,554 | 24.969 mm | 25.044 mm |

The probes test vertices, edge midpoints and centroids on every upper triangle against the terrain. A mapped bridge or path may pass over the water surface. The checks do not establish bridge clearance, channel depth, instantaneous water level or navigability.
