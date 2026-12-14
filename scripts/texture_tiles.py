"""Reproject the aerial mosaic into master UV tiles and GIS roughness masks."""
import json
import hashlib
from pathlib import Path
import re

import geopandas as gpd
import numpy as np
from PIL import Image
import rasterio as rio
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.windows import from_bounds
import shapely as sh

TILE=1024
OUT=Path('master/tiles')


def metres(value):
    text=str(value).lower().strip()
    m=re.fullmatch(r"([0-9.]+) *(m|ft|feet|')?",text)
    if not m:return 0
    width=float(m[1])*(.3048 if m[2] not in {None,'m'} else 1)
    return width if .25<width<60 else 0


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    routes=gpd.read_parquet('derived/roads.parquet')
    water=gpd.read_parquet('derived/water.parquet')
    routes=routes[~routes.highway.isin(['construction','proposed','corridor'])&
                  routes.tunnel.fillna('no').eq('no')].copy()
    widths=routes.width.map(metres)
    regions=list(routes.geometry[widths>0].buffer(widths[widths>0]*.5))
    n=len(regions)
    regions.extend(water.geometry)
    index=sh.STRtree(regions)
    tiles=np.load('derived/ground8.npz')['tiles']
    sites=json.loads(Path('derived/landmarks.json').read_text())
    print('Tagged width polygons',n,'water',len(regions)-n,flush=True)
    with rio.Env(GDAL_CACHEMAX=128*1024**2), rio.open('derived/naip_2025.tif') as ortho:
        assert ortho.crs.to_epsg()==26915 and all(abs(s-.60)<.001 for s in ortho.res)
        manifest={}
        for k,(x,y) in enumerate(tiles):
            bb=sh.box(x,y,x+TILE,y+TILE)
            basename=f'{x}_{y}'
            path=OUT/(basename+'.jpg')
            rough=OUT/(basename+'_r.png')
            detail=any(bb.distance(sh.Point(s['x'],s['y']))<180 for s in sites[:12])
            size=3200 if detail else 2048
            w=from_bounds(*bb.bounds,ortho.transform)
            a=ortho.read(window=w,out_shape=(3,size,size),boundless=True,
                         resampling=rio.enums.Resampling.bilinear)
            assert a.std()>1 and (a.max(axis=0)<4).mean()<.05
            Image.fromarray(a.transpose(1,2,0)).save(path,quality=91 if detail else 86,subsampling=0 if detail else 2)
            manifest[path.name]=hashlib.sha256(path.read_bytes()).hexdigest()
            if not rough.exists():
                pairs=[(regions[t], 165 if t<n else 32) for t in sorted(index.query(bb))]
                z=rasterize(pairs,out_shape=(TILE,TILE),fill=211,dtype='uint8',
                            transform=from_origin(x,y+TILE,1,1)) if pairs else np.full((TILE,TILE),211,'B')
                Image.fromarray(z).save(rough)
            if k%10==0: print('tiles',k+1,len(tiles),flush=True)
    for x,y in tiles:
        for suffix in ('.jpg','_r.png'):
            with Image.open(OUT/f'{x}_{y}{suffix}') as a:
                a.load()
                assert a.width==a.height and a.width>=1024
    primary=json.loads(Path('derived/naip_2025.json').read_text())
    assert len(manifest)==primary['city']['tiles']
    result=dict(source='USDA FPAC-BC GEO NAIP 2025',selected=primary['primary_names'],
                requests=primary['city']['windows'],tiles=manifest)
    Path('reports/imagery2025.json').write_text(json.dumps(result,indent=2)+'\n')
    print('All master rasters decoded',len(manifest))

if __name__=='__main__':
    main()
