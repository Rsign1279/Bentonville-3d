"""Raise the registered courthouse and museum elevations, stair and awning.

Run after scripts/structures.py. See docs/facade_depth.md for source and scale.
"""
from collections import Counter
import json
from pathlib import Path

import cv2
import shapely as sh
import trimesh as tm
import geopandas as gpd
import laspy
import mapbox_earcut as ear
import numpy as np
from scipy.optimize import least_squares

from ground import ground
from limits import ORIGIN
from realtime_check import topology
from structures import FRONTS

FINISHES = {
    'Limestone': 'ddd5c5', 'Plaster': 'ede6d7', 'Sandstone': 'ad997f',
    'Pilaster': 'c9bfad', 'Bronze': '655b50', 'Slate': '3b4b52',
    'Red brick': 'a6533e', 'Red enamel': 'b92b29', 'Canvas': 'ffffff',
    'Museum white': 'f5f1e6', 'Red letters': 'c8252e', 'Porcelain sign': 'fffdf5',
    'Striped shade': 'ffffff',
    'Entry stair': 'c7bba5', 'Iron': '403e3c', 'Raised letters': 'f9f0d9',
    'Cafe signboard': '27343c', 'Court plaque': 'b1a79b', 'Date plaque': 'ccb48f',
}
POLYS = []
TRIS = []
MATS = []
COUNTS = Counter()
REPORT = {}


def scan():
    # Retain only the corridor around the registered fronts, in memory.
    samples = []
    with laspy.open('raw/lidar/391000_4025000.laz') as cloud:
        for block in cloud.chunk_iterator(500000):
            x, y, z = map(np.asarray, (block.x, block.y, block.z))
            mask = ((x > 391525) & (x < 391665) & (y > 4025925) & (y < 4025980)
                    & ~np.asarray(block.withheld).astype(bool)
                    & ~np.isin(np.asarray(block.classification), [7, 18]))
            samples.append(np.column_stack([x[mask], y[mask], z[mask]]))
    return np.vstack(samples)


def solid(v, f, material, category):
    global offset
    POLYS.append(v)
    TRIS.append(f + offset)
    MATS.append(np.full(len(f), list(FINISHES).index(material), dtype=np.int32))
    offset += len(v)
    COUNTS[category] += 1


def prism(points, point_to_xyz, lo, hi, material, category):
    """Sweep a simple polygon between two parallel planes, stitching every edge."""
    pts = np.array(points, dtype=float)
    size = len(pts)
    cap = ear.triangulate_float64(pts, np.array([size], 'uint32')).reshape(-1, 3).astype(int)
    assert len(cap) == size - 2
    i = np.arange(size)
    j = (i + 1) % size
    if (pts[i, 0]*pts[j, 1] - pts[j, 0]*pts[i, 1]).sum() < 0:
        i, j = j, i
    walls = np.column_stack((i,j,j+size,i,j+size,i+size)).reshape(-1,3)
    f = np.vstack((cap[:,::-1], cap + size, walls))
    v = np.vstack([point_to_xyz(*pts.T, k) for k in (lo, hi)])
    a, b, c = (v[f] - v[0]).transpose(1,0,2)
    if np.sum(a*np.cross(b,c-a)) < 0:
        f = f[:,::-1]
    solid(v, f, material, category)


