"""Derive thick approach markings and trail furniture from direction-tagged GIS ways."""
from collections import Counter
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import shapely as sh
from shapely.ops import substring

from depth import read
from limits import ORIGIN
from ground import ground
from paving import routes, TOP
from realtime_check import topology

OFFSET = np.asarray(ORIGIN[:2], dtype=float)
NAMES = np.array(['Crossing • freeway lane divider', 'Crossing • right edge',
                  'Crossing • left edge', 'Crossing • road centerline',
                  'Crossing • arterial divider', 'Crossing • two-way cycle path',
                  'Bridge edge barrier', 'Greenway milepost', 'Reflective numerals'])
COLORS = np.array([(237,237,223), (224,225,216), (243,188,58),
                   (242,179,42), (241,240,221), (248,205,72),
                   (171,168,154), (15,88,65), (244,245,215)], dtype='uint8')


def local(g):
    return sh.transform(g, lambda xy:xy-OFFSET)


def exclusion():
    """Keep the imagery-traced paint and crossing paving intact."""
    v,f,m,*_ = read('markings')
    tri = v[f[np.isin(m,[0,1,10])]].astype(float)
    a,b,c=tri[:,:,:2].transpose(1,0,2)
    top=(b[:,0]-a[:,0])*(c[:,1]-a[:,1])>(c[:,0]-a[:,0])*(b[:,1]-a[:,1])
    return sh.STRtree(sh.polygons(tri[top,:,:2]))


