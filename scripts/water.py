"""Close mapped water polygons against the exact triangulated terrain."""
from pathlib import Path
import json
import numpy as np
import geopandas as gpd
import rasterio as rio
from rasterio.features import geometry_mask
from rasterio.windows import from_bounds
import shapely as sh
import trimesh
from limits import ORIGIN
from ground import ground

OUTPUT = Path("derived")
O = np.array(ORIGIN)
LIFT, DEPTH = 0.025, 0.10  # visualization offsets, not measured water depths


def sample_color(src, shape):
    inside = shape.buffer(-1)
    poly = inside if inside.area > 0.5 else shape
    win = from_bounds(*poly.bounds, src.transform).round_offsets().round_lengths()
    rgb = src.read(window=win)
    mask = geometry_mask([poly], out_shape=rgb.shape[1:],
                         transform=src.window_transform(win), invert=True)
    pixels = rgb[:, mask]
    valid = pixels[:, np.any(pixels > 0, axis=0)]
    assert valid.size, shape.bounds
    return np.median(valid, axis=1)


def palette(rgb, intermittent):
    # Six color classes along the observed luminance distribution, one separate
    # class for features tagged intermittent, plus a dark edge material.
    wet = ~intermittent
    order = np.flatnonzero(wet)[np.argsort(rgb[wet] @ [.2126,.7152,.0722])]
    groups = np.array_split(order, 6) + [np.flatnonzero(intermittent)]
    labels = np.zeros(len(rgb), dtype=np.uint16)
    for i, ids in enumerate(groups):
        labels[ids] = i
    colors = [np.median(rgb[ids],axis=0) for ids in groups]
    colors.append(np.percentile(rgb[wet], 5, axis=0))
    names = [f'Water tone {i+1}' for i in range(6)] + ['Intermittent basin', 'Water bank']
    return labels, np.rint(colors).astype('u1'), np.array(names)


def census():
    water = gpd.read_parquet(OUTPUT/'water.parquet')
    buildings = gpd.read_parquet(OUTPUT/'buildings.parquet')
    assert water.crs.to_epsg()==buildings.crs.to_epsg()==26915
    wet = sh.union_all(water.geometry.array)
    ids = sh.STRtree(buildings.geometry.array).query(wet, predicate='intersects')
    # A centimetre at the wall prevents coincident faces in the renderer.
    mask = sh.union_all(sh.buffer(buildings.geometry.array[ids], .01))
    # Merge submillimetric bevels introduced by buffering before float32 export.
    polygons = sh.get_parts(sh.set_precision(wet.difference(mask), .002))
    assert sh.is_valid(polygons).all() and np.all(sh.area(polygons) > 0)
    dry = np.array([json.loads(r).get('intermittent')=='yes' for r in water.tags])
    intermittent = sh.intersects(polygons, sh.union_all(water.geometry.array[dry]))
    with rio.open(OUTPUT/'ortho.tif') as src:
        assert src.crs.to_epsg()==26915
        rgb = np.array([sample_color(src, p) for p in polygons])
    labels, colors, names = palette(rgb, intermittent)
    source_coverage = sh.area(sh.intersection(water.geometry.array, sh.union_all(polygons)))
    assert np.all(source_coverage > 0)
    plan = sh.get_coordinates(sh.oriented_envelope(polygons)).reshape(-1, 5, 2)
    lengths = np.linalg.norm(np.diff(plan,axis=1), axis=2)
    assert lengths.min() > 0
    assert not sh.intersects(polygons[:,None], np.asarray(buildings.geometry.array[ids])[None,:]).any()
    stats = dict(positive_source_overlaps=int(np.count_nonzero(source_coverage)),
                 shortest_plan_width_m=float(lengths.min()), longest_plan_length_m=float(lengths.max()),
                 modeling_thickness_m=LIFT + DEPTH,
                 osm_parts=len(water), osm_ids=int(water.osm_id.nunique()),
                 area_before_union_m2=float(water.area.sum()),
                 area_after_union_m2=wet.area, overlapping_buildings=len(ids),
                 clipped_plan_m2=float(sh.area(polygons).sum()),
                 intermittent_parts=int(dry.sum()), output_shells=len(polygons),
                 top_offset_m=LIFT, lower_offset_m=-DEPTH,
                 palette=dict(zip(names.tolist(), colors.tolist())))
    return polygons, labels, colors, names, stats


