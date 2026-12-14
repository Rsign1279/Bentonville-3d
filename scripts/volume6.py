"""Bake and audit the pass 6 building register. Run after sandbox/shells.mjs."""
import argparse
from collections import Counter
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely as sh
from scipy.spatial import cKDTree

from coverage import complete_model
from ground import ground
from interior_uses import choose, evidence, model_ids, SHELLS
from limits import ORIGIN

TARGET = Path('reports/volume6.json')
CUSTOM = {'landmarks', 'bcc_shell', 'west', 'clarendon'}
# Registered door axes from facade_depth.py, landmark4/{bhs,west}.py and
# bcc.py. Signed south in the second component. Snap to the wall below.
ANCHORS = {
    'w211198877': (553.790, -942.183),
    'w577226262': (650.672, -956.016),
    'w952075843': (1722.810, 1387.556),
    'w651787776': (-7335.952, -1586.850),
    'w751973534': (-945.946, 3656.552),
}


def read(name):
    return json.loads(Path('reports', name+'.json').read_text())


def grade(xz):
    x,z = np.asarray(xz).T
    return ground(ORIGIN[0]+x, ORIGIN[1]-z,32)-ORIGIN[2]


def rings(shape):
    return [sh.get_coordinates(r).tolist() for r in (shape.exterior, *shape.interiors)]


def shells_to_plans(shells):
    segments = np.vstack([s['boundary'] for s in shells])
    owner = np.repeat(np.arange(len(shells)), [len(s['boundary']) for s in shells])
    edges = sh.linestrings(segments[:,:4].reshape(-1,2,2))
    polys = sh.build_area(sh.multilinestrings(edges, indices=owner))
    assert sh.is_valid(polys).all() and (sh.get_type_id(polys)==3).all()
    assert np.max(abs(sh.area(polys)-[s['area'] for s in shells])) < .001
    return sh.orient_polygons(sh.transform(polys, lambda xy: xy.round(4)))


def glb_foundations(solids,shells):
    """Independently identify the floor of each existing GLB connected solid."""
    sizes = pd.read_csv('reports/dimensions.csv')
    sizes = sizes[sizes.layer.isin({s['type'] for s in shells})]
    assert len(sizes)==len(shells)
    xy = sh.bounds(solids)
    mid = (xy[:,:2]+xy[:,2:])/2
    offsets,ids = cKDTree(sizes[['center_e_m','center_n_m']].to_numpy()*[1,-1]).query(mid)
    assert len(np.unique(ids))==len(ids) and offsets.max()<.0001
    assert all(sizes.layer.to_numpy()[ids]==[s['type'] for s in shells])
    tops = (sizes.center_z_m+sizes.height_m/2).to_numpy()[ids]
    assert np.max(np.abs(tops-[s['top'] for s in shells]))<.0001
    return (sizes.center_z_m-sizes.height_m/2).to_numpy()[ids]


