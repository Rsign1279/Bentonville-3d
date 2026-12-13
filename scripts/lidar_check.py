"""Compare per-cell class-2 returns with the DEM and both terrain lattices."""
import hashlib
import json
from pathlib import Path

import laspy
import numpy as np
import rasterio as rio
from rasterio.windows import Window
from scipy.ndimage import map_coordinates

from ground import ground

PITCH = 25
SIDE = 1000 // PITCH


def sample(path, x, y):
    # Choose the nearest eligible return to each cell's centre, irrespective of z.
    best = np.full(SIDE * SIDE, np.inf)
    points = np.full((SIDE*SIDE, 3), np.nan)
    with laspy.open(path, laz_backend=laspy.LazBackend.Lazrs) as source:
        for part in source.chunk_iterator(500000):
            mask = (part.classification == 2) & (part.withheld == 0)
            if not mask.any():
                continue
            xy = np.column_stack([part.x[mask], part.y[mask]])
            z = np.asarray(part.z[mask])
            cell = np.floor((xy-[x, y])/PITCH).astype(int)
            assert cell.min() >= 0 and cell.max() < SIDE
            idx = cell[:,0] + cell[:,1]*SIDE
            offset = xy - [x, y] - (cell+.5)*PITCH
            dist = (offset**2).sum(axis=1)
            nearest = np.full_like(best, np.inf)
            np.minimum.at(nearest, idx, dist)
            take = (dist < best[idx]) & (dist == nearest[idx])
            chosen, first = np.unique(idx[take], return_index=True)
            best[chosen] = nearest[chosen]
            points[chosen, :2] = xy[take][first]
            points[chosen, 2] = z[take][first]
    return points[np.isfinite(best)]


def stats(residual):
    value = np.abs(residual)
    return dict(n=len(value), median_bias_m=float(np.median(residual)),
                rmse_m=float(np.sqrt(np.mean(value**2))),
                median_absolute_m=float(np.median(value)),
                p95_absolute_m=float(np.quantile(value, .95)),
                max_absolute_m=float(np.max(value)),
                over_2m=int((value>2).sum()))


def run():
    tiles = json.loads(Path('reports/dsm.json').read_text())['tiles']
    errors = []
    summary = dict(spacing_m=PITCH, tiles={})
    with rio.open('derived/dem.tif') as dem:
        for name, data in tiles.items():
            if data['year'] != 2025:
                continue
            path = Path('raw/lidar')/(name+'.laz')
            assert hashlib.sha256(path.read_bytes()).hexdigest() == data['sha256']
            x, y = map(int, name.split('_'))
            e, n, z = sample(path, x, y).T
            summary['tiles'][name] = len(z)
            raster = dem.read(1, window=Window(x-int(dem.bounds.left)-1,
                                               int(dem.bounds.top)-y-1001, 1002, 1002))
            surface = map_coordinates(raster, [y+1000.5-n, e-x+.5], order=1)
            errors.append(np.column_stack([surface-z, ground(e,n,8)-z, ground(e,n,32)-z]))
    residuals = np.concatenate(errors)
    assert np.isfinite(residuals).all()
    for label, values in zip(('dem_1m', 'terrain_8m', 'terrain_32m'), residuals.T):
        summary[label] = stats(values)
    output = json.dumps(summary, indent=2) + '\n'
    print(output)
    Path('reports/lidar_ground.json').write_text(output)


if __name__ == '__main__':
    run()
