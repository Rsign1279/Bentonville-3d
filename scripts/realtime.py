"""Generate the self-contained Y-up glTF preview with the 32 m terrain lattice."""
import io
import json
from pathlib import Path
import struct

import geopandas as gpd
import mapbox_earcut
import numpy as np
from PIL import Image
import shapely as sh
import trimesh

from ground import ground
from limits import ORIGIN
import street_assets
import facade_uv

TARGET = Path("realtime/Bentonville.glb")
PITCH = 32
UV_SPAN = 1024
TEXELS = 512
EDGE = 3
INSTANCE = "EXT_mesh_gpu_instancing"


def yup(v):
    x, y, z = v.T
    return np.column_stack((x, z, -y))


class Glb:
    def __init__(self):
        self.data = bytearray()
        self.doc = dict(
            asset=dict(version="2.0", generator="Bentonville GIS export",
                       copyright="© OpenStreetMap contributors (ODbL 1.0, https://www.openstreetmap.org/copyright). Microsoft Global ML Building Footprints (CDLA Permissive 2.0). Arkansas GIS Office, USGS 3DEP, USDA/USGS NAIP. Tree instances derived from Meta and World Resources Institute (2024) High Resolution Canopy Height Maps, source imagery © 2016 Maxar, CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). See SOURCES.md for full credits and changes."),
            scene=0, scenes=[dict(name="Bentonville, Arkansas", nodes=[])],
            extras=dict(origin=ORIGIN, horizontal_crs="EPSG:26915", vertical_datum="NAVD88",
                        metres_per_unit=1, axes=["East", "Up", "South"]),
            nodes=[], meshes=[], materials=[], accessors=[], bufferViews=[], textures=[], images=[],
            samplers=[dict(magFilter=9729,minFilter=9987,wrapS=33071,wrapT=33071)])

    def append(self, key, item):
        self.doc[key].append(item)
        return len(self.doc[key])-1

    def view(self, data, **options):
        start = len(self.data)
        self.data.extend(data)
        self.data.extend(bytes(-len(self.data)%4))
        return self.append("bufferViews",dict(buffer=0,byteOffset=start,byteLength=len(data),**options))

    def array(self, a, *, index=False):
        a = np.asarray(a)
        if index:
            assert a.min() >= 0
            a = a.ravel().astype("<u2" if a.max()<65535 else "<u4")
            kind, code = "SCALAR", (5123 if a.itemsize==2 else 5125)
            bounds = {}
        else:
            assert a.ndim == 2 and a.shape[1] in (2,3) and np.isfinite(a).all()
            a = a.astype("<f4")
            kind, code = f"VEC{a.shape[1]}", 5126
            bounds = {"min":a.min(axis=0).tolist(),"max":a.max(axis=0).tolist()}
        view = self.view(a.tobytes(), target=34963 if index else 34962)
        return self.append("accessors",dict(bufferView=view,componentType=code,count=len(a),type=kind,**bounds))

    def material(self, name, rgb, rough=.85, metal=0., pixels=None):
        props = dict(baseColorFactor=[*np.power(np.array(rgb)/255.,2.2).tolist(),1.],
                     metallicFactor=metal, roughnessFactor=rough)
        if pixels is not None:
            file = io.BytesIO()
            Image.fromarray(pixels).save(file,format="JPEG",quality=87,subsampling=0,optimize=True)
            image = self.append("images",dict(name=name,mimeType="image/jpeg",bufferView=self.view(file.getvalue())))
            texture = self.append("textures",dict(sampler=0,source=image))
            props["baseColorTexture"] = dict(index=texture)
        return self.append("materials",dict(name=name,pbrMetallicRoughness=props))

    def cladding(self, name, rgb, finish):
        """Share the procedural PBR sheets across facade color variants."""
        if len(self.doc["samplers"])==1:
            self.append("samplers",dict(magFilter=9729,minFilter=9987,wrapS=10497,wrapT=10497))
            self.panels = {}
        if finish not in self.panels:
            textures = []
            root = Path("master/finishes")
            for suffix in (".jpg","_r.png"):
                with Image.open(root/(finish+suffix)) as source:
                    img = source.convert("RGB").resize((512,512),Image.Resampling.LANCZOS)
                file = io.BytesIO()
                if suffix==".jpg":
                    img.save(file,format="JPEG",quality=90,subsampling=0)
                    mime = "image/jpeg"
                else:
                    zero = Image.new("L",img.size)
                    Image.merge("RGB",(zero,img.convert("L"),zero)).save(file,format="PNG")
                    mime = "image/png"
                source = self.append("images",dict(name=finish+suffix,mimeType=mime,bufferView=self.view(file.getvalue())))
                textures.append(self.append("textures",dict(source=source,sampler=1)))
            self.panels[finish] = textures
        diffuse,roughness = self.panels[finish]
        idx = self.material(name,rgb,rough=1.)
        pbr = self.doc["materials"][idx]["pbrMetallicRoughness"]
        pbr["baseColorTexture"] = dict(index=diffuse)
        pbr["metallicRoughnessTexture"] = dict(index=roughness)
        return idx

    def primitive(self,v,f,mat,uv=None,normals=None,repeat=False):
        assert f.ndim==2 and f.shape[1]==3 and f.max()<len(v)
        attrs = dict(POSITION=self.array(yup(v)))
        if uv is not None:
            assert len(v)==len(uv)
            if not repeat:
                assert uv.min()>=-1e-5 and uv.max()<=1.00001
            attrs["TEXCOORD_0"] = self.array(uv if repeat else uv.clip(0,1))
        if normals is not None:
            attrs["NORMAL"] = self.array(yup(normals))
        return dict(attributes=attrs,indices=self.array(f,index=True),material=mat,mode=4)

    def add(self, name, primitives, group, **options):
        mesh = self.append("meshes",dict(name=name,primitives=primitives))
        node = self.append("nodes", dict(name=name,mesh=mesh,extras={"group":group},**options))
        self.doc["scenes"][0]["nodes"].append(node)

    def write(self, output):
        self.doc["buffers"] = [dict(byteLength=len(self.data))]
        trimesh.exchange.gltf.validate(self.doc)
        doc = json.dumps(self.doc,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode("utf-8")
        doc += b" "*(-len(doc)%4)
        total = 12+8+len(doc)+8+len(self.data)
        if total >= 95_000_000:
            raise ValueError(f"GLB exceeds 95 MB ({total} bytes)")
        with output.open("wb") as file:
            file.write(struct.pack("<4sIII4s",b"glTF",2,total,len(doc),b"JSON"))
            file.write(doc)
            file.write(struct.pack("<I4s",len(self.data),b"BIN\0"))
            file.write(self.data)


def subset(v, f):
    idx, remap = np.unique(f.ravel(),return_inverse=True)
    return v[idx], remap.reshape(-1,3), idx


class Imagery:
    """Regular tiles for terrain and roofs. Pack seam-spanning roofs separately."""

    def __init__(self, model):
        self.model = model
        self.tiles = {}
        self.materials = {}
        self.sheets = []
        self.x = self.y = self.step = 0

    def add(self, key):
        path = Path("master/tiles")/f"{key[0]}_{key[1]}.jpg"
        with Image.open(path) as img:
            arr = np.asarray(img.convert("RGB").resize((TEXELS,TEXELS),Image.Resampling.LANCZOS))
        self.tiles[key] = arr
        mat = self.model.material(f"Ortho {key[0]} E {key[1]} N",(255,255,255),pixels=arr)
        # Water and directly tagged road widths are encoded in the roughness raster.
        rough = path.with_name(path.stem+"_r.png")
        with Image.open(rough) as channel:
            gray = channel.convert("L").resize((TEXELS,TEXELS),Image.Resampling.BILINEAR)
        file = io.BytesIO()
        zero = Image.new("L",gray.size)
        Image.merge("RGB",(zero,gray,zero)).save(file,format="PNG")
        image = self.model.append("images",dict(name="Roughness "+path.stem,mimeType="image/png",
                                                 bufferView=self.model.view(file.getvalue())))
        texture = self.model.append("textures",dict(sampler=0,source=image))
        pbr = self.model.doc["materials"][mat]["pbrMetallicRoughness"]
        pbr["metallicRoughnessTexture"] = dict(index=texture)
        pbr["roughnessFactor"] = 1.
        self.materials[key] = mat
        return mat

    def roof(self, xy):
        """Regular tile UVs or an exact 2 m crop from adjacent aerial tiles."""
        p, q = xy.min(axis=0), xy.max(axis=0)
        key = tuple((np.floor(p/UV_SPAN)*UV_SPAN).astype(int))
        if key in self.tiles and np.all(q-np.asarray(key)<=UV_SPAN):
            uv = (xy-key)/UV_SPAN
            uv[:,1] = 1-uv[:,1]
            return self.materials[key], uv
        a,b = (np.floor(p/2)-EDGE).astype(int)
        w,h = (np.ceil(q/2)+EDGE-[a,b]).astype(int)
        size = 1024
        assert max(w,h)<=size
        if self.x+w>size:
            self.x, self.y, self.step = 0, self.y+self.step, 0
        if not self.sheets or self.y+h>size:
            self.sheets.append(np.zeros((size,size,3),dtype="uint8"))
            self.x = self.y = self.step = 0
        patch = self.sheets[-1][self.y:self.y+h,self.x:self.x+w]
        for ix in range(a//512, (a+w-1)//512+1):
            for iy in range(b//512, (b+h-1)//512+1):
                offx, offy = ix*512, iy*512
                u1,u2 = max(offx,a),min(offx+512,a+w)
                v1,v2 = max(offy,b),min(offy+512,b+h)
                tile = self.tiles.get((2*offx,2*offy))
                if tile is not None:
                    patch[b+h-v2:b+h-v1,u1-a:u2-a] = tile[offy+512-v2:offy+512-v1, u1-offx:u2-offx]
        uv = np.column_stack((xy[:,0]/2-a+self.x, b+h-xy[:,1]/2+self.y))/size
        self.x += w
        self.step = max(self.step,h)
        return -len(self.sheets),uv

    def finish(self):
        for i, sheet in enumerate(self.sheets):
            self.materials[-1-i] = self.model.material(f"Roof seam sheet {i+1}",(255,255,255),pixels=sheet)


def terrain(model, imagery):
    with np.load("derived/ground32.npz") as data:
        v,f,mat,tiles = (data[key] for key in ("v","f","mat","tiles"))
        nf = int(data["nf"])
    a,b,c = v[f[:nf]].transpose(1,0,2)
    normals = np.zeros_like(v)
    n = np.cross(b-a,c-a)
    assert n[:,2].min()>0
    for i in range(3):
        np.add.at(normals,f[:nf,i],n)
    normals /= np.maximum(1e-6,np.linalg.norm(normals,axis=1,keepdims=True))
    for i,(x,y) in enumerate(tiles):
        surface = imagery.add((int(x),int(y)))
        pts, idx, src = subset(v,f[mat==i])
        uv = (pts[:,:2]+ORIGIN[:2]-[x,y])/UV_SPAN
        uv[:,1] = 1-uv[:,1]
        model.add(f"Terrain {x} E {y} N",[model.primitive(pts,idx,surface,uv,normals[src])],"terrain")
    pts,idx,_ = subset(v,f[mat==len(tiles)])
    earth = model.material("Cut earth",(124,102,78))
    model.add("Terrain skirt and base",[model.primitive(pts,idx,earth)],"terrain")
    return dict(terrain_tiles=len(tiles), terrain_triangles=len(f))


def cap_mesh(polygon):
    """Retain holes, boundary vertices and exact winding after conversion to float32."""
    pts = []
    ends = []
    for ring in (polygon.exterior,*polygon.interiors):
        coords = np.array(ring.coords)[:-1,:2]
        pts.extend(coords)
        ends.append(len(pts))
    xy = np.array(pts)
    stop = np.array(ends,dtype="uint32")
    # Earcut is fast on ordinary buildings. Constrained Delaunay preserves
    # collinear vertices where ear clipping would otherwise simplify a ring.
    cap = mapbox_earcut.triangulate_float64(xy,stop).reshape(-1,3).astype("i")
    expected = len(xy) + 2*len(ends) - 4
    if len(cap)!=expected:
        triangles = sh.get_parts(sh.constrained_delaunay_triangles(polygon))
        triangles = sh.get_coordinates(sh.orient_polygons(triangles)).reshape(-1,4,2)[:,:3]
        lookup = {tuple(p):j for j,p in enumerate(xy)}
        cap = np.array([[lookup[tuple(p)] for p in tri] for tri in triangles],"i")
    a,b,c = xy[cap].transpose(1,0,2)
    areas = (b[:,0]-a[:,0])*(c[:,1]-a[:,1])-(b[:,1]-a[:,1])*(c[:,0]-a[:,0])
    assert len(cap)==expected and areas.min()>0 and np.isclose(areas.sum()/2,polygon.area)
    i = np.arange(len(xy))
    j = i+1
    j[stop-1] = [0,*ends[:-1]]
    walls = np.column_stack((i,j,j+len(xy), i,j+len(xy),i+len(xy))).reshape(-1,3)
    return xy,cap+len(xy),np.vstack((walls,cap[:,::-1]))


def facade(kind):
    # Use a single class-dependent swatch in the absence of facade surveys.
    return {
        "house": (215,201,179), "detached": (215,201,179),
        "residential": (198,176,147), "apartments": (175,136,108),
        "commercial": (196,178,155), "industrial": (191,194,189),
        "warehouse": (201,206,209), "school": (175,113,87),
        "retail": (198,183,161), "office": (177,184,185),
        "hotel": (207,181,161), "church": (204,182,166)
    }.get(str(kind),(196,187,171))


def buildings(model, imagery, table):
    styles = json.loads(Path("derived/styles.json").read_text())
    active = table.loc[table.top_z.notna() & table.base_z.notna() & (table.top_z>table.base_z)]
    if "height" in active:
        active = active.loc[active.height>0]
    assert active.crs.to_epsg()==26915 and len(active)
    # The old BCC is replaced by a dedicated survey shell and assemblies.
    active = active.loc[active.identifier!='w751973534']
    selected = active.identifier.isin(styles)
    special = landmarks(model,active.loc[selected],styles)
    active = active.loc[~selected]
    local = sh.transform(active.geometry.array,lambda a: (a-ORIGIN[:2]).astype("f").astype(float))
    local = sh.orient_polygons(sh.make_valid(sh.remove_repeated_points(local)))
    assert all(p.geom_type=="Polygon" and p.is_valid for p in local)
    coords, parent = sh.get_coordinates(local,return_index=True)
    z = ground(*(coords+ORIGIN[:2]).T,PITCH)
    terrain_min = np.full(len(active),np.inf)
    np.minimum.at(terrain_min,parent,z)
    base = np.minimum(active.base_z.to_numpy(),terrain_min-.35)-ORIGIN[2]
    top = active.top_z.to_numpy()-ORIGIN[2]
    assert (base<top).all()
    # The master supplies relief samples. Keep its triangulation including
    # concavities, courtyards and all interior height changes at survey sites.
    with np.load("derived/structures.npz") as master:
        shape,faces=master["v"],master["f"]
    limits=np.maximum.accumulate(faces[:,0])
    groups = {}
    varied=0
    for lo,hi,info,geom in zip(base,top,active.itertuples(),local):
        if info.measured_roof:
            i=int(info.v0)
            n=int(info.n_roof)
            a,b=np.searchsorted(limits,[i,i+2*n])
            f=faces[a:b]-i
            assert f.min()==0 and f.max()==2*n-1
            section=shape[i:i+2*n].copy()
            xy=section[:n,:2].astype(float)
            # A few coarse cells dip below the footprint corners.
            bottom=min(lo,ground(*(xy+ORIGIN[:2]).T,PITCH).min()-.35-ORIGIN[2])
            section[n:,2]=bottom
            roof_faces=f.max(axis=1)<n
            cap,side=f[roof_faces],f[~roof_faces]
            if np.ptp(section[:n,2])>.001:
                varied+=1
        else:
            xy,cap,side=cap_mesh(geom)
            section=np.column_stack((np.tile(xy,(2,1)),np.repeat([lo,hi],len(xy))))
        mat,uv = imagery.roof(xy+ORIGIN[:2])
        group = groups.setdefault(mat,dict(pos=[],uv=[],kind=[],grade=[],roof=[],wall=[],n=0))
        group["pos"].append(section)
        group["uv"].append(np.tile(uv,(2,1)))
        family = 1 if info.type in ('retail','hotel','commercial','school','apartments','church','office') else (
            2 if info.type in ('industrial','hangar','warehouse') else
            3 if geom.area>850 else 0)
        group["kind"].append(np.full(len(side),family,dtype=np.uint8))
        group["grade"].append(np.full(len(section),info.grade_z-ORIGIN[2]))
        group["roof"].append(cap+group["n"])
        group["wall"].append(side+group["n"])
        group["n"] += 2*len(xy)
    imagery.finish()
    masonry = [model.cladding("Facade and footing",rgb,finish) for finish,rgb in [
        ("siding",(234,225,209)),("brick",(211,157,125)),("metal",(187,203,206)),("concrete",(214,202,186))]]
    triangles = 0
    for key,g in groups.items():
        pos = np.vstack(g["pos"])
        roof,wall = np.vstack(g["roof"]),np.vstack(g["wall"])
        triangles += len(roof)+len(wall)
        kind = np.concatenate(g["kind"])
        mat = imagery.materials[key] if key<0 else key
        upper = model.primitive(pos,roof,mat,np.vstack(g["uv"]))
        tex=facade_uv.chart(pos,wall,np.concatenate(g["grade"]))
        attrs=dict(POSITION=upper["attributes"]["POSITION"],TEXCOORD_0=model.array(tex))
        sides=[dict(attributes=attrs,indices=model.array(wall[kind==i],index=True),material=masonry[i],mode=4)
               for i in np.unique(kind)]
        model.add(f"Buildings {mat}",[upper,*sides],"buildings")
    return dict(buildings=len(active)+selected.sum().item(), footprint_rows=len(table),
                landmark_solids=len(special),landmark_triangles=sum(special.values()),special=special,
                building_triangles=triangles+sum(special.values()),
                ordinary_roofs_with_relief=varied, roof_sheets=len(imagery.sheets),
                foundation_depth_m=float((terrain_min-ORIGIN[2]-base).min()),
                roofs_below_all_sampled_corners=int((top+ORIGIN[2]<=terrain_min).sum()))


def furniture(model):
    v,f,mat = street_assets.assemble(PITCH)
    items = []
    for index,(name,rgb,metal,rough) in enumerate((
        ("Powder coat",(61,69,65),.45,.65), ("Timber",(151,97,64),0.,.84),
        ("Galvanized steel",(164,174,175),.67,.51), ("Lamp glass",(223,220,178),0.,.22),
        ("Black housing",(33,36,36),.19,.72), ("Square bed",(105,112,70),0.,.76),
        ("Fountain rim",(195,191,169),0.,.67), ("Winter profile",(53,73,46),0.,.75),
        ("Signal green",(34,96,74),0.,.22), ("Signal amber",(123,80,31),0.,.22),
        ("Signal red",(158,48,34),0.,.22))):
        pts,tri,_ = subset(v,f[mat==index])
        items.append(model.primitive(pts,tri,model.material(name,rgb,rough,metal)))
    model.add("Street assets",items,"furniture")
    return dict(furniture_triangles=len(f))


def trees(model):
    with np.load("derived/full_trees.npz") as data:
        xy,h = data["v"][:,:2].astype(float),data["h"].ravel().astype(float)
        r,c = data["r"].ravel(),data["c"].ravel()
    assert len(xy)==len(h) and np.isfinite(h).all() and h.min()>0
    observations = len(h)
    if len(h)>160000:
        # Preserve the highest source observation in progressively coarser bins.
        order = np.argsort(-h,kind="stable")
        for pitch in (8,12,16,20,24,32,48,64):
            cell = np.floor(xy[order]/pitch).astype(int)
            _,first = np.unique(cell,axis=0,return_index=True)
            if len(first)<=160000:
                break
        chosen = np.sort(order[first])
    else:
        chosen = np.arange(len(h))
    xy = xy[chosen]
    h,r,c = h[chosen],r[chosen],c[chosen]
    pos = np.column_stack((xy,ground(*(xy+ORIGIN[:2]).T,PITCH)-ORIGIN[2]))
    model.doc["extensionsUsed"] = model.doc["extensionsRequired"] = [INSTANCE]
    bark = model.material("Bark",(102,78,55))
    variant = np.mod((xy[:,0]*29+xy[:,1]*7).astype(int),3)
    variant[c>0] = 3
    trunk = trimesh.creation.cylinder(radius=.06,height=.56,sections=5)
    trunk.apply_translation([0,0,.24])
    for typ,color in enumerate(((84,115,53),(69,102,55),(109,131,65),(57,93,58))):
        select = variant==typ
        if not select.any():
            continue
        if typ==3:
            crown = trimesh.creation.cone(radius=1,height=.82,sections=8)
            crown.apply_translation([0,0,.18])
        else:
            crown = trimesh.creation.icosphere(subdivisions=1)
            crown.vertices *= np.random.default_rng(569+typ).uniform(.82,1.11,(len(crown.vertices),1))
            crown.apply_scale([1.,1.,.39/np.max(crown.vertices[:,2])])
            crown.apply_translation([0,0,.61])
        leaf = model.material("Needleleaf" if typ==3 else f"Broadleaf {typ+1}",color,rough=.94)
        components = [model.primitive(np.asarray(part.vertices),np.asarray(part.faces),mat,
                                    normals=part.vertex_normals if mat==leaf else None)
                      for part,mat in ((trunk,bark),(crown,leaf))]
        attrib = dict(TRANSLATION=model.array(yup(pos[select])),SCALE=model.array(np.column_stack((r[select],h[select],r[select]))))
        model.add(f"Canopy {typ+1}",components,"trees",extensions={INSTANCE:dict(attributes=attrib)})
    return dict(tree_observations=observations,tree_instances=len(h))


def landmarks(model,rows,styles):
    """Retain each special structure from the master and reset foundation depth."""
    with np.load("derived/structures.npz") as data:
        v,f,mat,uv,labels = (data[k] for k in ("v","f","mat","uv","labels"))
    roof = dict(grey=(138,142,145), dark=(74,73,70), silver=(188,194,194),
                peel=(196,127,119), copper=(193,195,189), white=(222,222,216), gravel=(176,170,161), glass=(105,142,157))
    tile_count = len(np.load("derived/ground32.npz")["tiles"])
    facade_uv.rechart(v,f,uv,mat,labels,tile_count)
    limits = np.maximum.accumulate(f[:,0])
    materials = {}
    counts = {}
    for row in rows.itertuples():
        style = styles[row.identifier]
        start = int(row.v0)
        n = int(row.n_roof)
        stop = start+2*n
        a,b = np.searchsorted(limits,[start,stop])
        triangles = f[a:b]-start
        assert triangles.min()==0 and triangles.max()==2*n-1
        points = v[start:stop].copy()
        floor_z = ground(*(points[:n,:2]+ORIGIN[:2]).T,PITCH).min()-.35-ORIGIN[2]
        points[n:,2] = np.minimum(points[n:,2],floor_z)
        components = []
        for idx in np.unique(mat[a:b]):
            assert idx>=tile_count
            label = str(labels[idx-tile_count])
            if row.identifier=='w1002587034' and label=='roof_dark':
                label='roof_peel'
            selected = mat[a:b]==idx
            face = triangles[selected]
            custom = label in ("courthouse","walmart_museum")
            panel = label==row.identifier
            if label not in materials:
                pixels = None
                if label.startswith("roof_"):
                    rgb = roof[label.removeprefix("roof_")]
                elif label=="base":
                    rgb = (106,98,79)
                elif custom:
                    with Image.open(Path("master/finishes")/(label+".png")) as image:
                        pixels = np.asarray(image.convert("RGB").resize((1024,512),Image.Resampling.LANCZOS))
                    rgb = (255,255,255)
                else:
                    rgb = list(bytes.fromhex(style["hex"].lstrip("#")))
                is_metal = label in ("roof_copper","roof_silver")
                if panel:
                    finish = style["facade"].split("_")[0]
                    materials[label] = model.cladding(label,rgb,finish)
                else:
                    materials[label] = model.material(label,rgb,.42 if is_metal else .84,.23 if label=="roof_copper" else .48 if is_metal else 0,pixels)
            if custom or panel:
                xyz = points[face].reshape(-1,3)
                tex = uv[a:b][selected].reshape(-1,2).copy()
                if custom:
                    # The projected front extends below the street. Keep the
                    # negative chart V at those vertices for correct interpolation.
                    # The GLB sampler clamps only after interpolation.
                    old_z=v[start:stop,2][face].ravel()
                    floor=tex[:,1]<0
                    scale=tex[floor,1]/(old_z[floor]-(row.grade_z-ORIGIN[2]))
                    tex[floor,1]+=(xyz[floor,2]-old_z[floor])*scale
                tex[:,1] = 1-tex[:,1]
                # Index the joined position and UV tuples. Keep discontinuities at seams.
                chart,remap=np.unique(np.column_stack([xyz,tex]),axis=0,return_inverse=True)
                components.append(model.primitive(chart[:,:3],remap.reshape(-1,3),materials[label],chart[:,3:],repeat=True))
            else:
                xyz,tri,_ = subset(points,face)
                components.append(model.primitive(xyz,tri,materials[label]))
        model.add(style["name"],components,"landmarks")
        counts[row.identifier] = int(b-a)
    return counts


def main():
    from realtime_check import validate
    model = Glb()
    imagery = Imagery(model)
    report = {}
    for func,args in [(terrain,(imagery,)),(buildings,(imagery,gpd.read_parquet("derived/modeled.parquet"))),
                      (furniture,()),(trees,())]:
        report.update(func(model,*args))
        print(func.__name__,len(model.data),"binary bytes",flush=True)
    from depth import layers, pack
    report['added_layers']={key:pack(model,key) for key in layers()}
    report['buildings_before_infill']=report['buildings']
    for layer in ('infill','bcc_shell','clarendon','west'):
        report['buildings']+=report['added_layers'][layer]['solids']
        report['building_triangles']+=report['added_layers'][layer]['triangles']
    report['outlying_buildings']=report['added_layers']['west']['solids']
    report['city_buildings']=report['buildings']-report['outlying_buildings']
    model.doc['extras']['lamp_centres_ENU_m']=json.loads(Path('reports/streetscape.json').read_text())['lights']
    for m in model.doc['materials']:
        if m['name'] in ('Lamp glass','Diffuser'):
            m['emissiveFactor']=[.45,.35,.19]
    print(report,flush=True)
    TARGET.parent.mkdir(exist_ok=True)
    temp = Path("derived/Bentonville.candidate.glb")
    model.write(temp)
    report["readback"] = validate(temp)
    temp.replace(TARGET)
    Path("reports/realtime.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    main()