def inventory():
    shells = json.loads(SHELLS.read_text())
    model = complete_model()
    keys,_,_,_ = model_ids(shells, model)
    solids = shells_to_plans(shells)
    bottoms = glb_foundations(solids,shells)
    visits = read('ground_visits')['sites']
    extra = np.array([sh.Polygon(v['rings'][0], v['rings'][1:]) for v in visits])
    shapes = np.r_[solids, extra]
    # Keep every original GLB shell. Cut the later inventory additions at
    # earlier plan edges (including previously unmodelled neighbours).
    tree = sh.STRtree(shapes)
    for i in range(len(shells),len(shapes)):
        poly = shapes[i]
        previous = tree.query(poly,predicate='intersects')
        for j in sorted(previous[previous<i]):
            if shapes[i].intersection(shapes[j]).area>0:
                clipped = shapes[i].difference(shapes[j].buffer(.002,join_style='mitre'))
                shapes[i] = max(sh.get_parts(clipped),key=lambda part:part.area)
        if poly is not shapes[i]:
            # Millimetre-level separation survives float32 round-trip.
            shapes[i] = sh.orient_polygons(sh.set_precision(shapes[i],.0001))
            if shapes[i].area<poly.area-.1:
                visits[i-len(shells)]['start'] = sh.get_coordinates(
                    sh.maximum_inscribed_circle(shapes[i],tolerance=.025))[0].tolist()
    extra = shapes[len(shells):]
    starts = np.array([s['start'] for s in shells+visits]).round(4)
    keys = list(keys)+[s['id'] for s in visits]
    assert len(set(keys))==len(keys)==19367
    fused = gpd.read_parquet('derived/buildings.parquet')
    types = dict(zip(fused.identifier, fused['type']))
    keys_expected = set(fused.identifier)|set(model.identifier)|{'w651787776','r8240824-north'}
    assert set(keys)==keys_expected
    world = sh.transform(extra, lambda xy: xy*[1,-1]+ORIGIN[:2])
    pts = sh.points(starts[len(shells):]*[1,-1]+ORIGIN[:2])
    tags,uses,context = evidence(pts,gpd.GeoDataFrame(geometry=world,crs=26915))
    kinds = read('interior_uses')['kinds']
    for j,v in enumerate(visits):
        k = v['id']
        use,_ = choose(k,v,tags.get(k,{}),uses.get(j),context.get(j))
        kinds.append('gallery' if k=='r8240824-north' else use)
    survey = gpd.read_parquet('derived/modeled.parquet')
    sources = dict(zip(survey.identifier, survey.height_source))
    for item in read('infill')['buildings']:
        sources[item['id']] = 'infill'+str(item['campaign'])
    rows = []
    for i,(key,poly,kind) in enumerate(zip(keys,shapes,kinds)):
        layer = shells[i]['type'] if i<len(shells) else 'visits'
        tag = types.get(key, 'house' if layer=='clarendon' else 'school' if layer=='west' else 'museum')
        row = dict(id=i+1,key=key,layer=layer,kind=kind,type=tag,rings=rings(poly),
                   start=starts[i].tolist(),area=round(poly.area,3))
        if i<len(shells):
            s = shells[i]
            ys = {}
            for x,z,u,v,a,b in s['boundary']:
                ys[round(x,4),round(z,4)] = round(a,4)
                ys[round(u,4),round(v,4)] = round(b,4)
            edge = [ys[tuple(pt)] for pt in row['rings'][0]]
            lo = bottoms[i]
            source = 'lidar2025' if layer in {'bcc_shell','west','clarendon'} else sources[key]
            row.update(base=round(float(lo),4), top=round(s['top'],4),
                       edgeY=edge, eave=sorted(edge)[len(edge)//10], source=source)
        rows.append(row)
    return rows,shapes,starts


def infer(rows,starts):
    """Predict peak above grade by median of local size- and use-matched peers."""
    agl = grade(starts)
    area = np.array([r['area'] for r in rows])
    kinds = np.array([r['kind'] for r in rows])
    groups = np.where(np.isin(kinds, ['home','generic','shed','garage']),0,
                      np.where(np.isin(kinds, ['workshop','hangar','market','shop']),1,2))
    features = np.column_stack((starts/1200,np.log(area)*1.85,
                                np.eye(3)[groups],(kinds=='home')*.55))
    y = np.array([r.get('top',np.nan) for r in rows])-agl
    sample = np.array(['lidar' in r.get('source','') or 'infill' in r.get('source','') for r in rows])
    sample &= (y>2.2)&(y<32)
    index = cKDTree(features[sample])
    ids = np.flatnonzero(~np.isfinite(y))
    _,nn = index.query(features[ids], k=11)
    for i,value in zip(ids,np.median(y[sample][nn],axis=1)):
        rows[i].update(source='neighbors',estimate=round(float(max(3.2,value)),3))
    # Every tenth eligible return held out by directory ID. This describes
    # interpolation on other known shells, not accuracy on unobserved sites.
    test = sample & (np.arange(len(rows))%10==0)
    train = sample & ~test
    _,j = cKDTree(features[train]).query(features[test],k=11)
    error = np.abs(np.maximum(3.2,np.median(y[train][j],axis=1))-y[test])
    return dict(training=int(sample.sum()),holdout=int(test.sum()),
                median_m=round(float(np.median(error)),3),
                p90_m=round(float(np.percentile(error,90)),3))


def frontage(rows,starts):
    data = np.load('derived/routes.npz')
    lines = sh.linestrings(data['v'][:,:2]*[1,-1],
                           indices=np.repeat(np.arange(len(data['group'])),data['counts']))
    tree = sh.STRtree(lines[data['group']==0])
    points = sh.points(starts)
    nearest = tree.geometries[tree.nearest(points)]
    target = sh.get_coordinates(sh.get_point(sh.shortest_line(points,nearest),1))
    from clarendon_trim import driveways
    drives = driveways()
    for i,r in enumerate(rows):
        if r['key'] in ANCHORS:
            target[i] = ANCHORS[r['key']]
        if r['layer']=='clarendon' and int(r['key'][3:]) in drives:
            target[i] = drives[int(r['key'][3:])].mean(axis=0)*[1,-1]
    return target


def environment(shapes,target):
    """Reject low canopy, porch posts, fences, vehicles and wet approaches."""
    lines = []
    with np.load('derived/full_trees.npz') as trees:
        xy = trees['v'][:,:2]*[1,-1]
        # Conservative envelope of the Rapier leaf and trunk bands.
        canopy = sh.buffer(sh.points(xy),trees['r']*1.19,quad_segs=4)
    # Mirror the horizontal registrations in sandbox/verges.js.
    verges = np.fromfile('reports/verges.bin',dtype='u1,<i4,<i4,<i2,<u2,<u2,u1')
    k = verges['f0']
    c = np.column_stack((verges['f1']*.01,-verges['f2']*.01))
    a = verges['f3']*np.pi/32767
    u = np.column_stack((np.cos(a),-np.sin(a)))
    n = np.column_stack((np.sin(a),np.cos(a)))
    porches = c[k==13]
    nearest = sh.STRtree(sh.get_exterior_ring(shapes)).nearest(sh.points(porches))
    assert len(nearest)==len(np.unique(nearest))
    target[nearest] = porches
    for sign in (-1,1):
        lines.append(sh.points((c+n*1.215+u*(sign*1.205))[k==13]))
    lines.append(sh.points(c[np.isin(k,[0,1,3,5,6,7])]))
    hedge = np.isin(k,[8,9,10,11])
    span = u*(verges['f4']*.005)[:,None]
    lines.append(sh.buffer(sh.linestrings(np.stack([c-span,c+span],axis=1)[hedge]),.4))
    # A garage panel should stay separate from the pedestrian entry.
    lines.append(sh.linestrings(np.stack([c-1.65*u,c+1.65*u],axis=1)[k==14]))
    for layer in ['streetscape','markings','water','creeks8','places','bcc_site','furniture']:
        with np.load('derived/'+layer+'.npz') as data:
            faces = data['f']
            if layer in ('markings','bcc_site','places'):
                keep = [i for i,name in enumerate(data['names']) if 'enamel' in name or name=='Pool water tone']
                faces = faces[np.isin(data['mat'],keep)]
            tri = data['v'][faces,:2].astype(float)
        a,b = tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]
        up = a[:,0]*b[:,1]>a[:,1]*b[:,0]
        lines.append(sh.polygons(tri[up]*[1,-1]))
    return sh.STRtree(np.concatenate(lines)),sh.STRtree(canopy),nearest


def choose_doors(rows,shapes,starts):
    target = frontage(rows,starts)
    blocks,canopy,porches = environment(shapes,target)
    # Try the midpoint of each usable wall, plus two off-centre alternatives
    # on long frontages and exact projection of any registered door.
    coords,owners = sh.get_coordinates(sh.get_exterior_ring(shapes),return_index=True)
    length = np.linalg.norm(np.diff(coords,axis=0),axis=1)
    edges = np.flatnonzero((owners[:-1]==owners[1:]) & (length>=1.12))
    anchored = np.array([r['key'] in ANCHORS for r in rows])
    registered = anchored.copy()
    registered[porches] = True
    project = edges[registered[owners[edges]]]
    long = edges[length[edges]>3.55]
    e = np.r_[edges,long,long,project]
    ids = owners[e]
    u = (coords[e+1]-coords[e])/length[e,None]
    n = np.column_stack((u[:,1],-u[:,0]))
    t = np.repeat([.5,.28,.72,0.],[len(edges),len(long),len(long),len(project)]) * length[e]
    t[-len(project):] = np.clip(np.sum((target[owners[project]]-coords[project])*u[-len(project):],axis=1),
                                 .55, length[project]-.55)
    center = coords[e]+u*t[:,None]
    g = grade(center)
    approach = target[ids]-center
    dist = np.linalg.norm(approach,axis=1)
    facing = np.sum(approach*n,axis=1)/np.maximum(.01,dist)
    drop = np.abs(grade(center+2*n)-g)
    score = 3.0*facing+.25*np.minimum(12,length[e])-.08*dist-6*drop
    score[:len(edges)] += .6
    score[anchored[ids]] -= 100*dist[anchored[ids]]
    score[registered[ids]] += np.maximum(0,30-20*dist[registered[ids]])
    heights = np.concatenate([r.get('edgeY',[1e3]*len(r['rings'][0])) for r in rows])
    h = heights[e]+(heights[e+1]-heights[e])*t/length[e]-g
    score -= np.maximum(0,2.3-h)*140
    approach_line = sh.linestrings(np.stack([center+.7*n,center+1.6*n],axis=1))
    # Prefer a clear route out of the entire tree crown. For tall trees
    # keep the canopy as a penalty and screen stems in the next pass.
    hit,_ = canopy.query(approach_line,predicate='dwithin',distance=.58)
    score[np.unique(hit)] -= 220
    hit,_ = blocks.query(approach_line,predicate='dwithin',distance=.61)
    score[np.unique(hit)] -= 350
    # Full Rapier sweeps exposed three conflicts invisible in plan, a curb
    # crossing the approach, a campus walkway and an unusually low tree crown.
    edge_ids = e - np.r_[0,np.cumsum(sh.get_num_coordinates(sh.get_exterior_ring(shapes)))][ids]
    avoid = {'MS023113010_157594':2,'AGIO1577487.1':0,'MS023113010_27322':2}
    conflict = np.array([avoid.get(r['key'],-1) for r in rows])[ids]==edge_ids
    score[conflict] -= 10000
    # Clearance test against outer and courtyard edges, including narrow
    # returns on the same building. Avoid trees in either landing.
    tree = sh.STRtree(shapes)
    trees = cKDTree(np.load('derived/full_trees.npz')['v'][:,:2]*[1,-1])
    chosen = np.full(len(rows),-1)
    ranks = np.lexsort((-score,ids))
    for inward,outward,radius in [(1.95,3.15,.55),(1.3,2.4,.44),(.79,1.5,.34)]:
        remain = ranks[chosen[ids[ranks]]<0]
        while len(remain):
            first = remain[np.r_[True,np.diff(ids[remain])!=0]]
            p = center[first]
            normal = n[first]
            group = ids[first]
            outer = sh.linestrings(np.stack([p+.60*normal,p+outward*normal],axis=1))
            inner = sh.linestrings(np.stack([p-.60*normal,p-inward*normal],axis=1))
            clear = sh.contains(shapes[group],inner)&(sh.distance(sh.boundary(shapes[group]),inner)>radius)
            hit,_ = tree.query(outer,predicate='dwithin',distance=radius)
            clear[hit] = False
            a,b = tree.query(inner,predicate='dwithin',distance=radius)
            clear[a[group[a]!=b]] = False
            for step in [0.,.85,1.7,outward]:
                clear &= trees.query(p+normal*step)[0] > radius+.70
            chosen[group[clear]] = first[clear]
            remain = remain[(chosen[ids[remain]]<0)&(~np.isin(remain,first))]
        if (chosen>=0).all():
            break
    print('Door fallback unresolved',np.flatnonzero(chosen<0)+1,flush=True)
    assert (chosen>=0).all()
    for i,(r,j) in enumerate(zip(rows,chosen)):
        r['entrance'] = ('front' if anchored[i] and dist[j]<1. else
                         'porch' if registered[i] and dist[j]<.76 else 'estimated')
        w = 1.75 if r['area']>450 and r['kind']!='home' else 1.14
        width = np.floor(min(w, 2*min(t[j],length[e[j]]-t[j])-.14)*100+1e-8)/100
        if r['key']=='w952075843':
            # School entry glazing and handles protrude into the approach.
            r['trigger'] = 1.05
        if r['key']=='w577226262':
            # This landing is a physical stair on top of the DEM.
            assert r['entrance']=='front'
            g[j] = read('facade_depth')['stair']['top_navd88_m'][0]-350
        r.update(door=[round(float(v),5) for v in (center[j,0],g[j],center[j,1])],
                 normal=n[j].round(8).tolist(),width=float(width),edge=int(edge_ids[j]))


def roof_forms(rows,shapes):
    xy,owner = sh.get_coordinates(sh.segmentize(shapes,3),return_index=True)
    z = grade(xy)
    lo,hi = np.full(len(rows),np.inf),np.full(len(rows),-np.inf)
    np.minimum.at(lo,owner,z)
    np.maximum.at(hi,owner,z)
    for i,r in enumerate(rows):
        floor = r['door'][1]
        a,k = r['area'],r['kind']
        outer = r['rings'][0]
        if r['layer']=='visits':
            peak = max(floor+r['estimate'],hi[i]+2.9)
            r.update(base=round(float(lo[i]-.52),4),top=round(float(peak),4))
        height = round(r['top']-floor,4)
        if r['layer'] in CUSTOM:
            form = 'custom'
        elif ('lidar' in r['source'] or 'infill' in r['source']) and r['top']-r['eave']<.25:
            form = 'flat'
        elif a>1000 or k in {'shop','work','civic','school','gallery','fitness','reading','cafe'} or height<3.15:
            form = 'flat'
        elif a<55 or k=='shed':
            form = 'shed'
        elif k in {'home','generic'} and a<540 and (len(outer)>8 or a>270):
            form = 'hip'
        else:
            form = 'gable'
        r.update(height=height,roof=form)
        if r['layer']=='visits':
            rise = min(1.,a**.5*.084) if form=='shed' else min(2.7,a**.5*.151)
            eave = r['top'] if form=='flat' else min(r['top'],max(floor+2.76,float(hi[i])+2.42,r['top']-rise))
            r.update(eave=round(eave,4),edgeY=[round(eave,4)]*len(outer))
        j = r['edge']
        u,v = np.array(outer[j:j+2])
        t = np.linalg.norm(np.array(r['door'])[::2]-u)/np.linalg.norm(v-u)
        r['doorTop'] = round(float(r['edgeY'][j]*(1-t)+r['edgeY'][j+1]*t),4)


def counts(rows):
    return {k:dict(sorted(Counter(r[k] for r in rows).items())) for k in ('layer','kind','source','roof','entrance')}


def build():
    rows,shapes,starts = inventory()
    print('Loaded',len(rows),'plans.',flush=True)
    validation = infer(rows,starts)
    choose_doors(rows,shapes,starts)
    roof_forms(rows,shapes)
    return dict(buildings=rows,stats=dict(**counts(rows),neighborTest=validation))


def verify(data):
    """Audit the serialized file independently of the candidate scoring."""
    rows = data['buildings']
    assert len(rows)==19367 and all(r['id']==i+1 for i,r in enumerate(rows))
    assert len({r['key'] for r in rows})==len(rows)
    assert [r['key'] for r in rows[17412:]]==[s['id'] for s in read('ground_visits')['sites']]
    assert [r['kind'] for r in rows[:17412]]==read('interior_uses')['kinds']
    assert all(data['stats'][k]==v for k,v in counts(rows).items())
    assert all(r['layer']=='visits' and r['source']=='neighbors' for r in rows[17412:])
    assert all(ring[0]==ring[-1] and len(ring)>=4 for r in rows for ring in r['rings'])
    polys = np.array([sh.Polygon(r['rings'][0],r['rings'][1:]) for r in rows])
    assert sh.is_valid(polys).all() and sh.is_ccw(sh.get_exterior_ring(polys)).all()
    assert np.max(abs(sh.area(polys)-[r['area'] for r in rows]))<=.000501
    tree = sh.STRtree(polys)
    a,b = tree.query(polys,predicate='intersects')
    unique = a<b
    overlap = sh.area(sh.intersection(polys[a[unique]],polys[b[unique]]))
    assert not np.any(overlap[b[unique]>=17412]>0)
    starts = sh.points([r['start'] for r in rows])
    assert sh.contains(polys,starts).all()
    assert sh.distance(sh.boundary(polys),starts).min()>.60

    # Check that both jambs lie on the declared edge and leave material
    # before its endpoints. Each complete width sweeps into one building
    # on entry and into zero buildings on exit, including in concavities.
    origin = np.array([r['door'][::2] for r in rows])
    n = np.array([r['normal'] for r in rows])
    assert np.max(abs(np.linalg.norm(n,axis=1)-1))<1e-7
    width = np.array([r['width'] for r in rows])
    assert width.min()>=.95
    half = n[:,::-1]*[-1,1]*width[:,None]/2
    edges = np.array([r['rings'][0][r['edge']:r['edge']+2] for r in rows])
    assert sh.distance(sh.linestrings(edges),sh.points(origin)).max()<1e-5
    for k,point in enumerate((origin-half,origin+half)):
        assert sh.distance(sh.linestrings(edges),sh.points(point)).max()<1e-5
        assert np.linalg.norm(edges[:,k]-point,axis=1).min()>.069
    def sweep(distance):
        start = origin + np.sign(distance)*.01*n
        end = origin + distance*n
        return sh.polygons(np.stack([start-half,start+half,end+half,end-half],axis=1))
    assert not tree.query(sweep(3.15),predicate='intersects').size
    inside = sweep(-1.95)
    assert sh.contains(polys,inside).all()
    a,b = tree.query(inside,predicate='intersects')
    assert len(a)==len(rows) and (a==b).all()
    assert all(r['base']<r['door'][1]<r['doorTop']<=r['top']+.0001 for r in rows)
    assert all(abs(r['height']+r['door'][1]-r['top'])<.000051 for r in rows)
    assert all(len(r['edgeY'])==len(r['rings'][0]) for r in rows)
    assert all(r['height']>=3.19 for r in rows[17412:])
    assert all(r['doorTop']>r['door'][1]+2.75 for r in rows[17412:])
    short = [r for r in rows if r['doorTop']-r['door'][1]<1.9]
    print('Verified full doorway sweeps:',len(rows),
          'low wall sections:',len(short),'existing positive plan overlaps:',int((overlap>0).sum()))
    print(data['stats'])


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Keep Python assertions enabled for the registry audit')
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check',action='store_true',help='Validate the register without GIS caches')
    mode.add_argument('--replay',action='store_true',help='Rebuild from cached sources and compare bytes')
    args = parser.parse_args()
    payload = read('volume6') if args.check else build()
    encoded = json.dumps(payload, separators=(',',':'), allow_nan=False)+'\n'
    verify(json.loads(encoded))
    if args.replay:
        assert encoded==TARGET.read_text()
    elif not args.check:
        TARGET.write_text(encoded)
