"""Record input extents, counts and coordinate reference systems."""
from pathlib import Path
import json
import geopandas as gpd
import rasterio as rio
from limits import limits

def audit():
    city=limits()
    stats={}
    for n in 'roads trails trees centerlines landuse water woods pois osmbuildings parts ms agio'.split():
        d=gpd.read_parquet('derived/'+n+'.parquet')
        assert len(d) and d.crs.to_epsg()==26915 and not d.is_empty.any()
        stats[n]=dict(count=len(d), invalid=int((~d.is_valid).sum()))
    for n in ['dem','ortho','chm']:
        with rio.open('derived/'+n+'.tif') as d:
            assert d.crs.to_epsg()==26915
            stats[n]=dict(bounds=list(d.bounds),size=[d.width,d.height],resolution=d.res)
    ortho=json.loads(Path('derived/ortho.json').read_text())
    assert ortho['missing_m2']==0
    stats['ortho'].update(tiles=ortho['tiles'],missing_m2=ortho['missing_m2'])
    stats['area']=city.area
    print(stats)
    Path('reports/inputs.json').write_text(json.dumps(stats,indent=2)+'\n')

if __name__=='__main__':
    audit()