def candidates(d):
    """Yield axis strokes before terrain cutting, in local east and north."""
    raw=[]
    for r in d.itertuples():
        def paint(mat,off,width,pattern=None,margin=0):
            curve=axis if off==0 else sh.offset_curve(axis,off,join_style='mitre',mitre_limit=1.7)
            for g in sh.get_parts(curve):
                if g.length<2*margin+2:continue
                if pattern:
                    dash,period=pattern
                    # A centered dash pattern avoids partial bars at junctions.
                    count=int((g.length-2*margin-dash)//period)+1
                    if count<1:continue
                    start=(g.length-((count-1)*period+dash))*.5
                    s=start+np.arange(count)*period
                    a=sh.get_coordinates(sh.line_interpolate_point(g,s))
                    b=sh.get_coordinates(sh.line_interpolate_point(g,s+dash))
                    lines=sh.linestrings(np.stack((a,b),axis=1))
                else:
                    lines=[substring(g,margin,g.length-margin)]
                raw.extend((mat,width,r.osm_id,line) for line in lines)
        if r.highway not in ('motorway','primary','secondary','trunk','cycleway','tertiary'):continue
        if r.geometry.length<5:continue
        t=json.loads(r.tags)
        if t.get('junction') in ('roundabout','circular'):continue
        greenway=(r.deck=='bike' and r.oneway!='yes' and r.width_m>=2.75 and
                  r.cycleway!='crossing' and 'Razorback Greenway' in str(r.name))
        if not greenway and (r.deck!='road' or not np.isfinite(r.lane_count)):continue
        axis=local(r.geometry.simplify(.13))
        width=r.width_m
        if greenway:
            paint(5,0,.095,(1.5,10.67),1.6)
            continue
        n=int(r.lane_count)
        if n<2 or width/n<2.25:continue
        if r.highway=='motorway':
            if 'I 49' not in t.get('ref',''):continue
            for k in range(1,n):
                paint(0,width*(k/n-.5),.15,(3.05,12.2),.75)
            paint(1,-width*.5+.42,.15,margin=.15)
            paint(2, width*.5-.42,.15,margin=.15)
            if r.bridge=='yes':
                for direction in [-1,1]:
                    paint(6,direction*(width*.5-.145),.20,margin=.20)
            continue
        if r.highway=='tertiary' and r.width_source!='osm_width':continue
        if axis.length<22:continue
        # In right-hand traffic the backward lanes occupy the positive offset.
        oneway=r.oneway=='yes'
        if oneway:boundary=set()
        elif 'lanes:forward' in t and 'lanes:backward' in t:
            try:
                fw=int(t['lanes:forward'])
                bw=int(t['lanes:backward'])
            except ValueError:
                continue
            if not 0<fw<n or not 0<bw<n or fw+bw>n:continue
            boundary={fw,n-bw}
        elif n%2==0:
            boundary={n//2}
        else:
            # An odd total alone cannot locate a turn lane.
            continue
        for k in range(1,n):
            off=width*(k/n-.5)
            if k in boundary:paint(3,off,.145,margin=6.5)
            elif n>=2:paint(4,off,.135,(3.05,12.2),6.5)
    m,w,oid,lines=map(np.asarray,zip(*raw))
    valid=(sh.length(lines)>1.) & sh.is_simple(lines)
    return m[valid],w[valid],oid[valid],lines[valid]


def screened(d):
    m,w,oid,lines=candidates(d)
    print('candidate count',Counter(m.tolist()),flush=True)
    tree=exclusion()
    # Break strokes only at previous markings to preserve the rest of the corridor.
    i,j=tree.query(lines,predicate='dwithin',distance=.29)
    if len(i):
        mask=sh.buffer(tree.geometries[j],.26,quad_segs=2)
        for key in np.unique(i):
            lines[key]=sh.difference(lines[key],sh.union_all(mask[i==key]))
    lines,idx=sh.get_parts(lines,return_index=True)
    w,oid,m=w[idx],oid[idx],m[idx]
    good=(sh.length(lines)>1.) & (sh.get_type_id(lines)==1)
    m,w,oid,lines=m[good],w[good],oid[good],lines[good]
    # Exclude crossing pairs. Shorter and lower-priority fragments yield.
    poly=sh.buffer(lines,w/2+.006,cap_style='flat',join_style='mitre',mitre_limit=1.8)
    i,j=sh.STRtree(poly).query(poly,predicate='intersects')
    i,j=i[i!=j],j[i!=j]
    rank=np.array([8,7,7,6,4,2,9])[m]
    length=sh.length(lines)
    order=np.lexsort((np.arange(len(m)),length,rank))
    priority=np.empty(len(m),int)
    priority[order]=np.arange(len(m))
    keep=np.ones(len(m),bool)
    keep[i[priority[i]<priority[j]]]=False
    print('screened',Counter(m[keep].tolist()),flush=True)
    return m[keep],w[keep],oid[keep],lines[keep]


def sections(lines,pitch):
    """Split centerlines on the three projected terrain-edge families."""
    xy,part=sh.get_coordinates(lines,return_index=True)
    a=np.flatnonzero(part[:-1]==part[1:])
    absolute=xy+OFFSET
    ids,params=[np.arange(len(xy))],[np.zeros(len(xy))]
    for ax in (absolute[:,0],absolute[:,1],absolute[:,0]-absolute[:,1]):
        u,v=ax[a],ax[a+1]
        first=np.floor(np.minimum(u,v)/pitch)+1
        count=np.maximum(0,np.ceil(np.maximum(u,v)/pitch)-first).astype(int)
        k=np.repeat(np.arange(len(a)),count)
        y=(first[k]+np.arange(len(k))-(count.cumsum()-count)[k])*pitch
        t=(y-u[k])/(v[k]-u[k])
        valid=(t>1e-8)&(t<1-1e-8)
        ids.append(a[k[valid]])
        params.append(t[valid])
    ix=np.concatenate(ids)
    pct=np.concatenate(params)
    order=np.lexsort((pct,ix))
    ix,pct=ix[order],pct[order]
    centers=xy[ix].copy()
    pos=pct>0
    ii=ix[pos]
    centers[pos]+=(xy[ii+1]-xy[ii])*pct[pos,None]
    part=part[ix]
    # Merge near-coincident grid crossings while retaining source vertices.
    close=np.r_[False,(np.linalg.norm(np.diff(centers,axis=0),axis=1)<.009)&(part[1:]==part[:-1])]
    keep=~((close|(np.roll(close,-1)&np.roll(~pos,-1)))&pos)
    return centers[keep],part[keep]


def ringsym(first,terminal,steps):
    i=steps[:,None]*4+np.arange(4)
    j=steps[:,None]*4+np.roll(np.arange(4),-1)
    side=np.stack((i,j,i+4,j,j+4,i+4),axis=2).reshape(-1,3)
    cap=np.array([[0,1,2],[0,2,3]])
    start=(first[:,None,None]*4+cap[:,::-1]).reshape(-1,3)
    end=(terminal[:,None,None]*4+cap).reshape(-1,3)
    return np.vstack((side,start,end)).astype('i')


def stroke_mesh(data,pitch,override=None):
    m,w,oid,lines=data
    refine=override is None
    centers,part=sections(lines,pitch) if refine else override
    lens=np.bincount(part)
    assert lens.min()>=2
    end=lens.cumsum()-1
    first=end-lens+1
    steps=np.flatnonzero(np.diff(part)==0)
    tangent=np.diff(centers,axis=0)[steps]
    tangent/=np.maximum(1e-10,np.linalg.norm(tangent,axis=1))[:,None]
    normals=tangent[:,::-1]*[-1.,1.]
    n=np.zeros_like(centers)
    n[steps]=normals
    n[steps+1]+=normals
    n[first]*=2
    n[end]*=2
    sq=(n*n).sum(axis=1)
    n/=np.maximum(sq*.5,1e-10)[:,None]
    off=n*w[part,None]/2
    # Four-sided sweep cross sections with positive local-X orientation.
    xy=np.stack((centers+off,centers-off,centers-off,centers+off),axis=1)
    f=ringsym(first,end,steps)
    mat=m[part]
    base=ground(*(xy.reshape(-1,2)+OFFSET).T,pitch).reshape(-1,4)-350
    s=np.where(mat==5,TOP['bike'],TOP['road'])
    relief=np.where(mat==6,.79,.012)
    z=base+s[:,None]+np.column_stack((relief,relief,np.full((len(part),2),-.021)))
    v=np.concatenate((xy,z[:,:,None]),axis=2).reshape(-1,3).astype('f')
    owner=part[f[:,0]//4]
    bad=np.zeros(len(m),bool)
    # Rule out folded caps on pathological short segments and tight turns.
    a,b,c=v[f].transpose(1,0,2).astype(float)
    normal=np.cross(b-a,c-a)
    area=np.linalg.norm(normal,axis=1)
    top=np.all(f%4<2,axis=1)
    bad[owner[(area<1e-7)|(top&(normal[:,2]<=0))]]=True
    bad[part[sq<3]]=True
    # Require all top-face centers and corner samples inside actual serialized decks.
    vtx=v.reshape(-1,4,3)[:,:2].reshape(-1,3)
    xyz=np.vstack((vtx,(a[top]+b[top]+c[top])/3))
    ids=np.r_[np.repeat(part,2),owner[top]]
    zref=ground(*(xyz[:,:2]+OFFSET).T,pitch)-350+np.where(m[ids]==5,TOP['bike'],TOP['road'])
    delta=xyz[:,2]-zref
    residual=delta-np.where(m[ids]==6,.79,.012)
    # Split unusual grade transitions at sub-metre intervals when a narrow strip
    # straddles two terrain facets at a steep angle.
    split=steps[np.unique(np.flatnonzero(np.abs(residual[len(vtx):])>.006)//2)]
    if len(split) and refine:
        cells=xy[split]
        next_cells=xy[split+1]
        extra=[]
        t0=[]
        for ax in (0,1,2):
            for k in (0,1):
                def sample(c):
                    a=c[:,k,:]+OFFSET
                    return a[:,ax] if ax<2 else a[:,0]-a[:,1]
                x0=sample(cells)
                x1=sample(next_cells)
                grid=(np.floor(np.minimum(x0,x1)/pitch)+1)*pitch
                prop=(grid-x0)/np.where(x0!=x1,x1-x0,1.)
                use=(prop>0)&(prop<1)&(x0!=x1)
                extra.append(split[use]);t0.append(prop[use])
        seg=np.concatenate(extra)
        u=np.concatenate(t0)
        all_i=np.r_[np.arange(len(centers)),seg]
        all_t=np.r_[np.zeros(len(centers)),u]
        order=np.lexsort((all_t,all_i))
        all_i,all_t=all_i[order],all_t[order]
        c=centers[all_i].copy()
        mask=all_t>0
        c[mask]+=(centers[all_i[mask]+1]-c[mask])*all_t[mask,None]
        ix=part[all_i]
        close=np.r_[False,(np.linalg.norm(np.diff(c,axis=0),axis=1)<.010)&(ix[1:]==ix[:-1])]
        take=~(mask&(close|(np.roll(close,-1)&np.roll(~mask,-1))))
        return stroke_mesh(data,pitch,(c[take],ix[take]))
    # Very steep interstate embankments can bend across the stripe itself.
    # Keep those few faces visible by a small, measured local grade correction.
    deficit=np.where(m[ids[len(vtx):]]!=6,np.maximum(0,-.008-residual[len(vtx):]),0.)
    correction=np.zeros(len(v))
    np.maximum.at(correction,f[top].ravel(),np.repeat(deficit,3))
    v[:,2]+=correction
    residual[:len(vtx)] += correction.reshape(-1,4)[:,:2].ravel()
    residual[len(vtx):] += correction[f[top]].mean(axis=1)
    bad[ids[((residual<-.010)|(residual>.033))&(m[ids]!=6)]]=True
    with np.load('derived/paving'+('8' if pitch==8 else '')+'.npz') as deck:
        xyz0=deck['v'][:,:2]
        for kind in [0,2]:
            tri=deck['f'][deck['mat']==kind]
            choose=np.flatnonzero((m[ids]==5)==(kind==2))
            tree=sh.STRtree(sh.polygons(xyz0[tri]))
            found,_=tree.query(sh.points(xyz[choose,:2]),predicate='intersects')
            missing=np.ones(len(choose),bool)
            missing[found]=False
            bad[ids[choose[missing]]]=True
            del tree
    # The buried paint key is triangular. Keep square barrier bottoms.
    paint=np.flatnonzero(mat!=6)
    v[paint*4+2,:2]=centers[paint]
    v[paint*4+2,2]=ground(*(centers[paint]+OFFSET).T,pitch)-350+s[paint]-.040
    f[(f%4==3)&(m[owner,None]!=6)]-=1
    valid=np.all(f!=np.roll(f,1,axis=1),axis=1)
    f,owner=f[valid],owner[valid]
    print('mesh',pitch,len(f),'retained',Counter(m[~bad].tolist()),
          'faces',dict(enumerate(np.bincount(m[owner[~bad[owner]]]).tolist())),flush=True)
    return v,f,owner,bad,ids,residual


def markers(d,pitch):
    """Put the mapped mile index on a two-sided greenway post."""
    from street_assets import template
    points=gpd.read_parquet('derived/pois.parquet')
    points=points.loc[points.highway.eq('milestone') &
                      points.name.fillna('').str.contains('Razorback Greenway')]
    corridor=d.loc[d.name.fillna('').str.contains('Razorback Greenway') &
                   d.deck.eq('bike')]
    digits=['abcedf','bc','abdeg','abcdg','bcfg','acdfg','acdefg','abc','abcdefg','abcdfg']
    # Seven separate raised strokes per numeral at most.
    segments=dict(a=(0,.088,.070,.015),b=(.041,.044,.015,.065),c=(.041,-.044,.015,.065),
                  d=(0,-.088,.070,.015),e=(-.041,-.044,.015,.065),f=(-.041,.044,.015,.065),
                  g=(0,0,.070,.015))
    v,f,mat,anchors=[],[],[],[]
    cube,tri=template('box')
    def cuboid(c,x,y,z,m):
        shaped=cube*[x,y,z]
        f.append(tri+8*len(v))
        v.append(c+shaped@axes)
        mat.append(np.full(len(tri),m))
    for item in points.itertuples():
        row=corridor.iloc[corridor.distance(item.geometry).argmin()]
        assert row.geometry.distance(item.geometry)<.01
        k=row.geometry.project(item.geometry)
        start,end=[row.geometry.interpolate(s) for s in
                   (max(0,k-1.6),min(row.geometry.length,k+1.6))]
        u=np.asarray(end.coords[0])-np.asarray(start.coords[0])
        u/=np.linalg.norm(u)
        n=np.array([u[1],-u[0]])
        anchor=np.asarray(item.geometry.coords[0])+n*(row.width_m*.5-.18)
        # Numeral fronts face the approaching riders on both sides.
        axes=np.array([[*n,0],[*u,0],[0,0,1]])
        foot=np.r_[anchor-OFFSET,ground(*anchor,pitch)-350.]
        cuboid(foot+[0,0,.515],.304,.113,1.49,7)
        label=json.loads(item.tags)['distance']
        assert len(label)==2
        for side in [-1,1]:
            for char,x in zip(label,[-.062,.062]):
                for seg in digits[int(char)]:
                    dx,dz,w,h=segments[seg]
                    p=foot+np.array([(x+dx)*side,.058*side,1.054+dz])@axes
                    cuboid(p,w,.008,h,8)
        anchors.append(dict(node=item.osm_id,mile=int(label),way=row.osm_id,
                            shift_m=round(row.width_m*.5-.18,3)))
    assert len(anchors)==8
    return np.vstack(v),np.vstack(f),np.concatenate(mat),anchors


def make(data,d,pitch):
    m,w,oid,lines=data
    xyz,tri,owner,bad,ids,residual=stroke_mesh(data,pitch)
    keep=~bad
    usable=keep[owner]
    idx,faces=np.unique(tri[usable].ravel(),return_inverse=True)
    vf,ff,mf,anchors=markers(d,pitch)
    v=np.vstack((xyz[idx],vf)).astype('f')
    f=np.vstack((faces.reshape(-1,3),ff+len(idx))).astype('i')
    mat=np.r_[m[owner[usable]],mf].astype('i')
    name='corridors'+('8' if pitch==8 else '')
    path=Path('derived/'+name+'.npz')
    np.savez_compressed(path,v=v,f=f,mat=mat,names=NAMES,colors=COLORS)
    v,f,mat,names,colors=read(name)
    assert len(names)==len(NAMES) and np.array_equal(colors,COLORS)
    spans=[]; vols=[]
    pieces=topology(v,f,dimensions=spans,measure=lambda center,span,volume:vols.extend(volume))
    assert pieces==keep.sum()+len(vf)//8
    tri=v[f].astype(float)
    a,b,c=tri.transpose(1,0,2)
    area=np.linalg.norm(np.cross(b-a,c-a),axis=1)*.5
    assert area.min()>0
    retain=keep[ids] & (m[ids]!=6)
    supported=residual[retain]+.012
    assert supported.min()>.001 and supported.max()<.05
    summary={}
    for i in np.unique(m):
        q=keep&(m==i)
        summary[str(NAMES[i])]=dict(solids=int(q.sum()),linear_m=round(float(sh.length(lines[q]).sum()),2),
                     triangle_count=int(np.sum(mat==i)),way_count=len(set(oid[q])))
    result=dict(terrain_pitch_m=pitch,closed_solids=pieces,vertices=len(v),triangles=len(f),
                least_volume_m3=min(vols),min_xyz_span_m=spans[0].min(axis=0).tolist(),
                least_triangle_m2=float(area.min()),pavement_tests=int(keep[ids].sum()),
                paint_sample_min_relief_m=float(supported.min()),paint_sample_max_relief_m=float(supported.max()),
                skipped_strokes=int(bad.sum()),mileposts=anchors,marks=summary,
                source_ways=sorted(set(oid[keep])),npz_bytes=path.stat().st_size)
    print(name,len(v),len(f),pieces,summary,flush=True)
    return result


if __name__=='__main__':
    roads=routes()
    geom=screened(roads)
    summary=[make(geom,roads,p) for p in (32,8)]
    Path('reports/corridors.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n')
