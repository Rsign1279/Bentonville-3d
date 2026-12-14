"""Collect controls and walking routes on the same directed network as drive.py."""
from pathlib import Path
import gzip
import json
import sys

import geopandas as gp
import numpy as np

from limits import ORIGIN
from paving import routes
from street_assets import approach, tangent


def cm(vertices):
    return np.rint((np.asarray(vertices)-ORIGIN[:2])*[100,-100]).astype(int)


def extract():
    drive=json.loads(Path('reports/drive.json').read_bytes())
    ids={row[0] for row in drive['ways']}
    ways=routes()
    widths={}
    paths=[]
    for row in ways.itertuples():
        oid=int(row.osm_id.removeprefix('w'))
        if row.deck=='road' and oid in ids:
            # An OSM way can split at the clip. Choose its narrowest section.
            widths[oid]=min(widths.get(oid,10000),round(100*row.width_m))
        if row.deck not in ('walk','trail') or row.geometry.length<8 or row.width_m<.9:
            continue
        if row.highway=='steps' or row.footway in ('crossing','traffic_island','access_aisle'):
            continue
        t=json.loads(row.tags)
        if t.get('access') in ('private','customers','no') or t.get('foot')=='no' or t.get('indoor')=='yes':
            continue
        xy=cm(row.geometry.simplify(.10).coords)
        if len(xy)>1:
            paths.append([oid,*xy.ravel().tolist()])
    assert widths.keys()==ids
    roads=gp.read_parquet('derived/roads.parquet')
    motor=roads.loc[roads.highway.isin(('primary','secondary','tertiary','residential',
                                         'primary_link','motorway_link','unclassified','trunk','service'))]
    controls=[]
    masts=0
    points=gp.read_parquet('derived/pois.parquet')
    for row in points.itertuples():
        if row.highway not in ('traffic_signals','stop'):
            continue
        t=json.loads(row.tags)
        if t.get('indoor')=='yes':
            continue
        pole=approach(row,t,motor) if row.highway=='traffic_signals' else None
        if pole:
            # Convert mast right axis back to the approach vector in X,Z.
            dx,dz=-pole[0][1],-pole[0][0]
            masts+=1
        else:
            dx=dz=0
            direction=t.get('traffic_signals:direction',t.get('direction'))
            if direction in ('forward','backward'):
                ix=motor.sindex.query(row.geometry,predicate='intersects')
                if len(ix):
                    line=motor.geometry.iloc[min(ix)]
                    dx,dy=tangent(line,row.geometry)*(1 if direction=='forward' else -1)
                    dz=-dy
        kind=2 if pole else 1 if row.highway=='traffic_signals' else 0
        x,z=cm(row.geometry.coords)[0].tolist()
        controls.append([int(row.osm_id.removeprefix('n')),x,z,kind,round(dx*10000),round(dz*10000)])
    assert masts==json.loads(Path('reports/furniture.json').read_bytes())['assets']['vehicle_signal']
    return dict(widths=widths,paths=paths,controls=controls)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    data=extract()
    raw=json.dumps(data,separators=(',',':')).encode()
    dest=Path('reports/traffic.json')
    if sys.argv[1:]==['--check']:
        assert dest.read_bytes()==raw
    elif not sys.argv[1:]:
        dest.write_bytes(raw)
    else:
        raise SystemExit('Use --check or no arguments')
    print(len(data['widths']),'road widths,',len(data['paths']),'pedestrian ways,',
          len(data['controls']),'controls,',len(raw),'bytes,',len(gzip.compress(raw)),'gzipped')