class Front:
    def __init__(self, row, scan_points):
        name, start, end = FRONTS[row.identifier]
        self.name = name
        self.pt = np.array(start)-ORIGIN[:2]
        axis = np.subtract(end, start)
        self.length = np.linalg.norm(axis)
        self.t = axis/self.length
        self.n = np.array([self.t[1], -self.t[0]])
        self.z = row.grade_z - ORIGIN[2]
        self.h = 409.65-row.grade_z
        if name == 'walmart_museum':
            self.h = 14.5
        self.scale = self.h/(660 if name == 'courthouse' else 600)
        xy = scan_points[:,:2]-start
        self.returns = xy@self.t, xy@self.n, scan_points[:,2]-row.grade_z

    def world(self, along, depth, height):
        a,d,h = np.broadcast_arrays(along, depth, height)
        xy = self.pt + a[:,None]*self.t + d[:,None]*self.n
        return np.column_stack((xy, h+self.z))

    def chart(self, x, y, out):
        return self.world(x*self.length/1200, out, self.h - y*self.scale)

    def band(self, h):
        self.h, self.scale = h, h/600

    def panel(self, pts, depth, mat, group):
        # A small embed avoids an exposed back face at the wall plane.
        prism(pts, self.chart, -.027, depth, mat, group)

    def rect(self, x, y, w, h, depth, mat, group):
        self.panel([(x,y),(x+w,y),(x+w,y+h),(x,y+h)],depth,mat,group)

    def arc(self, cx, cy, r, w, base, depth, group):
        angles = np.linspace(0, np.pi, 33)
        def ring(radius):
            return np.c_[cx+radius*np.cos(angles), cy-radius*np.sin(angles)].tolist()
        ro, ri = r+w*.5, r-w*.5
        pts = ([[cx+ro,base]]+ring(ro)+[[cx-ro,base],[cx-ri,base]]
               +ring(ri)[::-1]+[[cx+ri,base]])
        self.panel(pts, depth, 'Plaster', group)

    def strut(self, p, q, width, depth, mat, category):
        d = np.subtract(q,p)
        n = width*.5*np.array([d[1],-d[0]])/np.linalg.norm(d)
        self.panel([p+n,q+n,q-n,p-n],depth,mat,category)


def steps(front):
    # In the USGS cloud, step returns describe a nearly linear flight
    # between two landings. Recover the envelope independently of the artwork.
    s, d, h = front.returns
    core = ((s>6)&(s<18)&(d>3.2)&(d<6.6)&(np.abs(h-(4.2-.389*d))<.18))
    t0,t1 = np.quantile(s[core], [.007,.993])
    rear, toe = np.quantile(d[core], [0,.997])
    assert core.sum() > 200 and 9.7 < t1-t0 < 12.5
    a,b = least_squares(lambda q:q[0]+q[1]*d[core]-h[core], [4.2,-.389],
                         loss='soft_l1', f_scale=.035).x
    rms = np.mean((a+b*d[core]-h[core])**2)**.5
    assert rms < .08
    # Count the 14 marching horizontal ledges in the project elevation.
    # The first forms the landing, the last descends to the pavement.
    n = 14
    run = np.linspace(rear,toe,n)
    levels = a+b*run
    corners = front.world(np.repeat([t0,t1],2),np.tile([0,toe],2),0)
    lowest = min(ground(*(corners[:,:2]+ORIGIN[:2]).T, p).min() for p in (8,32))-350-front.z
    base = min(levels[-1],lowest)-.4
    profile = [(-.04,base),(-.04,levels[0])]
    for k,t in enumerate(run):
        profile += [(t,levels[k]), (t,levels[k+1] if k<n-1 else base)]
    prism(profile, lambda x,y,u:front.world(u,x,y),t0,t1,'Entry stair','court stair flight')
    # Returns to either side rise well above the treads. Use these to
    # reconstruct the sloping stone cheek and the block at the foot.
    cheeks=[]
    for side,edge in [(-1,t0),(1,t1)]:
        flanks=((s-edge)*side>-.17)&((s-edge)*side<.95)&(d>3.15)&(d<6.8)
        upper=flanks&(d<5.4)&(abs(h-(a+b*d)-.87)<.26)
        end=flanks&(d>5.48)&(abs(h-3.12)<.18)
        assert upper.sum()>10 and end.sum()>6
        rail=float(np.median(h[upper]-a-b*d[upper]))
        crown=float(np.median(h[end]))
        join=(crown-a-rail)/b
        out=float(np.quantile(s[upper|end],.975 if side>0 else .025))
        inside=edge-side*.08
        arc=[(-.032,base+.02),(-.032,a+b*rear+rail),(rear,a+b*rear+rail),
             (join,crown),(toe+.035,crown),(toe+.035,base+.02)]
        assert rear<join<toe
        prism(arc,lambda x,y,u:front.world(u,x,y),min(inside,out),max(inside,out),
              'Sandstone','court stair cheek')
        cheeks.append(dict(flight_points=int(upper.sum()),block_points=int(end.sum()),
                           rise_m=rail,end_grade_m=crown,span_m=[inside,out]))
    REPORT['stair'] = dict(cheeks=cheeks,samples=int(core.sum()), residual_rms_m=rms,
                           span_m=[t0,t1], along_normal_m=run.tolist(),
                           top_navd88_m=(levels+front.z+ORIGIN[2]).tolist(),
                           base_navd88_m=base+front.z+ORIGIN[2])


