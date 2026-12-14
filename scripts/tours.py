"""Compose additional geographic sandbox destinations and check their 3D sightlines.

Run from the project root after the master geometry layers and West patch.
The output can be appended to the existing list of viewer sites as-is.
All positions are local east, north and up in metres, before glTF conversion.
"""
import argparse
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import shapely as sh

from ground import ground
from limits import ORIGIN, limits

O=np.array(ORIGIN,dtype=float)
FILE=Path('reports/tours.json')
# id, menu name, camera east/north, height above its local terrain, target east/
# north, target above local terrain, Blender lens (mm, 36 mm horizontal sensor).
VIEWS=[
    # The browser's X=3257.23 Z=-2192.51 is on the southeastbound carriageway.
    ('i49','I-49 · southeast over the highway',(3257.23,2192.51),62,(3362,2095),1.4,33),
    ('west','Bentonville West High School · Centerton',(-7456,1744),185,(-7416,1624),9.5,20),
    ('bhs','Bentonville High School · main campus',(1846,-1716),187,(1763,-1488),13.5,30),
    ('amazeum','Scott Family Amazeum · entrance',(1545,1714),8.5,(1572.74,1701.69),5.2,34),
    ('bella','Lake Bella Vista · trail bridge',(-1375,7381),18.7,(-1356.68,7397.81),1.35,27),
    ('thaden','Thaden Field · fieldhouse and apron',(-495,-1601),76,(-574,-1478),7.6,34),
    ('library','Bentonville Public Library · rotunda',(554,379),9.2,(572.84,402.86),5.36,32),
    ('memorial','Memorial Park · aquatic center and diamonds',(2370,1027),195,(2634,1118),4.25,29),
    ('greenway','Razorback Greenway · Mile 34',(1142,491),16,(1170,471.2),1.1,26),
    ('southwest','Southwest Bentonville · Jasmine Street',(-2691,-3737),178,(-2480,-3601),7,32),
    ('bridges','Crystal Bridges · between the galleries',(1042,2040),12.3,(1042,2094),8.1,25),
    ('museum','The Momentary · tower and grounds',(1218,197),72,(1119,273),13,26),
    ('market','8th Street Market · halls and skylights',(1453,54),83,(1352,134),5.85,30),
    ('courts','Memorial Park · tennis courts',(2334,1423),66,(2314.4,1501),1,31),
    ('peel','Peel Mansion · east porch',(-611,581.1),7.4,(-634.45,586.07),4.69,34),
    ('campus','Thaden School · south campus',(779,-293),91,(686,-154),6.3,32),
]

def grade(xy,pitch):
    return ground(*(np.asarray(xy)+O[:2]).T,pitch)-O[2]


def pose(item):
    key,title,start,height,goal,aim,lens=item
    p=np.r_[start,grade(start,8)+height]
    q=np.r_[goal,grade(goal,8)+aim]
    ident='tour_'+key
    return dict(name=title,id=ident,ref=ident,position=p.round(5).tolist(),target=q.round(5).tolist(),
                lens=lens,view='aerial',agl_m=height)


def registration():
    """Verify the fixed camera targets against source IDs, including the outlier."""
    roads=gpd.read_parquet('derived/roads.parquet').set_index('osm_id')
    rows=gpd.read_parquet('derived/modeled.parquet').set_index('identifier')
    land=gpd.read_parquet('derived/landuse.parquet').set_index('osm_id')
    pos={row[0]:np.array(row[4])+O[:2] for row in VIEWS}
    for key,osm,margin in [('bhs','w952075842',0),('amazeum','w533182186',2),
                           ('library','w424950621',0),('market','w896842909',0),
                           ('thaden','w866141116',0),('bridges','r8240824',4),
                           ('museum','w896842916',3),('peel','w1002587034',1)]:
        assert rows.loc[osm].geometry.distance(sh.Point(pos[key]))<=margin,key
    for key,osm in [('memorial','w254750618'),('courts','w254750618'),('campus','r20020747')]:
        assert land.loc[[osm]].geometry.union_all().covers(sh.Point(pos[key])),key
    for key,osm in [('bella','w246638655'),('greenway','w164555789'),('i49','w122486069')]:
        road=roads.loc[[osm]].geometry.union_all()
        assert road.distance(sh.Point(pos[key]))<2,key
        if key=='i49':
            assert road.distance(sh.Point(np.array(VIEWS[0][2])+O[:2]))<.12
    jasmine=roads.loc[roads.name=='Southwest Jasmine Street'].geometry.union_all()
    assert not jasmine.is_empty and jasmine.distance(sh.Point(pos['southwest']))<100
    assert np.all(pos['west']==[383584,4026624])


