"""Build closed on-grade street, path and sidewalk solids from measured lines."""
from pathlib import Path
import argparse
import json
import re
import time
import numpy as np
import pandas as pd
import geopandas as gpd
import shapely as sh

from ground import ground
from limits import ORIGIN

TOP = {"road":.065, "walk":.145, "bike":.095, "trail":.050}
COLORS = {"road":(96,97,96),"walk":(194,185,165),"bike":(142,141,132),"trail":(143,114,85)}
NAMES = ["Street pavement","Walk and sidewalk","Bicycle path","Natural trail","Pavement edge","Sidewalk curb face"]
NATURAL = ["dirt","gravel","rock","ground","woodchips","unpaved","fine_gravel","compacted"]


def normal_name(name):
    terms = dict(northeast="ne",southeast="se",southwest="sw",northwest="nw",
                 north="n",south="s",east="e",west="w",avenue="ave",road="rd",street="st",
                 boulevard="blvd",drive="dr",trail="trl",lane="ln",parkway="pkwy",court="ct",
                 circle="cir",place="pl",highway="hwy",terrace="ter",crossing="xing")
    return " ".join(terms.get(k,k) for k in re.findall(r"[a-z0-9]+",str(name).lower()))


def routes():
    d = gpd.read_parquet("derived/roads.parquet")
    keep = ~d.highway.isin(["construction","proposed","corridor"]) & d.tunnel.fillna("no").eq("no")
    d = d.loc[keep].copy()
    d["deck"] = np.select([d.highway.isin(["path","cycleway","footway","track"]) & d.surface.isin(NATURAL),
                           d.highway.eq("cycleway"),d.highway.isin(["footway","steps","pedestrian","path"])],
                          ["trail","bike","walk"],default="road")
    widths = pd.to_numeric(d.width,errors="coerce").to_numpy(float)
    widths[d.width.eq("25'0\"")] = 25*.3048
    method = np.where(np.isfinite(widths),"osm_width","").astype(object)
    lanes = pd.to_numeric(d.lanes,errors="coerce").to_numpy(float)
    lanes_orig = lanes.copy()
    motor = d.deck.eq("road").to_numpy()
    city = gpd.read_parquet("derived/centerlines.parquet")
    pt = d.geometry.interpolate(.5,normalized=True)
    i,j = city.sindex.nearest(pt,return_all=False,max_distance=6)
    same = d.name.map(normal_name).values[i] == city.FullStreetName.map(normal_name).values[j]
    ok = same & d.name.notna().values[i] & motor[i]
    i,j = i[ok], j[ok]
    n = city.LANES.values[j]
    lanes[i] = np.where(np.isnan(lanes[i]) & (n>0),n,lanes[i])
    m = city.Road_Width.values[j]*.3048
    msk = np.isnan(widths[i]) & (m>0)
    widths[i[msk]] = m[msk]
    method[i[msk]] = "city_width"
    def fill(mask, reference, label):
        ix = mask & ~np.isfinite(widths)
        samples = reference & (method=="osm_width")
        if ix.any() and samples.any():
            widths[ix] = np.median(widths[samples])
            method[ix] = label
    for n in np.unique(lanes[np.isfinite(lanes)]):
        lane = motor & (lanes==n)
        ref = motor & (lanes_orig==n)
        for k in ("tertiary","secondary","primary","trunk"):
            kind = d.highway.eq(k).to_numpy()
            fill(lane & kind,ref & kind,"class_lane_median")
        fill(lane,ref,"lane_median")
    for k in ("residential","service","unclassified","track"):
        # Width observations in the city for comparable narrow local ways.
        match = d.highway.eq(k).to_numpy()
        single = d.service.isin(["driveway","drive-through","alley"]).to_numpy() | d.oneway.eq("yes").to_numpy()
        fill(match & single,motor & (lanes_orig==1),"one_lane_median")
        fill(match,motor & (lanes_orig==2),"two_lane_median")
    for k in NATURAL:
        m = d.deck.eq("trail").to_numpy() & d.surface.eq(k).to_numpy()
        fill(m,m,"trail_surface_median")
    for k in TOP:
        mask = d.deck.eq(k).to_numpy()
        if k=="road":
            for kind in d.highway[motor].unique():
                q = d.highway.eq(kind).to_numpy()
                fill(q,q,"class_median")
        fill(mask,mask,"deck_median")
    assert np.isfinite(widths).all() and (widths>0).all()
    d["width_m"] = widths
    d["width_source"] = method
    d["lane_count"] = lanes
    d["lane_city"] = np.isfinite(lanes) & ~np.isfinite(lanes_orig)
    return d