def canopy(front):
    s,d,h=front.returns
    keep=((s>10.5)&(s<25.41)&(d>.04)&(d<1.8)&(np.abs(h-(3.18-.46*d))<.23))
    lo,hi = np.quantile(s[keep], [.004,.996])
    reach = np.quantile(d[keep],.992)
    def error(q):
        return q[0]+q[1]*d[keep]+q[2]*(s[keep]-lo)-h[keep]
    a,b,c=least_squares(error,[3.18,-.45,.01],loss='soft_l1',f_scale=.04).x
    rms=np.mean(error([a,b,c])**2)**.5
    assert rms<.11 and keep.sum()>125 and 1.2<reach<1.65
    # A sloped sheet and valance meet across the full measured span.
    def surf(x,y,k):
        return front.world(x,y,a+b*y+c*(x-lo)+k)
    prism([(lo,-.03),(hi,-.03),(hi,reach),(lo,reach)],surf,-.095,0,'Striped shade','museum awning')
    prism([(lo+.004,reach-.037),(hi-.004,reach-.037),(hi-.004,reach+.012),
           (lo+.004,reach+.012)],surf,-.21,-.022,'Canvas','museum awning')
    # Repeat the observed narrow red-and-cream canvas across a single
    # atlas. Height is constant in the texture so the valance aligns.
    from PIL import Image
    cloth = np.empty((32,2048,3),np.uint8)
    cloth[:]=[255,253,245]
    cloth[:,np.arange(2048)%32<16]=[200,37,46]
    Image.fromarray(cloth).save('master/finishes/canvas.png')
    REPORT['awning'] = dict(samples=int(keep.sum()),residual_rms_m=rms,span_m=[lo,hi],
                            projection_m=reach, plane=[a,b,c],grade_navd88_m=front.z+350)


def lettering(p, x, y, w, h, threshold, depth, red=False):
    """Trace high-contrast text in the original project art. Keep counters open."""
    image=cv2.imread(f'master/finishes/{p.name}.png',cv2.IMREAD_GRAYSCALE)
    mask=image[2*y:2*(y+h),2*x:2*(x+w)]>threshold
    if red:
        mask=~mask
    contours,tree=cv2.findContours(mask.astype(np.uint8),cv2.RETR_CCOMP,
                                   cv2.CHAIN_APPROX_SIMPLE)
    def ring(i):
        return (contours[i][:,0,:]+.5)*.5+[x,y]
    for i,shape in enumerate(contours):
        if tree[0,i,3]>=0 or cv2.contourArea(shape)<10:
            continue
        holes=[ring(j) for j in np.where(tree[0,:,3]==i)[0] if len(contours[j])>=3]
        glyph=sh.Polygon(ring(i),holes).buffer(0).simplify(.38)
        for piece in sh.get_parts(glyph):
            if piece.area<.8:
                continue
            obj=tm.creation.extrude_polygon(piece,height=depth+.021,engine='earcut')
            assert obj.is_volume
            v=p.chart(obj.vertices[:,0],obj.vertices[:,1],obj.vertices[:,2]-.021)
            solid(v,obj.faces[:,::-1],'Red letters' if red else 'Raised letters',p.name+' lettering')