def skin(poly, pitch):
    # Split the footprint along every edge of the ground triangles. Matching
    # diagonals are SW to NE on the local elevation lattice used by ground().
    x0,y0,x1,y1 = poly.bounds
    ix,iy = np.meshgrid(np.arange(np.floor(x0/pitch), np.ceil(x1/pitch)),
                        np.arange(np.floor(y0/pitch), np.ceil(y1/pitch)))
    sw = np.column_stack([ix.ravel(),iy.ravel()]) * pitch
    corners = sw[:,None,:] + pitch*np.array([[0,0],[1,0],[1,1],[0,1]])
    tiles = sh.polygons(corners[:, [[0,1,2],[0,2,3]]].reshape(-1,3,2))
    sh.prepare(poly)
    tiles = tiles[sh.intersects(poly,tiles)]
    cut = sh.intersection(tiles,poly)
    tris = sh.get_parts(sh.constrained_delaunay_triangles(cut))
    xyz = sh.get_coordinates(tris).reshape(-1,4,2)[:,:3,:]
    xy = (xyz - O[:2]).astype('f')
    pts, idx = np.unique(xy.reshape(-1,2),axis=0,return_inverse=True)
    f = idx.reshape(-1,3)
    a,b,c = pts[f].astype(float).transpose(1,0,2)
    det = (b[:,0]-a[:,0])*(c[:,1]-a[:,1])-(c[:,0]-a[:,0])*(b[:,1]-a[:,1])
    f[det<0] = f[det<0,::-1]
    f = f[det!=0]
    assert len(f)
    return pts,f


def solid(poly, pitch):
    pts, f = skin(poly, pitch)
    n = len(pts)
    height = ground(*(pts.astype(float)+O[:2]).T, pitch)-O[2]
    v = np.vstack((np.column_stack((pts,height+LIFT)),
                   np.column_stack((pts,height-DEPTH)))).astype('f')
    edge = np.vstack([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]])
    key = np.sort(edge, axis=1)
    order = np.argsort(key[:,0]*n+key[:,1])
    pairs = np.all(key[order[1:]]==key[order[:-1]],axis=1)
    a,b = edge[order[~(np.r_[pairs,False] | np.r_[False,pairs])]].T
    faces = np.vstack((f,f[:,::-1]+n,np.column_stack((b,a,a+n)),
                       np.column_stack((b,a+n,b+n)))).astype('i')
    mesh = trimesh.Trimesh(v,faces,process=False)
    assert mesh.is_watertight and mesh.is_winding_consistent and mesh.is_volume
    assert mesh.area_faces.min()>0 and mesh.euler_number==2-2*len(poly.interiors)
    assert np.all(mesh.face_normals[:len(f),2]>0)
    area = mesh.volume/(LIFT+DEPTH)
    assert np.isclose(area,poly.area,rtol=0.0005,atol=.005)
    return v,faces,len(f),mesh.volume,mesh.area_faces.min()


def emit(polygons, labels, colors, names, pitch):
    verts, faces, materials, tops = [],[],[],[]
    size = 0
    min_area, volume = np.inf, 0.
    for idx, poly in enumerate(polygons):
        try:
            v,f,n,vol,a = solid(poly,pitch)
        except Exception:
            print('Shell',idx,'pitch',pitch,'bounds',poly.bounds,flush=True)
            raise
        m = np.full(len(f),len(colors)-1,dtype=np.uint16)
        m[:n] = labels[idx]
        verts.append(v)
        faces.append(f+size)
        tops.append(f[:n]+size)
        materials.append(m)
        volume += vol
        min_area = min(min_area,a)
        size += len(v)
    v,f,m = np.vstack(verts),np.vstack(faces),np.concatenate(materials)
    assert np.isfinite(v).all() and len(f)==len(m)
    assert np.unique(f).size==len(v)
    a,b,c = v[np.vstack(tops)].astype(float).transpose(1,0,2)
    checks = np.vstack([a,b,c,(a+b)/2,(b+c)/2,(c+a)/2,(a+b+c)/3])
    gap = checks[:,2]+O[2]-ground(*(checks[:,:2]+O[:2]).T,pitch)
    assert gap.min()>.02 and gap.max()<.03
    path = OUTPUT/('water.npz' if pitch==32 else 'water8.npz')
    np.savez_compressed(path,v=v,f=f,mat=m,colors=colors,names=names)
    with np.load(path) as saved:
        for k,x in zip(['v','f','mat','colors','names'],[v,f,m,colors,names]):
            assert np.array_equal(saved[k],x)
    check = trimesh.Trimesh(v, f, process=False)
    shells = check.split(only_watertight=False)
    extents = np.array([shell.extents for shell in shells])
    assert len(shells) == len(polygons) and check.is_volume and extents.min() > 0
    assert all(shell.is_volume for shell in shells)
    result = dict(vertices=len(v),triangles=len(f),top_triangles=len(a),
                  minimum_xyz_extents_m=extents.min(axis=0).tolist(),
                  min_face_m2=float(min_area),volume_m3=float(volume),
                  watertight_consistently_wound_positive_shells=len(polygons),
                  surface_probes=len(checks),clearance_range_m=[float(gap.min()),float(gap.max())],
                  bytes=path.stat().st_size)
    print(path,result,flush=True)
    return result


if __name__=='__main__':
    polygons,labels,colors,names,stats = census()
    print(stats,flush=True)
    for pitch in (32,8):
        stats[f'grid_{pitch}m'] = emit(polygons,labels,colors,names,pitch)
    Path('reports/water.json').write_text(json.dumps(stats,indent=2)+'\n')
