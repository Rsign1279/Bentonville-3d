"""Check the GLB itself with no source data or external image dependencies."""
from collections import defaultdict
import csv
import hashlib
import io
import json
from pathlib import Path
import struct
import sys

import numpy as np
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
import trimesh


def topology(v,f, footings=None, dimensions=None,measure=None):
    """Check every oriented edge and the signed volume of every connected solid."""
    f = f.astype(np.int64)
    assert f.min()>=0 and f.max()<len(v) and np.isfinite(v).all()
    head = f.ravel()
    tail = np.roll(f,-1,axis=1).ravel()
    pairs = 2*(np.minimum(head,tail)*len(v)+np.maximum(head,tail))+(head>tail)
    pairs.sort()
    assert len(pairs)%2==0 and (pairs[::2]%2==0).all()
    assert (pairs[1::2]-pairs[::2]==1).all() and np.diff(pairs[::2]).min()>0
    graph = coo_matrix((np.ones(len(head),dtype=np.uint8),(head,tail)),shape=(len(v),len(v)))
    count, labels = connected_components(graph,directed=False)
    # Measure every connected part, including the small marking and trim solids.
    # Integrate relative to a local point to avoid cancellation in thin shells.
    bounds=np.full((count,3),np.inf)
    upper=np.full((count,3),-np.inf)
    np.minimum.at(bounds,labels,v)
    np.maximum.at(upper,labels,v)
    spans=upper-bounds
    assert (spans>0).all()
    if dimensions is not None:
        dimensions.append(spans)
    vols=np.zeros(count)
    for k in range(0,len(f),100000):
        face=f[k:k+100000]
        ids=labels[face[:,0]]
        tri=v[face]-bounds[ids,None,:]
        cross=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        assert np.linalg.norm(cross,axis=1).min()>0
        vols += np.bincount(ids,weights=np.sum(tri[:,0]*cross,axis=1)/6,minlength=count)
    assert (vols>0).all(),(vols.min(),count)
    if measure is not None:
        measure((bounds+upper)/2,spans,vols)
    if footings is not None:
        # Lowest elevation vertex on each connected structure.
        order = np.argsort(v[:,1],kind="stable")
        _,first = np.unique(labels[order],return_index=True)
        footings.append(v[order[first]])
    return int(count)


def support(terrain,footings,trees):
    """Compare instance anchors and building bases with the GLB lattice."""
    x,z,north = terrain[:,0],terrain[:,1],-terrain[:,2]
    x0,y0 = x.min(),north.min()
    ix,jy = ((x-x0)/32).astype(int),((north-y0)/32).astype(int)
    sample = np.full((jy.max()+1,ix.max()+1),-np.inf)
    np.maximum.at(sample,(jy,ix),z)

    def interpolated(points):
        x,y = (points[:,0].astype(float)-x0)/32,(-points[:,2].astype(float)-y0)/32
        i,j = np.floor(x).astype(int),np.floor(y).astype(int)
        u,w = x-i,y-j
        value = ((1-np.maximum(u,w))*sample[j,i] + np.minimum(u,w)*sample[j+1,i+1] +
                 np.maximum(u-w,0)*sample[j,i+1] + np.maximum(w-u,0)*sample[j+1,i])
        assert np.isfinite(value).all()
        return value
    foundation_depth = interpolated(footings)-footings[:,1]
    tree_error = np.abs(interpolated(trees)-trees[:,1])
    assert foundation_depth.min()>.349 and tree_error.max()<.001
    return {"building_bases_sampled":len(footings),
            "minimum_depth_at_sample_m":float(foundation_depth.min()),
            "max_tree_anchor_error_m":float(tree_error.max())}


