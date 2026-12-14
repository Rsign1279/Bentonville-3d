"""Closed procedural forms in the project's local east, north, up frame."""
from functools import lru_cache
from math import cos,sin,pi
from collections import defaultdict
import numpy as np
from ground import ground

FACES=np.array([(0,2,1),(0,3,2),(4,5,6),(4,6,7),(0,1,5),(0,5,4),(1,2,6),(1,6,5),(2,3,7),(2,7,6),(3,0,4),(3,4,7)])
CORNERS=np.array([(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)])*.5

@lru_cache(None)
def sphere(n):
    import trimesh as tm
    s=tm.creation.icosphere(subdivisions=0 if n<=5 else 1 if n<=10 else 2)
    return s.vertices.view(np.ndarray),s.faces.view(np.ndarray)

@lru_cache(None)
def cylinder(n):
    a=np.arange(n)*2*pi/n
    v=np.column_stack((np.tile(np.cos(a),2),np.tile(np.sin(a),2),np.repeat([-.5,.5],n)))
    f=[]
    for i in range(n):
        j=(i+1)%n
        f.extend([(i,j,j+n),(i,j+n,i+n)])
        if 0<i<n-1:f.extend([(0,j,i),(n,n+i,n+j)])
    return v,np.array(f)

def basis(p,q):
    a,b=np.asarray(p,float),np.asarray(q,float)
    d=b-a
    length=np.linalg.norm(d)
    assert length>1e-6,(p,q)
    e=d/length
    s=abs(e[0])+abs(e[1])
    t=np.array([-e[1],e[0],0.]) if s>1e-8 else np.array([1.,0,0])
    t/=np.linalg.norm(t)
    return (a+b)/2,np.array([t,np.cross(e,t),d])

class Model:
    def __init__(self,pitch=32):
        self.pitch=pitch
        self.parts=defaultdict(list)
        self.materials={}

    def ground(self,x,y):
        return float(ground(x+391000,y+4025000,self.pitch)-350)

    def mat(self,name,hex,rough=.65,metal=0,glow=0,pattern=None):
        color=str(hex).lstrip('#')
        if len(color)==3:color=''.join(c*2 for c in color)
        assert len(color)==6 and 0<=rough<=1 and 0<=metal<=1 and glow>=0,(name,color)
        bytes.fromhex(color)
        m=dict(color=color,rough=rough,metal=metal,glow=glow,pattern=pattern)
        assert self.materials.setdefault(name,m)==m,(name,m,self.materials[name])
        return name

    def put(self,mat,v,f):
        if mat not in self.materials:self.mat(mat,mat)
        self.parts[mat].append((v,f))

    def box(self,mat,center,size,angle=0):
        assert min(size)>0,(mat,center,size)
        v=CORNERS*size
        if angle:
            c,s=cos(angle),sin(angle)
            v=v@np.array([[c,s,0],[-s,c,0],[0,0,1.]])
        self.put(mat,v+center,FACES)

    def beam(self,mat,p,q,width,height=None):
        if height is None:height=width
        c,b=basis(p,q)
        assert min(width,height)>0
        self.put(mat,(CORNERS*[width,height,1])@b+c,FACES)

    def rod(self,mat,p,q,r,n=10):
        c,b=basis(p,q)
        v,f=cylinder(n)
        assert r>0
        self.put(mat,(v*[r,r,1])@b+c,f)

    def ball(self,mat,center,radii,n=8):
        v,f=sphere(n)
        assert np.min(radii)>0
        self.put(mat,v*radii+center,f)

    def mesh(self,mat,vertices,faces):
        v=np.asarray(vertices,float)
        f=np.array([(row[0],row[j],row[j+1]) for row in faces for j in range(1,len(row)-1)])
        a,b,c=(v[f]-v[0]).transpose(1,0,2)
        if (a*np.cross(b,c)).sum()<0:f=f[:,::-1]
        self.put(mat,v,f)

    def slab(self,mat,xy,z0,z1):
        from shapely.geometry import Polygon
        import trimesh as tm
        p=xy if hasattr(xy,'exterior') else Polygon(xy)
        assert z1>z0 and p.is_valid and p.area>0
        geo=tm.creation.extrude_polygon(p,z1-z0,engine='earcut')
        self.put(mat,np.asarray(geo.vertices)+[0,0,z0],np.asarray(geo.faces))

    def text(self,mat,text,center,height,angle=0):
        # Extrude the vector outlines of the DejaVu Sans Condensed Bold glyphs.
        from matplotlib.textpath import TextPath
        from matplotlib.font_manager import FontProperties
        from shapely import Polygon, GeometryCollection, get_parts
        import trimesh as tm
        shape=TextPath((0,0),text,prop=FontProperties(family='DejaVu Sans',weight='bold'))
        area=GeometryCollection()
        for line in shape.to_polygons():
            area=area.symmetric_difference(Polygon(line).buffer(0))
        l,b,r,t=area.bounds
        c,s=cos(angle),sin(angle)
        for p in get_parts(area):
            if p.area<1e-7:continue
            geo=tm.creation.extrude_polygon(p,.075*(t-b),engine='earcut')
            v=(np.asarray(geo.vertices)-[(l+r)/2,(t+b)/2,.0375*(t-b)])*(height/(t-b))
            self.put(mat,v@np.array([[c,s,0],[0,0,1],[s,-c,0]])+center,np.asarray(geo.faces))

    def batches(self):
        for name,parts in self.parts.items():
            off=np.cumsum([0]+[len(v) for v,_ in parts])
            vertices=np.concatenate([v for v,_ in parts]).astype('<f4')
            faces=np.concatenate([f+k for (_,f),k in zip(parts,off)]).astype('<u4')
            yield name,vertices,faces
