"""Fetch Bentonville's own polygon and report the effect of topology repair."""
import hashlib
import json
import shutil
from pathlib import Path

import geopandas as gpd
import requests
import shapely as sh

URL = 'https://gis.bentonvillear.com/arcgis/rest/services/Planning/COB_City_Limits/FeatureServer/0/query?where=1%3D1&outSR=26915&f=geojson'
POLYGON = Path('raw/city26915.geojson')
CRS = 26915
ORIGIN = (391000, 4025000, 350)


def limits():
    b = gpd.read_file(POLYGON).to_crs(CRS)
    assert list(b.CITY_NAME) == ['BENTONVILLE']
    geom = b.geometry.iloc[0]
    city = geom.buffer(0)
    assert sh.is_valid(city) and abs(geom.area - city.area) < 1.0
    return city


if __name__ == '__main__':
    for directory in ('raw', 'derived', 'master', 'realtime', 'gallery', 'reports'):
        Path(directory).mkdir(exist_ok=True)
    if not POLYGON.exists():
        r = requests.get(URL, timeout=90)
        r.raise_for_status()
        POLYGON.write_bytes(r.content)
    # Auxiliary interchange for code expecting longitude and latitude.
    # This uses PROJ's default NAD83 to WGS84 operation in both directions.
    aux = Path('raw/limits.geojson')
    aux.write_text(gpd.read_file(POLYGON).to_crs(4326).to_json())
    geom = limits()
    report = dict(url=URL, sha256=hashlib.sha256(POLYGON.read_bytes()).hexdigest(),
                  crs=CRS, origin=ORIGIN, area_m2=geom.area, bounds=geom.bounds,
                  components=len(sh.get_parts(geom)), valid=bool(sh.is_valid(geom)))
    print(report, 'disk free GB', shutil.disk_usage('.').free / 1e9)
    Path('reports/extent.json').write_text(json.dumps(report, indent=2)+'\n')
