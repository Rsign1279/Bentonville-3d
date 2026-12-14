# Bentonville High School · J Street campus

[Generator](../scripts/landmark4/bhs.py) · [Campus GLB](../realtime/campuses/bhs.glb) · [Cameras and geometry report](../reports/campuses.json) · [Data sources](../SOURCES.md) · [Credits](../CREDITS.md)

## Alignment with the city

The exterior layer sits over the original school shells in the same local metre frame. The origin is (391000, 4025000) in NAD83 / UTM zone 15N with the project elevation offset of 350 m. The campus keeps the original building identifiers. Its doors and interior are managed by the existing sandbox.

| Footprint | Plan area | 2015 LiDAR cells | 75th percentile height | Straight facade runs checked |
|---|---:|---:|---:|---:|
| [Main building](https://www.openstreetmap.org/way/952075842) | 22,329.26 m² | 353 | 11.24 m | 24 |
| [North building](https://www.openstreetmap.org/way/952075843) | 8,703.72 m² | 173 | 13.46 m | 13 |

Each of the 74 endpoints of these runs is within 0.5 mm of its corresponding exterior ring in the project database. This checks transcription of the controls used to build the model. Independent survey accuracy remains unknown. Trim and glass project out from those control lines. The [existing roof study](../reports/landmark_roofs.csv) and the city's elevation mesh inform varying parapet and equipment heights. A scan that predates the pictures cannot resolve later changes.

The lot layout and roof details use the project's [2023 state orthophoto](ortho.md), [2025 USDA NAIP mosaic](refreshed_imagery.md) and mapped drives. The western field follows [the mapped pitch](https://www.openstreetmap.org/way/493804031), with transverse markings every 4.572 m. The 1,107 modelled parking bays are an approximate division of the visible rows, unsuitable as a count of today's spaces. Parked cars, accessible markings, fixtures and the original geometric cat emblem are illustrative.

## Visual review

- **Aerial, reference 5.** The near-vertical view shows the field, angled northern building, two parking courts and main building. The original building outlines and roof surfaces remain intact. The central lawn reads in the aerial layer, but the north shell has no independently surveyed courtyard opening. Trees, occupied spaces, mechanical units and the irregularities of the original roof surface differ from the reference.
- **Street view, reference 6.** The model places the photographed elevation on the west face of the north building. Its exact location and camera pose are inferred. The projecting ivory lettering, green glazing, darker brick courses, tan sills, gate and red curb follow the visible composition. The upper panel continues farther than in the picture to cover the existing shell. The comparison led to revisions to the left windows, gate emblem, lettering, paving and parking alignment. Lighting and reflections remain renderer dependent.

Both references served only as visual guides. The artwork, lettering geometry and procedural materials require no embedded user photographs. Existing OpenStreetMap data © OpenStreetMap contributors, [ODbL 1.0](https://www.openstreetmap.org/copyright).

## Mesh checks

The [project topology check](../scripts/realtime_check.py) passed for all 25 material batches at each terrain pitch, 8 m and 32 m. Both runs had 4,478 closed components and 67,604 triangles. The test checks orientation, closure and positive component volumes. It cannot establish that every overlapping trim element is free of visual artifacts.

After the source data rebuild, run from the repository root.

```sh
PYTHONPATH=scripts python - <<'PY'
import geopandas as gp
from shapely import Point
from shapely.affinity import translate
from landmark4 import bhs
from landmark4.form import Model
from realtime_check import topology

buildings = gp.read_parquet('derived/modeled.parquet').set_index('identifier')
front = ((1724.563, -1322.476), (1722.573, -1396.341))
for key, rows in [('w952075842', bhs.WINGS[:24]), ('w952075843', bhs.WINGS[24:] + [front])]:
    ring = translate(buildings.loc[key].geometry, -391000, -4025000).exterior
    distances = [Point(t).distance(ring) for p, q, *rest in rows for t in (p, q)]
    print(key, len(distances), max(distances))
    assert max(distances) < 0.0005
for pitch in (8, 32):
    m = Model(pitch)
    bhs.build(m)
    count = sum(topology(v, f) for _, v, f in m.batches())
    tris = sum(len(f) for _, v, f in m.batches())
    print(pitch, count, tris, len(m.materials))
    assert count == 4478 and tris == 67604 and len(m.materials) == 25
PY
```