def court(p):
    # Pixel coordinates in courthouse.py, registered to the exact west plane.
    def window(x,y,w,h,count=3):
        for u in [x-3, x+w]:
            p.rect(u,y-4,3,h+7,.096,'Plaster','court sash')
        p.rect(x-.12,y-4.12,w+.24,4.12,.087,'Plaster','court sash')
        p.rect(x-.12,y+h,w+.24,3.12,.128,'Plaster','court sill')
        for k in range(1,count):
            p.rect(x+w*k/count-2.5,y+.1,5,h-.2,.061,'Pilaster','court muntin')
        if count==1:
            for f in ([.25,.63] if h>50 else [.5]):
                p.rect(x+.1,y+h*f,w-.2,3,.053,'Plaster','court muntin')
    for left in [0,930]:
        for y,h in [(87,18),(113,8)]:
            p.rect(left+1,y,268,h,.235,'Limestone','court ledge')
        for y,h in [(143,139),(360,147),(574,45)]:
            for top in [y-12,y+h+5]:
                p.rect(left+31,top,208,7,.176,'Limestone','court ledge')
            for k in range(3):
                window(left+43+k*66,y,50,h,1)
    # The texture's bottom course sits under the local DEM. Omit it.
    for x,y,w,h in [(249,42,702,13),(255,108,690,8),(255,324,690,12),
                    (1,543,241,13),(958,543,241,13)]:
        p.rect(x,y,w,h,.256,'Limestone','court ledge')
    for cx in range(270,931,132):
        p.rect(cx-10,117,19,205,.157,'Pilaster','court pilaster')
        for w,y,h in [(26,116,9),(22,316,7)]:
            p.rect(cx-w/2,y,w,h,.209,'Limestone','court pilaster')
        if 270<cx<930:
            p.rect(cx-12,3,24,38.9,.139,'Pilaster','court pilaster')
            p.rect(cx-15,.2,30,4.8,.214,'Limestone','court pilaster')
    for cx in [336,468,600,732,864]:
        for r,w,d in [(48,4,.146),(16,2.6,.089)]:
            p.arc(cx,188,r,w,232,d,'court fanlight')
        for k in range(7):
            a=k*np.pi/6
            ray=np.array([np.cos(a),-np.sin(a)])
            p.strut([cx,188]+ray*16,[cx,188]+ray*47,2.2,.062,'Plaster','court fanlight')
        for x in [cx-32,cx+32]:
            p.rect(x-.9,189,1.8,43,.047,'Pilaster','court fanlight')
        p.rect(cx-50,233,100,6,.185,'Limestone','court ledge')
        if cx!=600:
            window(cx-46,247,92,66)
    for cx in [336,864]:
        window(cx-43,393,86,116)
        p.rect(cx-49,514,98,6,.168,'Limestone','court ledge')
        # Omit projected trim underneath the new stair flight.
        if cx==864:
            window(cx-43,576,86,45)
    for cx in [468,600,732]:
        p.arc(cx,442,50,6,550,.225,'court arcade')
        p.rect(cx-2,437,4,95,.089,'Bronze','court door')
        p.rect(cx-35,456,70,4,.069,'Bronze','court door')
        p.panel([(cx-10,382),(cx+10,382),(cx+7,399),(cx-7,399)],.279,'Plaster','court keystone')
    for cx in [402,534,666,798]:
        p.rect(cx-20,439,40,10,.182,'Limestone','court pier')
        for k in range(5):
            p.rect(cx-16,451+k*17,32,16,.131,'Pilaster','court pier')
    # Opaque boards mask the raster lettering, including the low-resolution
    # mipmapped edge, so the relief remains legible from oblique directions.
    p.rect(256,55.4,688,54.6,.045,'Court plaque','court signboard')
    p.rect(548,6,104,34,.043,'Date plaque','court signboard')
    for x,y,w,h,t in [(275,60,650,46,231),(530,7,140,30,234)]:
        lettering(p,x,y,w,h,t,.087)
    steps(p)