def normalize(p):
    return p/np.linalg.norm(p)


def frame(site,city,west):
    p=np.asarray(site['position'])
    q=np.asarray(site['target'])
    direction=normalize(q-p)
    r=normalize(np.cross(direction,[0,0,1.]))
    up=np.cross(r,direction)
    assert np.isfinite(direction).all() and -.998<direction[2]<-.017
    # Intersect a 13 x 9 sample of the Blender image plane with a representative
    # ground plane. This detects shots aimed toward gaps at the boundary.
    xx,yy=np.meshgrid(np.linspace(-18,18,13),np.linspace(-11.25,11.25,9))
    d=direction+(r*xx.ravel()[:,None]+up*yy.ravel()[:,None])/site['lens']
    t=np.divide(grade(q[:2],8)-p[2],np.minimum(d[:,2],-.0001))
    xy=p[:2]+d[:,:2]*t[:,None]+O[:2]
    scene=west if site['id']=='tour_west' else city
    assert all(sh.contains_xy(scene,*(pt[:2]+O[:2])) for pt in [p,q]),site['id']
    visible=(d[:,2]<0)&(t<25000)
    return float(sh.contains_xy(scene,*xy[visible].T).mean())


def mesh_hits(p,q,v,f):
    """Nearest hit fraction on an open sightline, using two-sided ray tests."""
    d=q-p
    a=v[f[:,0]]
    b=v[f[:,1]]
    c=v[f[:,2]]
    tri_a,tri_b=np.minimum(np.minimum(a,b),c),np.maximum(np.maximum(a,b),c)
    idx=np.all((tri_b>=np.minimum(p,q))&(tri_a<=np.maximum(p,q)),axis=1)
    a=a[idx].astype('d')
    ab=b[idx]-a
    ac=c[idx]-a
    if not len(ab):return 1.
    s=np.cross(d,ac)
    det=(ab*s).sum(axis=1)
    inv=np.divide(1.,det,out=np.zeros_like(det),where=np.abs(det)>1e-10)
    u=((p-a)*s).sum(axis=1)*inv
    t=np.cross(p-a,ab)
    w=(t@d)*inv
    hit=(ac*t).sum(axis=1)*inv
    mask=(u>=0)&(w>=0)&(u+w<=1)&(hit>0)&(hit<=1.)
    return float(np.min(hit[mask],initial=1.))


def geometry_hits(rows):
    """Screen both sets of building and architectural meshes. Limit working memory."""
    p=np.array([site['position'] for site in rows])
    q=np.array([site['target'] for site in rows])
    hits=np.ones(len(rows))
    what=np.full(len(rows),'none',dtype='U20')
    for source in ['structures','infill','infill8','places','places8','west','west8',
                   'streetscape','streetscape8','furniture']:
        with np.load('derived/'+source+'.npz') as data:
            v,f=data['v'],data['f']
        # Exact broad phase using all triangle vertices. Skip a triangle only
        # where its entire bounding box lies outside the line's enclosing prism.
        for start in range(0,len(f),250000):
            faces=f[start:start+250000]
            tri=v[faces]
            lo=np.minimum(np.minimum(tri[:,0],tri[:,1]),tri[:,2])
            hi=np.maximum(np.maximum(tri[:,0],tri[:,1]),tri[:,2])
            for i,(a,b) in enumerate(zip(p,q)):
                if source.startswith('west')!=(rows[i]['id']=='tour_west'):continue
                x,y,z=np.minimum(a,b)
                X,Y,Z=np.maximum(a,b)
                pick=(hi[:,0]>=x)&(hi[:,1]>=y)&(hi[:,2]>=z)&(lo[:,0]<=X)&(lo[:,1]<=Y)&(lo[:,2]<=Z)
                if not pick.any():continue
                hit=mesh_hits(a,b,v,faces[pick])
                if hit<hits[i]:hits[i]=hit;what[i]=source
    return hits,what


