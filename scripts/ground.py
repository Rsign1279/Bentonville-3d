"""Bilinear DEM samples at grid nodes, linear interpolant inside emitted faces."""
from functools import lru_cache
from pathlib import Path

import numpy as np
import rasterio


@lru_cache(None)
def lattice(pitch):
    name = Path(f'derived/lattice{pitch}.npz')
    path = Path('derived/dem.tif')
    if not name.exists() or name.stat().st_mtime < path.stat().st_mtime:
        with rasterio.open(path) as dem:
            assert dem.crs.to_epsg() == 26915 and dem.res == (1, 1)
            x0, y0, x1, y1 = map(int, dem.bounds)
            x = np.arange((x0 // pitch + 1) * pitch, x1, pitch)
            y = np.arange((y0 // pitch + 1) * pitch, y1, pitch)
            z = np.empty((len(y),len(x)), 'f')
            for i in range(0,len(y),64):
                strip = y[i:i+64]
                d = dem.read(1,window=((y1-strip[-1]-1,y1-strip[0]+1),(0,dem.width)))
                ix = x-x0
                iy = (strip[-1]-strip)[:,None]
                z[i:i+64] = (d[iy,ix]+d[iy,ix-1]+d[iy+1,ix]+d[iy+1,ix-1])*.25
        assert np.isfinite(z).all() and z.min()>150 and z.max()<650
        np.savez(name, z=z, x=x[0], y=y[0])
    with np.load(name) as a:
        return a['z'], int(a['x']), int(a['y'])


def ground(x,y,pitch=8):
    z,x0,y0 = lattice(pitch)
    u,v = np.broadcast_arrays((np.asarray(x)-x0)/pitch, (np.asarray(y)-y0)/pitch)
    i,j = np.floor(u).astype(int), np.floor(v).astype(int)
    if np.any((i<0)|(j<0)|(i+1>=z.shape[1])|(j+1>=z.shape[0])):
        raise ValueError('sample outside DEM lattice')
    u,v=u-i,v-j
    return (1-np.maximum(u,v))*z[j,i]+np.minimum(u,v)*z[j+1,i+1]+np.maximum(u-v,0)*z[j,i+1]+np.maximum(v-u,0)*z[j+1,i]


if __name__=='__main__':
    for p in (8,24):
        print(p, lattice(p)[0].shape, ground(391000,4025000,p))