TILE=512
SNAP=.01


def strips(d):
    geometry = sh.simplify(d.geometry.array,.13)
    widths = d.width_m.to_numpy()
    return sh.buffer(geometry,widths*.5,quad_segs=2,join_style="mitre",mitre_limit=1.6)


def areas(d):
    geom = strips(d)
    tree = sh.STRtree(geom)
    kind = np.array([list(TOP).index(k) for k in d.deck])
    west,south,east,north = d.total_bounds
    for x in range(int(west//TILE)*TILE,int(east//TILE+1)*TILE,TILE):
        for y in range(int(south//TILE)*TILE,int(north//TILE+1)*TILE,TILE):
            box = sh.box(x,y,x+TILE,y+TILE)
            window = sh.box(x-2,y-2,x+TILE+2,y+TILE+2)
            which = tree.query(window,predicate='intersects')
            if not len(which):continue
            occupied = []
            for j in range(len(TOP)):
                source = which[kind[which]==j]
                if not len(source):continue
                poly = sh.union_all(sh.clip_by_rect(geom[source],*window.bounds))
                if not poly.is_valid:poly = sh.make_valid(poly)
                for other in occupied:
                    poly = poly.difference(other)
                if j<3 and any(kind[which]>j):
                    occupied.append(sh.buffer(poly,.015,quad_segs=1))
                pieces = sh.get_parts(sh.set_precision(poly.intersection(box),SNAP))
                pieces = pieces[sh.area(pieces)>.025]
                if len(pieces):yield x,y,j,sh.multipolygons(pieces)


def grid_set(pitch):
    q = np.arange(0,TILE+1,pitch)
    t = np.column_stack((q,np.zeros(len(q)),q,np.full(len(q),TILE))).reshape(-1,2,2)
    diag = np.column_stack((q,np.zeros(len(q)),np.full(len(q),TILE),TILE-q)).reshape(-1,2,2)
    return np.vstack((t,t[:,:,::-1],diag[:-1],diag[1:-1,:,::-1])).astype(float)


def triangulate(poly,x,y,grids):
    # Cut all draped surfaces by the actual edges of the terrain lattice.
    lines = sh.linestrings(grids+[x,y])
    sh.prepare(poly)
    lines = lines[sh.intersects(poly,lines)]
    network = sh.multilinestrings(np.r_[sh.get_rings(sh.get_parts(poly)),lines])
    faces = sh.get_parts(sh.polygonize(sh.get_parts(sh.node(network))))
    mask = sh.contains(poly,sh.point_on_surface(faces))
    faces = faces[mask]
    simple = sh.get_num_coordinates(faces)==4
    many = sh.get_parts(sh.constrained_delaunay_triangles(faces[~simple]))
    caps = np.r_[faces[simple],many]
    if len(caps)==0:return np.empty((0,3,2))
    return sh.get_coordinates(caps).reshape(-1,4,2)[:,:3]


def extract(d,pitch):
    start=time.time()
    lattice=grid_set(pitch)
    grouped=[[] for k in TOP]
    area=np.zeros(len(grouped))
    for k,(x,y,j,p) in enumerate(areas(d)):
        tri=triangulate(p,x,y,lattice)
        coords=np.rint((tri-ORIGIN[:2])*1000).astype('i')
        grouped[j].append(coords)
        area[j]+=p.area
        if k%200==0:print('paving',pitch,k,'elapsed',round(time.time()-start,2),'area',area.sum(),flush=True)
    print('paving',pitch,'caps',[sum(map(len,g)) for g in grouped],'area',area,flush=True)
    return grouped,area


def outline(f,n):
    a = f.reshape(-1)
    b = f[:,[1,2,0]].reshape(-1)
    key = (np.minimum(a,b).astype('int64')*n+np.maximum(a,b))*2+(a>b)
    order = np.argsort(key)
    key = key[order]
    first = np.r_[True,(key[1:]>>1)!=(key[:-1]>>1)]
    last = np.r_[first[1:],True]
    rim = order[first & last]
    bad = np.flatnonzero((np.diff(key)==0)|(~first[:-1] & ~last[:-1]))
    return a[rim],b[rim],order[np.column_stack((bad,bad+1))]//3


def split_contacts(xy,f,a):
    # At zero-area contacts, retain independent topological vertices in each fan.
    shared = np.bincount(a,minlength=len(xy))>1
    extra=[]
    if shared.any():
        row,col=np.nonzero(shared[f])
        ids=f[row,col]
        order=np.argsort(ids)
        for grp in np.split(order, np.flatnonzero(np.diff(ids[order]))+1):
            v=ids[grp[0]]
            left=set(row[grp].tolist())
            seen=0
            while left:
                fan=[left.pop()]
                for i in fan:
                    others=set(f[i])-{v}
                    for j in list(left):
                        if others.intersection(f[j]):
                            fan.append(j)
                            left.remove(j)
                if seen:
                    selected=f[fan]
                    selected[selected==v]=len(xy)+len(extra)
                    f[fan]=selected
                    extra.append(xy[v])
                seen+=1
    return (np.vstack((xy,extra)) if extra else xy),len(extra)


def load_surface(chunks):
    tri=np.vstack(chunks).astype('int64')
    keys=tri[:,:,0]*(1<<27)+tri[:,:,1]
    values,idx=np.unique(keys.ravel(),return_inverse=True)
    f=idx.reshape(-1,3).astype('i')
    x=(values+(1<<26))//(1<<27)
    xy=(np.column_stack((x,values-x*(1<<27)))*.001).astype('f').astype(float)
    a,b,c=xy[f].transpose(1,0,2)
    signed=(b[:,0]-a[:,0])*(c[:,1]-a[:,1])-(b[:,1]-a[:,1])*(c[:,0]-a[:,0])
    flip=signed<0
    f[flip]=f[flip,::-1]
    size=np.abs(signed)*.5
    keep=size>1e-7
    f,size=f[keep],size[keep]
    for _ in range(10):
        a,b,bad=outline(f,len(xy))
        if not len(bad):break
        keep=np.ones(len(f),bool)
        keep[bad[np.arange(len(bad)),np.argmin(size[bad],axis=1)]]=False
        f,size=f[keep],size[keep]
    assert len(bad)==0
    xy,pinches=split_contacts(xy,f,a)
    used,idx=np.unique(f.ravel(),return_inverse=True)
    xy=xy[used]
    f=idx.reshape(-1,3).astype('i')
    a,b,bad=outline(f,len(xy))
    assert not len(bad) and np.bincount(a).max()==1
    return xy,f,a,b,size.sum(),len(tri)-len(f),pinches


def solid(chunks,pitch,kind):
    x,f,a,b,area,removed,pinches=load_surface(chunks)
    name=list(TOP)[kind]
    n=len(x)
    ground_z=ground(*(x+ORIGIN[:2]).T,pitch)-ORIGIN[2]
    upper=np.column_stack((x,ground_z+TOP[name]))
    lower=np.column_stack((x,ground_z-(.18+.03*kind)))
    v=np.vstack((upper,lower)).astype('f')
    # The source XY orientation is CCW for all top faces.
    walls=np.column_stack((a,a+n,b+n, a,b+n,b)).reshape(-1,3)
    triangles=np.vstack((f,f[:,::-1]+n,walls)).astype('i')
    materials=np.full(len(triangles),4,'B')
    materials[:len(f)]=kind
    if name=='walk':materials[2*len(f):]=5
    # Check offset at actual face centroids after quantization.
    max_error=0.
    for k in range(0,len(f),100000):
        xyz=v[f[k:k+100000]].astype(float).mean(axis=1)+ORIGIN
        error=xyz[:,2]-ground(*xyz[:,:2].T,pitch)-TOP[name]
        max_error=max(max_error,float(np.max(np.abs(error))))
    stats=dict(kind=name,triangles=len(triangles),projected_m2=round(float(area),3),
               top_m=TOP[name],burial_m=round(.18+.03*kind,3),
               removed_slivers=removed,separated_contacts=pinches,
               max_centroid_height_error_m=max_error)
    print(pitch,stats,flush=True)
    assert max_error<.01
    return v,triangles,materials,stats


def audit(v,f):
    edges=np.empty((len(f),3),dtype='int64')
    min_area=np.inf
    volume=0.
    for j in range(3):
        a,b=f[:,j],f[:,(j+1)%3]
        edges[:,j]=2*(np.minimum(a,b).astype('int64')*len(v)+np.maximum(a,b))+(a>b)
    edges=edges.ravel()
    edges.sort()
    assert len(edges)%2==0 and (edges[::2]%2==0).all()
    assert (edges[1::2]-edges[::2]==1).all() and (edges[2::2]>edges[:-2:2]).all()
    for i in range(0,len(f),100000):
        a,b,c=v[f[i:i+100000]].astype(float).transpose(1,0,2)
        cross=np.cross(b-a,c-a)
        min_area=min(min_area,np.linalg.norm(cross,axis=1).min()*.5)
        volume+=(a*cross).sum()/6
    assert min_area>0 and volume>0 and np.isfinite(v).all()
    return dict(unpaired_edges=0,duplicate_edge_pairs=0,min_area_m2=float(min_area),signed_m3=float(volume))


def finish(d,groups,expected,pitch):
    chunks=[solid(g,pitch,i) for i,g in enumerate(groups)]
    offset=0
    for v,f,_,_ in chunks:
        f+=offset
        offset+=len(v)
    v=np.vstack([part[0] for part in chunks])
    f=np.vstack([part[1] for part in chunks])
    mat=np.concatenate([part[2] for part in chunks])
    stats=[part[3] for part in chunks]
    assert abs(sum(s['projected_m2'] for s in stats)-expected.sum())<.001*expected.sum()
    colors=np.array([*COLORS.values(),(104,99,88),(180,172,155)],'B')
    result=dict(pitch=pitch,vertices=len(v),triangles=len(f),surfaces=stats,qa=audit(v,f))
    output=Path('derived/paving'+('8' if pitch==8 else '')+'.npz')
    np.savez_compressed(output,v=v,f=f,mat=mat,colors=colors,names=np.asarray(NAMES))
    with np.load(output) as out:
        assert np.array_equal(out['v'],v) and np.array_equal(out['f'],f)
        assert len(out['mat'])==len(f) and out['mat'].max()<len(out['colors'])==len(out['names'])
    result['bytes']=output.stat().st_size
    print('ready',output,len(v),len(f),result['bytes'],flush=True)
    return result


def coverage(d, path):
    """Check saved solids, independent of their source construction order."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    with np.load(path) as npz:
        v,f,mat=npz["v"],npz["f"],npz["mat"]
    centers=sh.get_coordinates(d.geometry.interpolate(.5,normalized=True).array)-ORIGIN[:2]
    tree=sh.STRtree(sh.points(centers))
    hit=np.zeros(len(d),bool)
    exact=np.zeros(len(d),bool)
    expected=np.array([list(TOP).index(k) for k in d.deck])
    edge_length=seam_length=0.
    graph=coo_matrix((np.ones(f.size,"B"),(f.ravel(),f[:,[1,2,0]].ravel())),shape=(len(v),len(v)))
    components,labels=connected_components(graph,directed=False)
    del graph
    volume=np.zeros(components)
    for j in range(0,len(f),50000):
        part=f[j:j+50000]
        m=mat[j:j+50000]
        a,b,c=v[part].astype(float).transpose(1,0,2)
        cross=np.cross(b-a,c-a)
        np.add.at(volume,labels[part[:,0]],np.sum(a*cross,axis=1)/6)
        top=m<=3
        if top.any():
            assert (cross[top,2]>0).all()
            surfaces=sh.polygons(v[part[top],:2])
            i,k=tree.query(surfaces,predicate="intersects")
            hit[k]=True
            right=m[top][i]==expected[k]
            exact[k[right]]=True
        # Count each vertical side quad once via its descending edge.
        side=(a[:,0]==b[:,0])&(a[:,1]==b[:,1])&(a[:,2]>b[:,2])
        length=np.linalg.norm(a[:,:2]-c[:,:2],axis=1)
        seam=np.any((a[:,:2]==c[:,:2]) & ((a[:,:2]+ORIGIN[:2])%TILE==0),axis=1)
        edge_length+=length[side].sum()
        seam_length+=length[side & seam].sum()
    assert (volume>0).all()
    return dict(connected_solids=int(components),min_signed_volume_m3=float(volume.min()),
                perimeter_m=round(float(edge_length),4),tile_boundary_perimeter_m=round(float(seam_length),4),
                midpoint_hits_any=int(hit.sum()),midpoint_hits_same_material=int(exact.sum()),
                midpoint_misses=int((~hit).sum()),midpoints_tested=len(d))


def plan_intersections(d):
    # Intersections of swept strips in plan, before union and deck precedence.
    buildings=gpd.read_parquet('derived/modeled.parquet')
    shape=strips(d)
    i,j=buildings.sindex.query(shape,predicate="intersects")
    a=sh.area(sh.intersection(shape[i],buildings.geometry.array[j]))
    pos=a>0
    i,j=i[pos],j[pos]
    return dict(affected_lines=len(np.unique(i)),affected_buildings=len(np.unique(j)),
                pairs=len(i),service_pairs=int(d.highway.iloc[i].eq("service").sum()),
                summed_pairwise_area_m2=round(float(a.sum()),3))


def report(d,results):
    summary=dict(route_segments=len(d),length_m=round(float(d.geometry.length.sum()),3),
                 bridge_segments=int(d.bridge.notna().sum()),widths=d.width_source.value_counts().to_dict(),
                 lanes_city=int(d.lane_city.sum()),by_deck={},models=results)
    for key,part in d.groupby("deck"):
        summary["by_deck"][key]=dict(count=len(part),median_width_m=float(part.width_m.median()),
                                     length_m=round(float(part.geometry.length.sum()),3))
    for entry in results:
        path=Path("derived/paving8.npz" if entry["pitch"]==8 else "derived/paving.npz")
        entry["readback"]=coverage(d,path)
        print(path,entry["readback"],flush=True)
    summary["plan_intersections"]=plan_intersections(d)
    print("Strip-plan intersections",summary["plan_intersections"])
    Path("reports/paving.json").write_text(json.dumps(summary,indent=2)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--readback",action="store_true",help="Repeat the serialized geometry and source overlap checks.")
    args=parser.parse_args()
    d=routes()
    if args.readback:
        results=json.loads(Path("reports/paving.json").read_text())["models"]
    else:
        results=[finish(d,*extract(d,pitch),pitch) for pitch in (32,8)]
    report(d,results)