def trees():
    with np.load('derived/full_trees.npz') as data:
        v,h,r=data['v'].astype(float),data['h'],data['r']
    # Ellipsoids give a conservative foliage screen, not a leaf-visibility test.
    trunks=v[:,:2]
    v[:,2]+=h*.599
    return trunks,v,np.c_[r,r,h*.41]


def tree_hit(p,q,forest,pitch):
    d=q-p
    xy,centers,sizes=forest
    mask=np.sum((xy-(p[:2]+q[:2])*.5)**2,axis=1)<(.5*np.linalg.norm(d)+15)**2
    a=centers[mask].copy()
    size=sizes[mask]
    if pitch==32 and len(a):a[:,2]+=grade(a[:,:2],32)-grade(a[:,:2],8)
    x=(p-a)/size
    ray=d/size
    t=-(x*ray).sum(axis=1)/(ray*ray).sum(axis=1)
    residual=np.linalg.norm(x+ray*t[:,None],axis=1)
    return float(np.min(t[(t>=0)&(t<=1)&(residual<1)],initial=1.))


def check_roof_framing(rows):
    """Check wide shots against projected mesh vertices in the 16:10 image."""
    sites={r['id'].removeprefix('tour_'):r for r in rows}
    index=gpd.read_parquet('derived/modeled.parquet').set_index('identifier')
    with np.load('derived/structures.npz') as d:main=d['v']
    with np.load('derived/west.npz') as d:subjects={'west':d['v']}
    for key,tag in [('bhs','w952075842'),('bridges','r8240824'),('museum','w896842916'),
                    ('market','w896842909'),('thaden','w866141116')]:
        row=index.loc[tag]
        roof=main[row.v0:row.v0+row.n_roof]
        if key=='bridges':
            # Only the north bridge is the subject of the pond-level camera.
            roof=roof[(roof[:,0]>1013)&(roof[:,0]<1072)&(roof[:,1]>2090)]
        subjects[key]=roof
    for name,xyz in subjects.items():
        site=sites[name]
        p=np.array(site['position'])
        forward=normalize(site['target']-p)
        right=normalize(np.cross(forward,[0,0,1.]))
        up=np.cross(right,forward)
        rel=xyz-p
        depth=rel@forward
        uv=(rel@np.array([right,up]).T)/depth[:,None]*site['lens']/[18.,11.25]
        assert depth.min()>0 and np.max(abs(uv))<1.,(name,uv.min(axis=0),uv.max(axis=0))


def verify(rows):
    registration()
    check_roof_framing(rows)
    existing=json.loads(Path('reports/cameras.json').read_text())
    ids=[r['id'] for r in rows+existing]
    assert len(ids)==len(set(ids)), 'duplicate viewer IDs'
    city=limits()
    with np.load('derived/west_ground.npz') as data:
        pts=data['v'][:,:2]+O[:2]
    west=sh.box(*pts.min(axis=0),*pts.max(axis=0))
    sh.prepare(city);sh.prepare(west)
    forest=trees()
    hits,what=geometry_hits(rows)
    errors=[]
    for site,hit,source in zip(rows,hits,what):
        p,q=map(np.asarray,[site['position'],site['target']])
        support=frame(site,city,west)
        line=np.linspace(p,q,max(100,int(4*np.linalg.norm(q-p))))
        clearance=min(float((line[:,2]-grade(line[:,:2],pitch)).min()) for pitch in [8,32])
        tree=min(tree_hit(p,q,forest,k) for k in [8,32])
        key=site['id']
        print(f'{key:16} min terrain gap {clearance:5.2f} m | projected support {support:5.1%} | foliage {tree:.3f} | mesh {hit:.3f} {source}')
        if clearance<.16 or support<.75 or tree<.94 or hit<.89:errors.append(key)
    assert not errors,('Reframe',errors)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true',help='Validate the saved destination list without changing it')
    args=parser.parse_args()
    rows=list(map(pose,VIEWS))
    if args.check:assert rows==json.loads(FILE.read_text())
    verify(rows)
    if not args.check:FILE.write_text(json.dumps(rows,indent=2,allow_nan=False,ensure_ascii=False)+'\n')
    print(len(rows),'tour cameras verified')

if __name__=='__main__':
    main()
