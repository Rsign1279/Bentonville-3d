# Community Center · Entrance and pond

The [architectural additions](../scripts/landmark4/bcc.py) use the [measured roof frame](bcc.md) and [mapped grounds](bcc_site.md) of building 17339. Local axes turn 1.98° clockwise from UTM zone 15N at 390000 E, 4021300 N. The existing shell, entrance, site inventory and parking remain in place. The added solids wrap that shell.

* **Photo 3** informed the brick courses, pale trim, patinated fascia, glazing, four pier and beam supports, lanterns, benches, raised beds and painted curbs. The canopy keeps its surveyed 12.36% pitch. The existing glazed enclosure projects farther under it than the recess visible in the photo. The entrance still uses the previous threshold.
* **Photo 4** informed the brick and tan elevations, paired banks of pool windows, walkway, stairs, red flume and fountain. The flume follows airborne observations. Its supports, enclosure, window rhythm and hidden portions are estimates. The fountain is a static spray model at the aerator visible in the aerial imagery. The pond camera was shifted to see the flume between existing mature trees.
* Both photos were visual references only. The renderer uses original [procedural finishes](../scripts/landmark4/finish.py). [Source records](../SOURCES.md) cover the inherited public-domain USGS 3DEP and USDA NAIP data, Arkansas GIS Office ADOP orthophotography, municipal inventory and OpenStreetMap contributors. Corresponding dates and licenses appear in the linked site notes.

## Flume fit

The centerline passes through 20 hand-fitted control points with 96 cross sections and a modeled radius of 0.519 m. Its length is 30.99 m. The exposed part of the flume occupies a small volume along the north wall. A box extending from −20.6 to −9 m east, 58.76 to 65.8 m north in the rotated frame and 394.4 to 399.55 m in absolute elevation captured 221 returns from the 2 January 2025 USGS cloud. Against all returns in that box, the absolute radial residual to the nearest centerline segment had a median of 0.101 m and a 90th percentile of 0.379 m. The largest was 3.422 m. The box includes returns from other objects. These are fitting residuals and do not establish independent survey accuracy.

To reproduce after caching the [two LiDAR tiles](bcc.md) and preparing the terrain, run from the repository root in the build environment.

```sh
PYTHONPATH=scripts python - <<'PY'
import numpy as np
from bcc import R, cloud
from landmark4 import bcc
from landmark4.form import Model
from realtime_check import topology

for pitch in (8, 32):
    m = Model(pitch)
    bcc.build(m)
    solid_count = sum(topology(v, f) for _, v, f in m.batches())
    assert solid_count == 3283
    assert sum(len(f) for _, _, f in m.batches()) == 63636
    assert len(m.materials) == 25

p = cloud()
x, y, z = p.T
p = p[(x >= -20.6) & (x <= -9) & (y >= 58.76) & (y <= 65.8)
      & (z >= 394.4) & (z <= 399.55)]
path = m.parts['BCC flume'][0][0].reshape(-1, 16, 3).mean(axis=1)
path[:, :2] = (path[:, :2] + [1000, 3700]) @ R
path[:, 2] += 350
axis = np.diff(path, axis=0)
delta = p[:, None] - path[:-1]
u = np.einsum('pij,ij->pi', delta, axis) / (axis**2).sum(axis=1)
distance = np.linalg.norm(delta - u.clip(0, 1)[..., None] * axis, axis=2)
residual = abs(distance.min(axis=1) - .519)
print(len(p), np.linalg.norm(axis, axis=1).sum(), np.quantile(residual, [.5, .9, 1]))
assert len(p) == 221 and np.quantile(residual, .9) < .4
PY
```

The 8 m master terrain and 32 m real-time terrain each passed directed-edge, volume and extent checks for all 3,283 new solids. The 63,636 triangles use 25 material batches. Joined details intentionally intersect at their attachment points. The checks apply to the added geometry and do not certify all inter-object clearances or exact color matching under different light.