def museum(p):
    # The wall UVs change height at the ends of the 10th and 13th
    # segments. Keep raised elements inside the shorter roof at each seam.
    def sash(x,y,w,h,tint):
        for u in [x,x+w-5]:
            p.rect(u,y,5,h,.097,tint,'museum sash')
        for top in [y,y+h-6]:
            p.rect(x+4.92,top+.08,w-9.84,5.84,.074,tint,'museum sash')
        p.rect(x+5,y+h*.49,w-10,4,.06,tint,'museum muntin')
        p.rect(x+w/2-1.5,y+6,3,h-12,.05,tint,'museum muntin')
        p.rect(x-5,y+h,w+10,7,.138,'Sandstone','museum sill')
        p.rect(x-5,y-10,w+10,8,.142,'Limestone','museum lintel')
    for x0,x1,band in [(0,514,14.5),(572,685,13),(744,1200,10)]:
        p.band(band)
        for y,h,d,mat in [(2,13,.19,'Sandstone'),(16,5,.11,'Plaster'),(39,6,.083,'Red brick')]:
            finish='Museum white' if x0>=572 else 'Plaster'
            if y==39 and x0==0:
                p.rect(1,y,209,h,d,finish,'museum cornice')
                p.rect(498,y,15,h,d,finish,'museum cornice')
            else:
                p.rect(x0+1,y,x1-x0-2,h,d,finish,'museum cornice')
        for x in range(x0+11,x1-11,19):
            if x0==0 and x<207:
                p.rect(x+2,24,9,11,.069,'Plaster','museum corbel')
    for x,y,h in [(3,47,14.5),(528,47,14.5),(744,47,10),(1180,47,10)]:
        p.band(h)
        p.rect(x,y,15,552,.144,'Red brick' if x<548 else 'Museum white','museum pier')
    p.band(14.5)
    for y in [80,224]:
        for i in range(5):
            sash(49+i*96,y,63,103,'Plaster')
    p.band(13)
    p.arc(642.5,135,47,5,186,.072,'museum lunette')
    sash(593,230,99,103,'Plaster')
    p.band(10)
    for i in range(4):
        sash(782+i*103,100,66,136,'Plaster')
    for x,w,y,h,mat in [(26,496,409,14.5,'Slate'),(565,154,379,13,'Iron'),(760,418,408,10,'Plaster')]:
        p.band(h)
        p.rect(x+7,y+33,w-14,5,.075,mat,'museum transom')
        for i in range(1,8):
            p.rect(x+i*w/8-2,y+6,4,579-y,.091,mat,'museum storefront')
        for i in [3,4]:
            p.rect(x+i*w/8+8,524,w/8-16,3,.134,'Sandstone','museum pull')
    for x,y,w,h,band,mat in [(18,353,509,10,14.5,'Limestone'),(571.6,359,147,9,13,'Limestone'),
                             (756,258,427,9,10,'Limestone'),(24,410,500,7,14.5,'Sandstone'),
                             (747,279,444,3,10,'Plaster'),(747,359,444,3,10,'Plaster')]:
        p.band(band)
        p.rect(x,y,w,h,.162,mat,'museum fascia')
    p.band(14.5)
    p.rect(24,364.5,500,55,.047,'Cafe signboard','museum signboard')
    p.band(10)
    p.rect(743,273.5,452,110,.047,'Porcelain sign','museum signboard')
    for x,y,w,h,t,band in [(750,293,438,61,145,10),(26,366,496,41,160,14.5)]:
        p.band(band)
        lettering(p,x,y,w,h,t,.089,red=band==10)
    canopy(p)


