"""USGS 3DEP backdrop. Sample on a 320 m lattice and recess under the surveyed meshes."""
from pathlib import Path
from hashlib import sha256
import argparse, json
import requests
import numpy as np
import rasterio
from scipy.ndimage import minimum_filter, distance_transform_edt

URL=('https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage?'
     'bbox=358920,3992920,423080,4057080&bboxSR=26915&imageSR=26915&size=401,401&format=tiff'
     '&pixelType=F32&interpolation=RSP_BilinearInterpolation&f=image')
source=Path('raw/ozarks/relief.tif')
output=Path('reports/ridge.bin')
meta=Path('reports/ridge.json')

def build(offline):
    if not source.exists():
        if offline:raise FileNotFoundError(source)
        source.parent.mkdir(exist_ok=True,parents=True)
        response=requests.get(URL,timeout=80)
        response.raise_for_status()
        assert len(response.content)<2_000_000 and response.content[:2] in (b'II',b'MM')
        source.write_bytes(response.content)
    with rasterio.open(source) as ds:
        assert ds.crs.to_epsg()==26915 and ds.res==(160,160) and ds.shape==(401,401)
        assert ds.xy(200,200)==(391000.,4025000.)
        h=ds.read(1)[::2,::2]-350
        assert np.isfinite(h).all() and h.min()>-200 and h.max()<300
    rim=np.full_like(h,np.inf)
    for grid in ('ground32','west_ground'):
        with np.load(f'derived/{grid}.npz') as data:
            v=data['v']
            v=v[:int(data['nv'])] if 'nv' in data else v[v[:,2]>-64]
        i,j=np.rint(v[:,:2]/320).astype(int).T
        np.minimum.at(rim,(100-j,100+i),v[:,2])
    # Entirely behind existing relief, fading back to 3DEP height off site.
    mask=np.isfinite(rim)
    low=minimum_filter(rim,size=3)
    distance=distance_transform_edt(~mask)
    fade=np.clip(2.-distance,0,1)
    h2=np.minimum(h,np.where(np.isfinite(low),low-5,h))
    z=(1-fade)*h+fade*h2
    raw=np.rint(z*10).astype('<i2').tobytes()
    output.write_bytes(raw)
    meta.write_text(json.dumps(dict(url=URL,source=sha256(source.read_bytes()).hexdigest(),
        sha256=sha256(raw).hexdigest(),spacing_m=320,samples=201**2,origin=[391000,4025000,350],
        original_min_m=float(h.min()+350),original_max_m=float(h.max()+350),
        recessed=int(np.count_nonzero(h2<h))),indent=2)+'\n')

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--offline',action='store_true')
    cli.add_argument('--check',action='store_true')
    a=cli.parse_args()
    if not __debug__:raise ValueError('Enable assertions')
    if not a.check:build(a.offline)
    data=json.loads(meta.read_text())
    assert data['url']==URL and data['sha256']==sha256(output.read_bytes()).hexdigest()
    z=np.frombuffer(output.read_bytes(),'<i2')
    assert z.size==40401 and z.min()>-2000 and z.max()<3000
    assert 100<data['recessed']<4500
    print('RIDGE PASS',len(z),'samples,',data['recessed'],'underlap adjustments')