def validate(path, inventory=None):
    """If requested, emit world-metre dimensions of all connected parts."""
    if inventory is not None:
        inventory.writerow(['layer','node','instance','part','center_e_m','center_n_m','center_z_m',
                            'east_west_m','north_south_m','height_m','volume_m3'])
    def measurements(group, node, transforms=None):
        if inventory is None:
            return None

        def emit(centers,spans,volumes):
            # The scene uses Y up and south along Z. Convert back to the
            # local east/north/up system for the tabulation.
            if transforms is None:
                cases=[(-1,0.,np.ones(3))]
            else:
                cases=((i,tr,sc) for i,(tr,sc) in enumerate(zip(*transforms)))
            for instance,t,s in cases:
                points=centers*s+t
                ranges=spans*s
                size=volumes*np.prod(s)
                assert (size>0).all() and (ranges>0).all()
                for part,((e,h,south),(dx,dz,dy),volume) in enumerate(zip(points,ranges,size)):
                    inventory.writerow([group,node,instance,part,
                                        f'{e:.4f}',f'{-south:.4f}',f'{h:.4f}',
                                        f'{dx:.6f}',f'{dy:.6f}',f'{dz:.6f}',f'{volume:.9g}'])
        return emit
    p = Path(path)
    raw = p.read_bytes()
    magic,version,size,n,chunk = struct.unpack_from("<4sIII4s",raw)
    assert (magic,version,size,chunk)==(b"glTF",2,len(raw),b"JSON") and size<95_000_000
    doc = json.loads(raw[20:20+n].decode("utf-8"))
    trimesh.exchange.gltf.validate(doc)
    bsize,chunk = struct.unpack_from("<I4s",raw,20+n)
    blob = memoryview(raw)[28+n:]
    assert bsize==len(blob) and chunk==b"BIN\0" and doc["buffers"]==[{"byteLength":bsize}]
    views = []
    for view in doc["bufferViews"]:
        start = view.get("byteOffset",0)
        end = start+view["byteLength"]
        assert start%4==0 and 0<=start<end<=len(blob)
        views.append(blob[start:end])
    accessors = []
    for acc in doc["accessors"]:
        component = {5123:"<u2",5125:"<u4",5126:"<f4"}[acc["componentType"]]
        columns = {"VEC3":3,"VEC2":2,"SCALAR":1}[acc["type"]]
        arr = np.frombuffer(views[acc["bufferView"]],dtype=component).reshape(-1,columns)
        assert len(arr)==acc["count"] and np.isfinite(arr).all()
        if "min" in acc:
            assert np.array_equal(arr.min(axis=0),acc["min"]) and np.array_equal(arr.max(axis=0),acc["max"])
        accessors.append(arr)
    for source in doc["images"]:
        assert "uri" not in source
        with Image.open(io.BytesIO(views[source["bufferView"]])) as image:
            image.load()
            assert image.format in ("JPEG","PNG") and image.mode=="RGB"
    terrain_pts,terrain_tri = [],[]
    used_images = set()
    closed,faces = defaultdict(int),defaultdict(int)
    spans = defaultdict(list)
    instances = 0
    footings,tree_positions = [],[]
    west=[]
    offset = 0
    nodes = doc["scenes"][doc["scene"]]["nodes"]
    assert sorted(nodes)==list(range(len(doc["nodes"])))
    for node_idx in nodes:
        node = doc["nodes"][node_idx]
        group = node["extras"]["group"]
        prims = doc["meshes"][node["mesh"]]["primitives"]
        points,triangles,starts = [],[],{}
        if group=="trees":
            attrs = node["extensions"]["EXT_mesh_gpu_instancing"]["attributes"]
            tr,sc = accessors[attrs["TRANSLATION"]],accessors[attrs["SCALE"]]
            assert tr.shape==sc.shape and (sc>0).all()
            instances += len(tr)
            tree_positions.append(tr)
        for primitive in prims:
            attr = primitive["attributes"]
            key = attr["POSITION"]
            v = accessors[key]
            f = accessors[primitive["indices"]].reshape(-1,3)
            assert len(v) and len(f) and f.min()>=0 and f.max()<len(v)
            assert all(len(accessors[i])==len(v) for i in attr.values())
            if "NORMAL" in attr:
                normals = accessors[attr["NORMAL"]]
                assert np.allclose(np.linalg.norm(normals,axis=1),1.,atol=1e-5)
                if group=="terrain":
                    assert normals[:,1].min()>0
            material = doc["materials"][primitive["material"]]["pbrMetallicRoughness"]
            for name in ("baseColorTexture","metallicRoughnessTexture"):
                if name in material:
                    idx = doc["textures"][material[name]["index"]]["source"]
                    assert 0<=idx<len(doc["images"])
                    used_images.add(idx)
                    uv = accessors[attr["TEXCOORD_0"]]
                    sampler = doc["samplers"][doc["textures"][material[name]["index"]]["sampler"]]
                    if sampler["wrapS"]!=10497:
                        if doc["materials"][primitive["material"]]["name"] in ("courthouse","walmart_museum"):
                            # Surveyed elevations extend below grade. Validate
                            # the clamp sampler and the bounded foundation band.
                            assert sampler['wrapS']==sampler['wrapT']==33071
                            assert -.02<=uv[:,0].min() and uv[:,0].max()<=1.02
                            assert -1e-5<=uv[:,1].min() and uv[:,1].max()<=1.25
                        else:
                            assert 0<=uv.min() and uv.max()<=1
            faces[group] += len(f)
            if group=="terrain":
                terrain_pts.append(v)
                terrain_tri.append(f.astype(np.int64)+offset)
                offset += len(v)
            else:
                if key not in starts:
                    starts[key] = sum(map(len,points))
                    points.append(v)
                triangles.append(f.astype(np.int64)+starts[key])
        if group!="terrain":
            v,f = np.vstack(points),np.vstack(triangles)
            if group=="landmarks":
                # Restore vertices across UV seams and material boundaries.
                v,remap = np.unique(v,axis=0,return_inverse=True)
                f = remap[f]
            transforms=(tr,sc) if group=='trees' else None
            if group=='west_ground':west.append(v)
            closed[group] += topology(v,f,
                footings if group in ("buildings","landmarks","infill","clarendon","bcc_shell","west") else None,
                spans[group],measurements(group,node_idx,transforms))
    v,remap = np.unique(np.vstack(terrain_pts),axis=0,return_inverse=True)
    closed["terrain"] = topology(v,remap[np.vstack(terrain_tri)],dimensions=spans["terrain"],measure=measurements("terrain",-1))
    assert len(west)==1 and closed["west"]==1
    placement = support(np.vstack([v,*west]),np.vstack(footings),np.vstack(tree_positions))
    assert len(used_images)==len(doc["images"])
    # Separate user-facing loader, independent of our buffer decoder. The
    # reader exposes base meshes and does not expand GPU instances.
    scene = trimesh.load_scene(p,process=False)
    loaded = int(sum(len(g.faces) for g in scene.geometry.values()))
    assert loaded==sum(faces.values()), (loaded,faces)
    report = dict(bytes=size,sha256=hashlib.sha256(raw).hexdigest(),schema="glTF 2.0",
                  nodes=len(nodes),embedded_images=len(used_images),tree_instances=instances,
                  closed_solids=dict(closed),min_span_east_up_south_m={k:np.vstack(rows).min(axis=0).tolist() for k,rows in spans.items()},triangles=dict(faces),trimesh_faces=loaded,placement=placement)
    print(report,flush=True)
    return report


if __name__=="__main__":
    import argparse
    cli=argparse.ArgumentParser()
    cli.add_argument('file',nargs='?',default='realtime/Bentonville.glb')
    cli.add_argument('--dimensions',type=Path)
    args=cli.parse_args()
    if args.dimensions:
        if args.dimensions.suffix.lower()!='.csv':
            cli.error('Specify a CSV destination')
        with args.dimensions.open('w',newline='') as out:
            validate(args.file, csv.writer(out,lineterminator='\n'))
    else:
        validate(args.file)