def contact(v, f, mat, names):
    """Check each piece against the saved vertical facade or the measured valance seam."""
    component = np.repeat(np.arange(len(POLYS)), [len(p) for p in POLYS])
    supported = set()
    supports = {}
    with np.load('derived/structures.npz') as mesh, np.load('derived/ground32.npz') as terrain:
        labels = mesh['labels'].tolist()
        faces, verts, ids = mesh['f'], mesh['v'], mesh['mat']
        for name, p, e in FRONTS.values():
            tangent = np.subtract(e,p)
            length = np.linalg.norm(tangent)
            tangent /= length
            normal = np.array([tangent[1], -tangent[0]])
            wall = verts[faces[ids == len(terrain['tiles'])+labels.index(name)]].reshape(-1,3)
            u = (wall[:,:2]+ORIGIN[:2]-p)@tangent
            stations, group = np.unique(u,return_inverse=True)
            upper = np.full(stations.shape,-np.inf)
            lower = np.full(stations.shape,np.inf)
            np.maximum.at(upper,group,wall[:,2])
            np.minimum.at(lower,group,wall[:,2])
            rel = v[:,:2] + ORIGIN[:2] - p
            x, d = rel@tangent, rel@normal
            inside = ((d<-.008)&(d>-.06)&(x>0)&(x<length)&
                      (v[:,2]<np.interp(x,stations,upper))&
                      (v[:,2]>np.interp(x,stations,lower)))
            attached = np.unique(component[inside])
            supports[name] = len(attached)
            supported.update(attached)
    valance = np.unique(component[f[mat==names.tolist().index('Canvas')]])
    assert len(valance)==1 and set(range(len(POLYS)))-supported==set(valance)
    coords = v[component==valance[0]]
    _,p,e = FRONTS['w211198877']
    t = np.subtract(e,p)/np.linalg.norm(np.subtract(e,p))
    uv = coords[:,:2]+ORIGIN[:2]-p
    u,d = uv@t,uv@np.array([t[1],-t[0]])
    awning=REPORT['awning']
    a,b,c=awning['plane']
    lo,hi=awning['span_m']
    inset = awning['grade_navd88_m']+a+b*d+c*(u-lo)-coords[:,2]-ORIGIN[2]
    seam = ((u>lo)&(u<hi)&(d>0)&(d<awning['projection_m'])&
            (inset>.005)&(inset<.09))
    assert np.count_nonzero(seam)>=2
    return dict(wall_contact_solids=supports, valance_seam_vertices=int(seam.sum()),
                minimum_seam_inset_m=float(inset[seam].min()))


def main():
    global offset
    offset=0
    rows=gpd.read_parquet('derived/modeled.parquet').set_index('identifier',drop=False)
    cloud=scan()
    for key,build in [('w577226262',court),('w211198877',museum)]:
        front=Front(rows.loc[key],cloud)
        build(front)
    v=np.vstack(POLYS).astype('f')
    f=np.vstack(TRIS).astype('i')
    mat=np.concatenate(MATS)
    names=np.array(list(FINISHES))
    colors=np.array([list(bytes.fromhex(x)) for x in FINISHES.values()],'uint8')
    active,index=np.unique(mat,return_inverse=True)
    # All ornaments use the same absolute front coordinates on both grids.
    for postfix in ('','8'):
        file=Path(f'derived/facade_depth{postfix}.npz')
        np.savez(file,v=v,f=f,mat=index.astype('i'),names=names[active],colors=colors[active])
        with np.load(file) as data:
            assert topology(data['v'],data['f'])==len(POLYS)
            assert data['colors'].shape==(data['mat'].max()+1,3)
            assert data['mat'].shape==(len(data['f']),)
    mins=np.minimum.reduceat(v,np.r_[0,np.cumsum([len(p) for p in POLYS])[:-1]])
    maxs=np.maximum.reduceat(v,np.r_[0,np.cumsum([len(p) for p in POLYS])[:-1]])
    assert ((maxs-mins)>0).all()
    assert len(v)==len(np.unique(v,axis=0))
    a,b,c = v[f].astype(float).transpose(1,0,2)
    area = np.linalg.norm(np.cross(b-a,c-a),axis=1)/2
    REPORT['attachment'] = contact(v,f,mat,names)
    REPORT.update(min_triangle_m2=float(area.min()), solids=len(POLYS),vertices=len(v),triangles=len(f),
                  min_xyz_extent_m=(maxs-mins).min(axis=0).tolist(),counts=dict(COUNTS))
    Path('reports/facade_depth.json').write_text(json.dumps(REPORT,indent=2)+'\n')
    print(REPORT)


if __name__=='__main__':
    main()
