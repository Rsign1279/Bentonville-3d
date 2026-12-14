# Crystal Bridges from the north

[Model generator](../scripts/landmark4/crystal.py) · [Real-time detail](../realtime/campuses/crystal.glb) · [Campus report](../reports/campuses.json) · [Source licenses](../SOURCES.md)

## Aerial views

The two supplied views show different construction stages. Both cameras use the campus with the [2026 north expansion](changes.md). The older daylight view consequently includes parts of the new galleries along the lower edge. The photographs informed the visual design and camera estimates only. All added surface treatments are original and procedural.

| View | Comparison with the supplied aerial |
|---|---|
| `crystal_dusk` | Looking south, the new curved glazed span crosses the foreground. The parallel clerestories lie to the left, the bowed copper roof to the right and two earlier bridges recede up the ravine. The lanterns and glass warm up in low light. The simulated canopy has larger, less varied masses than the photo. |
| `crystal_day` | Looking southwest, the older lens-shaped bridge crosses the lower portion of the frame. The opposite bank has a recessed lightwell. The curving entrance, pair of east galleries, glass tower and Great Hall are visible beyond the water. The older image has more uninterrupted woods in the foreground. |

The positions and vertical fields of view were fitted to visually identified roof endpoints in a 3:2 frame. They are estimates. Wider windows show additional scene at the edges.

## Map controls and uncertainty

- The source plan combines the project's 2025 NAIP layer, older state aerial coverage and [OpenStreetMap relation 8240824](https://www.openstreetmap.org/relation/8240824). The plan of the upper galleries follows the mapped building perimeter where the elevated roof edges appear displaced in the aerial. The [earlier roof survey](../reports/landmark_roofs.csv) provides height context for the old campus. The older north span has only 23 samples and the south span has 12. Their peaks and the heights of the new galleries are approximate.
- The model follows the mapped walks around the court and the Museum Way approach. Ground contact uses the active terrain grid. New lobes of foliage share the coordinates of existing forest instances. Individual seams, stones, shrubs, luminaires, piers and glazing bays are visual estimates.
- The two original spans retain the city's continuous foundation geometry with a dark recessed apron below the gallery. The newer northern span exposes individual piers. The model does not establish a navigable channel under every bridge. Pond edges and shading vary with ground resolution and renderer. The gallery interior, entrance and navigation data remain separate from the exterior detail.

## Reproduce the plan comparison

The projected upper envelope of the north extension covers **98.16%** of the source plan in the comparison window. Intersection over union is **92.99%**. The mapped area measures 5,030.65 m², the modeled envelope 5,218.08 m² and their intersection 4,938.25 m². The envelopes differ at projecting roofs, end supports and setbacks. This measures agreement with a model input and cannot verify independent survey accuracy.

Run from the project root after building the source data. The window begins at the existing historic survey cutoff in local meters. A 16.5 m local elevation cutoff excludes paving and low garden elements.

```sh
PYTHONPATH=scripts python - <<'PY'
import geopandas as gd
import shapely as sh
from shapely.affinity import translate
from landmark4.form import Model
from landmark4 import crystal

window = sh.box(990, 2118, 1120, 2230)
source = gd.read_parquet("derived/osmbuildings.parquet").set_index("osm_id")
plan = translate(source.loc["r8240824"].geometry, -391000, -4025000).intersection(window)
m = Model(32)
crystal.build(m)
surfaces = {"Gallery concrete", "Ozark limestone", "Weathered copper",
            "Patinated ribs", "Rolled flashing", "Ballast", "Copper standing seam"}
parts = []
for material, vertices, faces in m.batches():
    if material in surfaces:
        a = vertices[faces]
        a = a[(a[:, :, 2].min(1) > 16.5) & (a[:, :, 1].max(1) > 2118)]
        p = sh.polygons(a[:, :, :2])
        parts.extend(p[sh.area(p) > 1e-7])
roof = sh.union_all(parts, grid_size=.001).intersection(window)
shared = roof.intersection(plan).area
coverage, iou = shared / plan.area, shared / plan.union(roof).area
print(plan.area, roof.area, shared, coverage, iou)
assert coverage > .98 and iou > .92
PY
```
