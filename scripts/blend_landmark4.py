"""Import the four local glTF campus overlays into Blender 4.3.

Run in Blender background mode from the project root. Build the new library
first, then attach it to the open master. See docs/campus_blender.md.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

import bpy
from mathutils import Vector
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'realtime/campuses'
METRIC = ROOT / 'derived/campuses'
BLEND = ROOT / 'master/Campuses.blend'
MASTER = BLEND.parent / 'Bentonville.blend'
DATA = ROOT / 'reports/campuses.json'
VIEWS = ROOT / 'docs/campuses/cycles'
KEYS = ('crystal', 'bcc', 'bhs', 'west')
CAMPUS = '10   Campus facades'
CAMERAS = '11   Campus cameras'
STUDY = 'Campus studies'
ORIGIN = (391000., 4025000., 350.)
LIGHT = {'day': 1, 'dusk': 2, 'night': 3}


def read_views():
    records = json.loads(DATA.read_bytes())['views']
    assert len(records) == len(set(v['id'] for v in records)) == 7
    for v in records:
        assert v['light'] in LIGHT and 0 < v['fov'] < 155 and 1 < v['aspect'] < 3
        assert len(v['eye']) == len(v['target']) == 3
    return records


def digest(data):
    return hashlib.sha256(data).hexdigest()


def asset(slug, folder):
    path = folder / (slug+'.glb')
    data = path.read_bytes()
    magic, version, size, n, kind = struct.unpack('<4sIII4s', data[:20])
    assert magic == b'glTF' and version == 2 and size == len(data) and kind == b'JSON'
    doc = json.loads(data[20:20+n])
    faces = 0
    # Each GLB preserves the render indices for the browser's triangle batches.
    for node in doc['nodes']:
        if 'mesh' not in node:
            continue
        for prim in doc['meshes'][node['mesh']]['primitives']:
            assert prim.get('mode', 4) == 4
            idx = prim.get('indices', prim['attributes']['POSITION'])
            count = doc['accessors'][idx]['count']
            assert count > 0 and count % 3 == 0
            faces += count // 3
    assert faces > 0
    blobs = set()
    for im in doc.get('images', []):
        view = doc['bufferViews'][im['bufferView']]
        assert view['buffer'] == 0
        offset = 28+n+view.get('byteOffset', 0)
        blobs.add(digest(data[offset:offset+view['byteLength']]))
    return path, digest(data), faces, blobs


def keyframes(prop, values, name='default_value'):
    assert len(values) == 3
    for frame, value in enumerate(values, 1):
        setattr(prop, name, value)
        prop.keyframe_insert(data_path=name, frame=frame)
    setattr(prop, name, values[0])


def camera(record, collection):
    name = 'Study · '+record['id']
    c = bpy.data.cameras.new(name)
    c.sensor_fit = 'VERTICAL'
    c.sensor_height = 24.
    c.lens = 12 / math.tan(math.radians(record['fov'])*.5)
    c.clip_start = .10
    c.clip_end = 30000.
    c.display_size = .8
    ob = bpy.data.objects.new(name, c)
    collection.objects.link(ob)
    ob.location = record['eye']
    ob.rotation_euler = (Vector(record['target'])-ob.location).to_track_quat('-Z','Y').to_euler()
    ob['reference_view'] = record['id']
    ob['aspect'] = record['aspect']
    ob['light'] = record['light']
    return ob


def atmosphere(scene):
    """Light with a physical sky. Project an original cloud layer onto camera rays."""
    world = bpy.data.worlds.new('Benton County · summer sky')
    scene.world = world
    world.use_nodes = True
    world.mist_settings.start = 38.
    world.mist_settings.depth = 2900.
    world.mist_settings.falloff = 'QUADRATIC'
    tree = world.node_tree
    link = tree.links.new

    def add(kind, x, y):
        n = tree.nodes.new('ShaderNode'+kind)
        n.location = x, y
        return n

    sunsky = add('TexSky', -1180, 660)
    sunsky.sky_type = 'NISHITA'
    sunsky.sun_disc = False
    sunsky.sun_rotation = math.radians(142)
    sunsky.altitude = 390
    sunsky.dust_density = 1.65
    # Blue-hour illumination is scaled separately from the direct solar beam.
    keyframes(sunsky, [math.radians(a) for a in (40, 20, 15)], 'sun_elevation')
    light = add('Background', -460, 660)
    link(sunsky.outputs['Color'], light.inputs['Color'])
    keyframes(light.inputs['Strength'], [.41, .155, .019])

    coords = add('TexCoord', -1950, -160)
    vector = coords.outputs['Generated']
    axis = add('SeparateXYZ', -1740, 80)
    link(vector, axis.inputs[0])
    z = add('Math', -1520, 80)
    z.operation = 'ABSOLUTE'
    link(axis.outputs['Z'], z.inputs[0])
    lift = add('Math', -1300, -180)
    lift.operation = 'ADD'
    lift.inputs[1].default_value = .045
    link(z.outputs[0], lift.inputs[0])
    clouds = add('VectorMath', -1080, -235)
    clouds.operation = 'DIVIDE'
    link(vector, clouds.inputs[0])
    link(lift.outputs[0], clouds.inputs[1])
    noise = add('TexNoise', -840, -235)
    noise.inputs['Scale'].default_value = .89
    noise.inputs['Detail'].default_value = 7.5
    noise.inputs['Roughness'].default_value = .65
    noise.inputs['Distortion'].default_value = .18
    link(clouds.outputs[0], noise.inputs['Vector'])
    coverage = add('MapRange', -610, -230)
    coverage.interpolation_type = 'SMOOTHERSTEP'
    coverage.inputs['From Min'].default_value = .46
    coverage.inputs['From Max'].default_value = .61
    link(noise.outputs['Fac'], coverage.inputs[0])
    strength = add('MapRange', -1300, 100)
    strength.inputs['From Min'].default_value = 0
    strength.inputs['From Max'].default_value = .52
    link(z.outputs[0], strength.inputs[0])
    sky = add('MixRGB', -1050, 100)
    link(strength.outputs[0], sky.inputs[0])
    keyframes(sky.inputs[1], [(.96, 1.22, 1.45, 1), (.32, .64, .89, 1), (.018, .05, .115, 1)])
    keyframes(sky.inputs[2], [(.145, .45, 1.09, 1), (.023, .17, .40, 1), (.003, .009, .031, 1)])
    cumulus = add('MixRGB', -350, 110)
    link(coverage.outputs[0], cumulus.inputs[0])
    link(sky.outputs[0], cumulus.inputs[1])
    keyframes(cumulus.inputs[2], [(3.3, 3.35, 3.38, 1), (.86, .79, .78, 1), (.033, .058, .11, 1)])
    bg = tree.nodes['Background']
    bg.location = -100, 90
    bg.inputs['Strength'].default_value = 1.25
    link(cumulus.outputs[0], bg.inputs['Color'])
    ray = add('LightPath', -160, 920)
    choose = add('MixShader', 200, 440)
    link(ray.outputs['Is Camera Ray'], choose.inputs[0])
    link(light.outputs['Background'], choose.inputs[1])
    link(bg.outputs['Background'], choose.inputs[2])
    output = tree.nodes['World Output']
    output.location = 440, 460
    link(choose.outputs[0], output.inputs['Surface'])

    sun = bpy.data.lights.new('Ozark sun · daylight to night', 'SUN')
    sun.angle = math.radians(.72)
    keyframes(sun, [5.15, .69, .19], 'energy')
    keyframes(sun, [(1., .895, .79), (.59, .83, 1.), (.37, .58, 1.)], 'color')
    direct = bpy.data.objects.new(sun.name, sun)
    scene.collection.objects.link(direct)
    direct.rotation_euler = Vector((.65, .715, -.87)).to_track_quat('-Z','Y').to_euler()
    direct.location = (0, 0, 1200)


def render_settings(s):
    s.unit_settings.system = 'METRIC'
    s.unit_settings.scale_length = 1
    s['origin'] = ORIGIN
    s['CRS'] = 'EPSG:26915 · NAD83 / UTM 15N'
    s['vertical'] = 'NAVD88 metres · see docs/elevation.md'
    s['camera_guide'] = 'docs/campus_blender.md'
    s.render.engine = 'CYCLES'
    s.cycles.samples = 16
    s.cycles.max_bounces = 4
    s.cycles.diffuse_bounces = 2
    s.cycles.glossy_bounces = 2
    s.cycles.sample_clamp_indirect = 3.6
    s.cycles.use_denoising = False
    s.cycles.use_adaptive_sampling = True
    s.cycles.adaptive_threshold = .045
    s.render.use_persistent_data = True
    s.render.resolution_percentage = 100
    s.render.image_settings.file_format = 'JPEG'
    s.render.image_settings.quality = 95
    s.render.filepath = '//../docs/campuses/cycles/'
    s.view_settings.view_transform = 'AgX'
    s.view_settings.look = 'AgX - Medium High Contrast'
    keyframes(s.view_settings, [-.66, .11, .27], 'exposure')
    s.frame_start = 1
    s.frame_end = 3
    for light, moment in LIGHT.items():
        s.timeline_markers.new(light.title(), frame=moment)
    atmosphere(s)
    layer = s.view_layers[0]
    layer.use_pass_diffuse_color = True
    layer.use_pass_mist = True
    s.use_nodes = True
    tree = s.node_tree
    link = tree.links.new
    src = tree.nodes['Render Layers']
    src.location = -770, 80
    flt = tree.nodes.new('CompositorNodeBilateralblur')
    flt.location = -500, 220
    flt.sigma_space = 1.48
    flt.sigma_color = .070
    flt.iterations = 1
    link(src.outputs['Image'], flt.inputs['Image'])
    link(src.outputs['DiffCol'], flt.inputs['Determinator'])
    haze = tree.nodes.new('CompositorNodeMath')
    haze.location = -490, 10
    haze.operation = 'MULTIPLY'
    haze.inputs[1].default_value = .19
    link(src.outputs['Mist'], haze.inputs[0])
    mix = tree.nodes.new('CompositorNodeMixRGB')
    mix.location = -220, 200
    link(haze.outputs[0], mix.inputs[0])
    link(flt.outputs['Image'], mix.inputs[1])
    keyframes(mix.inputs[2], [(1.2, 1.46, 1.65, 1), (.24, .43, .57, 1), (.019, .033, .09, 1)])
    glare = tree.nodes.new('CompositorNodeGlare')
    glare.location = 0, 200
    glare.glare_type = 'FOG_GLOW'
    glare.quality = 'HIGH'
    glare.size = 7
    glare.threshold = 1.65
    glare.mix = -.76
    link(mix.outputs[0], glare.inputs[0])
    output = tree.nodes['Composite']
    output.location = 245, 200
    link(glare.outputs[0], output.inputs[0])
    s.camera = first = next(o for o in s.objects if o.get('reference_view') == 'crystal_dusk')
    frame(s, first, 1200)


def frame(scene, cam, width, light=None):
    scene.camera = cam
    scene.render.resolution_x = width
    scene.render.resolution_y = round(width / cam['aspect'])
    moment = LIGHT[light or cam['light']]
    if scene.frame_current != moment:
        scene.frame_set(moment)


def natural_surface(material):
    """Break up the broad leaf masses and temper high-angle window highlights."""
    nt = material.node_tree
    p = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    if material.get('pattern') == 'glass':
        # At very shallow angles the offset mullions are bright mirror strips.
        p.inputs['Roughness'].default_value = .31
        p.inputs['Specular IOR Level'].default_value = .28
        p.inputs['Metallic'].default_value = min(p.inputs['Metallic'].default_value, .12)
    name = material.name.split(' · ')[-1].lower()
    if not any(word in name for word in ('foliage', 'canopy ', 'leaf tips', 'boxwood', 'linden', 'goldenrod')):
        if name not in {'deep', 'plant'}:
            return
    base = p.inputs['Base Color']
    if base.is_linked:
        return
    pos = nt.nodes.new('ShaderNodeNewGeometry')
    pos.location = -1460, 620
    leaves = nt.nodes.new('ShaderNodeTexNoise')
    leaves.location = -1240, 630
    leaves.inputs['Scale'].default_value = 3.8 if 'canopy ' in name else 8.7
    leaves.inputs['Detail'].default_value = 5.8
    leaves.inputs['Roughness'].default_value = .68
    nt.links.new(pos.outputs['Position'], leaves.inputs['Vector'])
    tint = nt.nodes.new('ShaderNodeValToRGB')
    tint.location = -935, 760
    dark, light = tint.color_ramp.elements
    dark.position, light.position = .325, .675
    rgba = tuple(base.default_value)
    dark.color = tuple(c*.42 for c in rgba[:3])+(1.,)
    light.color = tuple(c*1.66 for c in rgba[:3])+(1.,)
    nt.links.new(leaves.outputs['Fac'], tint.inputs['Fac'])
    nt.links.new(tint.outputs['Color'], base)
    normal = nt.nodes.new('ShaderNodeBump')
    normal.location = -935, 400
    normal.inputs['Strength'].default_value = .42
    normal.inputs['Distance'].default_value = .11
    nt.links.new(leaves.outputs['Fac'], normal.inputs['Height'])
    nt.links.new(normal.outputs['Normal'], p.inputs['Normal'])


def switch_lights(material):
    # Only explicitly tagged fixtures and occupied windows emit light.
    strength = material.get('glow', 0.)
    if strength <= 0:
        return
    nt = material.node_tree
    p = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    for key in ('Emission Color', 'Emission Strength'):
        for edge in list(p.inputs[key].links):
            nt.links.remove(edge)
    p.inputs['Emission Color'].default_value = (1., .455, .088, 1.)
    keyframes(p.inputs['Emission Strength'], [strength * factor for factor in (.02, 1.27, 1.8)])



def restore_topology(ob, slug):
    """Undo UV and normal seams using the actual source indices, never a weld radius."""
    old = ob.data
    count = len(old.loops)
    assert old.uv_layers and count == 3*len(old.polygons)
    source = np.empty((len(old.vertices), 3), 'f')
    old.vertices.foreach_get('co', source.ravel())
    old_f = np.empty((count//3, 3), 'i')
    old.loops.foreach_get('vertex_index', old_f.ravel())
    with np.load(METRIC/(slug+'.npz')) as sidecar:
        vertices = np.ascontiguousarray(sidecar['v'], dtype='f')
        f = np.ascontiguousarray(sidecar['f'], dtype='i')
    assert f.shape == old_f.shape
    assert np.array_equal(vertices[f], source[old_f]), slug
    slots = np.empty(len(old.polygons), 'i')
    old.polygons.foreach_get('material_index', slots)
    uvs = np.empty((count, 2), 'f')
    old.uv_layers.active.data.foreach_get('uv', uvs.ravel())
    original = old.name
    mesh = bpy.data.meshes.new('Connected · '+slug)
    mesh.vertices.add(len(vertices))
    mesh.vertices.foreach_set('co', vertices.ravel())
    mesh.loops.add(count)
    mesh.loops.foreach_set('vertex_index', f.ravel())
    mesh.polygons.add(len(f))
    mesh.polygons.foreach_set('loop_start', np.arange(0, count, 3, dtype='i'))
    for mat in old.materials:
        mesh.materials.append(mat)
    mesh.polygons.foreach_set('material_index', slots)
    mesh.update(calc_edges=True)
    mesh.uv_layers.new(name=old.uv_layers.active.name).data.foreach_set('uv', uvs.ravel())
    assert not mesh.validate(verbose=False)
    ob.data = mesh
    assert old.users == 0
    bpy.data.meshes.remove(old)
    mesh.name = original


def import_site(layer, slug, cache):
    path, sha, count, images = asset(slug, METRIC)
    sc = bpy.context.scene
    prev = set(sc.objects)
    assert bpy.ops.import_scene.gltf(filepath=str(path), import_pack_images=True,
                                      merge_vertices=False) == {'FINISHED'}
    site = bpy.data.collections.new('Campus · '+slug)
    layer.children.link(site)
    site['campus'] = slug
    site['sha256'] = sha
    site['triangles'] = count
    mats = set()
    for ob in sorted(set(sc.objects)-prev, key=lambda x: x.name):
        if ob.type == 'CAMERA':
            bpy.data.objects.remove(ob, do_unlink=True)
            continue
        assert ob.type in {'MESH', 'EMPTY'}, ob.name
        for c in list(ob.users_collection):
            c.objects.unlink(ob)
        site.objects.link(ob)
        ob.name = slug+' · '+ob.name
        if ob.type == 'MESH':
            ob.data.name = 'Survey · '+ob.name
            restore_topology(ob, slug)
            mats.update(ob.data.materials)
    for mat in mats:
        assert mat and mat.use_nodes
        natural_surface(mat)
        switch_lights(mat)
        for n in mat.node_tree.nodes:
            if n.type != 'TEX_IMAGE':
                continue
            im = n.image
            assert im and im.packed_file and min(im.size) > 0
            signature = digest(im.packed_file.data)
            assert signature in images
            key = (signature, im.colorspace_settings.name)
            if key not in cache:
                im['source_sha256'] = signature
                assert not im.filepath
                cache[key] = im
            else:
                n.image = cache[key]
    for im in list(bpy.data.images):
        if im.users == 0 and im.packed_file and im not in cache.values():
            bpy.data.images.remove(im)
    print('Imported', path.name, count, 'faces and', len(mats), 'finishes', flush=True)


def geometry_signature(ob):
    mesh = ob.data
    vertices = np.empty((len(mesh.vertices), 3), 'f')
    indices = np.empty(len(mesh.loops), 'i')
    assignments = np.empty(len(mesh.polygons), 'i')
    mesh.vertices.foreach_get('co', vertices.ravel())
    mesh.loops.foreach_get('vertex_index', indices)
    mesh.polygons.foreach_get('material_index', assignments)
    assert np.isfinite(vertices).all() and len(vertices)
    assert len(indices) == len(assignments)*3 and len(assignments)
    assert indices.min() >= 0 and indices.max() < len(vertices)
    assert assignments.min() >= 0 and assignments.max() < len(mesh.materials)
    edges = np.empty(len(indices), 'i')
    mesh.loops.foreach_get('edge_index', edges)
    assert len(mesh.edges) * 2 == len(edges)
    assert (np.bincount(edges) == 2).all()
    ends = np.roll(indices.reshape(-1, 3), -1, axis=1).ravel()
    assert (np.bincount(edges, weights=np.sign(indices-ends)) == 0).all()
    check = hashlib.sha256(vertices.tobytes())
    check.update(indices.tobytes())
    check.update(assignments.tobytes())
    if mesh.uv_layers:
        uv = np.empty((len(indices), 2), 'f')
        mesh.uv_layers.active.data.foreach_get('uv', uv.ravel())
        assert np.isfinite(uv).all()
        check.update(uv.tobytes())
    return check.hexdigest()


def check_lighting(s, materials):
    # Explicitly evaluate the study graph, even when the original city is active.
    at = s.frame_current
    sun = next(ob for ob in s.objects if ob.type == 'LIGHT' and ob.data.type == 'SUN')
    with bpy.context.temp_override(scene=s, view_layer=s.view_layers[0]):
        states = []
        for moment in LIGHT.values():
            s.frame_set(moment)
            graph = bpy.context.evaluated_depsgraph_get()
            level = sun.evaluated_get(graph).data.energy
            values = []
            for m in materials:
                nt = m.evaluated_get(graph).node_tree
                node = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
                values.append(node.inputs['Emission Strength'].default_value)
            states.append((level, np.asarray(values)))
        a, b, c = states
        assert a[0] > b[0] > c[0] > 0
        assert (a[1] < b[1]).all() and (b[1] < c[1]).all()
        s.frame_set(at)
    print('Verified day, dusk and night lighting', flush=True)


def check(base=None):
    s = bpy.data.scenes[STUDY]
    assert s.camera and s.render.engine == 'CYCLES' and s.use_nodes
    assert tuple(s['origin']) == ORIGIN
    assert s.unit_settings.system == 'METRIC' and s.unit_settings.scale_length == 1
    assert s.frame_end == 3 and s.frame_start == 1
    assert s.world and s.world.use_nodes
    assert any(n.type == 'TEX_SKY' for n in s.world.node_tree.nodes)
    assert any(n.type == 'GLARE' for n in s.node_tree.nodes)
    layer = s.collection.children[CAMPUS]
    optics = s.collection.children[CAMERAS]
    if base:
        assert base.collection.children[CAMPUS] == layer
        for c in (layer, optics):
            assert c.library and c.library.filepath == '//'+BLEND.name
        # The second scene shares the original city data instead of duplicating it.
        for c in base.collection.children:
            if not c.hide_render and not c.name.startswith('06   Camera atlas'):
                assert s.collection.children.get(c.name) == c, c.name
    cameras = {o['reference_view']:o for o in optics.objects}
    assert len(cameras) == len(optics.objects) == 7
    assert sum(o.type == 'CAMERA' for o in s.objects) == 7
    for view in read_views():
        ob = cameras[view['id']]
        assert ob.type == 'CAMERA' and ob.data.sensor_fit == 'VERTICAL'
        assert (ob.location - Vector(view['eye'])).length < .001
        direction = -ob.rotation_euler.to_matrix().col[2]
        assert direction.dot((Vector(view['target'])-ob.location).normalized()) > .99999
        assert abs(math.degrees(ob.data.angle_y)-view['fov']) < 1.e-4
        assert abs(ob['aspect']-view['aspect']) < 1.e-6
        assert ob['light'] == view['light']
    assert {str(c['campus']) for c in layer.children} == set(KEYS)
    total = 0
    images = set()
    luminous = set()
    data = json.loads(DATA.read_bytes())
    for c in layer.children:
        slug = c['campus']
        render_src, viewer_src = data['sites8'][slug], data['sites'][slug]
        path, checksum, _, blobs = asset(slug, ASSETS)
        assert checksum == viewer_src['sha256'], path
        count = render_src['triangles']
        assert c['sha256'] == render_src['sha256'] and c['triangles'] == count, path
        if '--reference' in sys.argv:
            _, checksum, n, im_ids = asset(slug, METRIC)
            assert checksum == render_src['sha256'] and count == n and blobs == im_ids
        assert not c.hide_render
        actual = 0
        textures, materials = set(), set()
        for o in c.objects:
            if o.type == 'EMPTY':
                continue
            assert o.type == 'MESH' and not o.is_missing and not o.hide_render
            assert o['geometry_sha256'] == geometry_signature(o)
            actual += len(o.data.polygons)
            for mat in o.data.materials:
                materials.add(mat)
                assert mat and mat.use_nodes and not mat.is_missing
                if mat.get('glow', 0.) > 0:
                    assert mat.node_tree.animation_data and mat.node_tree.animation_data.action
                    luminous.add(mat)
                for node in mat.node_tree.nodes:
                    if node.type != 'TEX_IMAGE':
                        continue
                    im = node.image
                    assert im and im.packed_file and not im.is_missing
                    assert im['source_sha256'] in blobs
                    textures.add(im['source_sha256'])
                    if im not in images:
                        assert min(im.size) > 0
                        assert digest(im.packed_file.data) == im['source_sha256']
                        im.buffers_free()
                        images.add(im)
        assert textures == blobs, (slug, len(textures), len(blobs))
        assert len(materials) == render_src['materials'], slug
        assert len(materials & luminous) == render_src['glow'], slug
        assert actual == count, (slug, count, actual)
        total += actual
    assert images and luminous
    check_lighting(s, luminous)
    print('Verified four campus models, seven cameras,', total, 'triangles,',
          len(luminous), 'timed finishes,', len(images), 'packed maps', flush=True)


def save(path):
    bpy.context.preferences.filepaths.save_version = 0
    assert bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True,
                                       relative_remap=False) == {'FINISHED'}
    assert 0 < path.stat().st_size < 100_000_000
    print('Wrote', path.name, path.stat().st_size, 'bytes', flush=True)


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.name = STUDY
    layer = bpy.data.collections.new(CAMPUS)
    s.collection.children.link(layer)
    cache = {}
    for key in KEYS:
        import_site(layer, key, cache)
    for ob in layer.all_objects:
        if ob.type == 'MESH':
            ob['geometry_sha256'] = geometry_signature(ob)
    optics = bpy.data.collections.new(CAMERAS)
    s.collection.children.link(optics)
    for view in read_views():
        camera(view, optics)
    render_settings(s)
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            space = area.spaces.active
            space.clip_start = .05
            space.clip_end = 30000
            space.overlay.show_overlays = False
            space.shading.color_type = 'TEXTURE'
            space.region_3d.view_perspective = 'CAMERA'
    check()
    save(BLEND)


def attach(persist=True):
    assert Path(bpy.data.filepath).resolve() == MASTER
    base = bpy.context.scene
    assert tuple(base['origin']) == ORIGIN and base.name != STUDY
    if STUDY not in bpy.data.scenes:
        with bpy.data.libraries.load(str(BLEND), link=True, relative=True) as (src, dst):
            assert {CAMPUS, CAMERAS} <= set(src.collections)
            dst.collections = [CAMPUS, CAMERAS]
        layer, optics = dst.collections
        base.collection.children.link(layer)
        s = bpy.data.scenes.new(STUDY)
        s.use_fake_user = True
        for c in base.collection.children:
            if not c.hide_render and not c.name.startswith('06   Camera atlas'):
                s.collection.children.link(c)
        s.collection.children.link(optics)
        # The compositor obtains its render pass sockets from the active scene.
        bpy.context.window.scene = s
        render_settings(s)
        bpy.context.window.scene = base
        base[STUDY] = s
    check(base)
    if persist:
        save(MASTER)


def render(args):
    assert Path(bpy.data.filepath).resolve() == MASTER
    base = bpy.context.scene
    if args.preview:
        attach(persist=False)
    else:
        check(base)
    s = bpy.data.scenes[STUDY]
    bpy.context.window.scene = s
    s.cycles.samples = args.samples
    args.out.mkdir(parents=True, exist_ok=True)
    cameras = {o['reference_view']:o for o in s.objects if o.type == 'CAMERA'}
    names = args.views or [v['id'] for v in read_views()]
    for key in names:
        cam = cameras[key]
        path = (args.out/(key+'.jpg')).resolve()
        if args.resume and path.is_file():
            continue
        frame(s, cam, args.width, args.light)
        s.render.filepath = str(path)
        print('CAMPUS VIEW', key, s.render.resolution_x, s.render.resolution_y,
              'frame', s.frame_current, flush=True)
        assert bpy.context.scene == s
        assert bpy.ops.render.render(write_still=True) == {'FINISHED'}
        assert path.is_file() and path.stat().st_size > 1500
        print('CAMPUS CAPTURED', key, path.stat().st_size, 'bytes', flush=True)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('action', choices=('build', 'attach', 'render', 'check'))
    cli.add_argument('--samples', type=int, default=16)
    cli.add_argument('--width', type=int, default=1200)
    cli.add_argument('--views', nargs='+')
    cli.add_argument('--light', choices=list(LIGHT))
    cli.add_argument('--out', type=Path, default=VIEWS)
    cli.add_argument('--resume', action='store_true')
    cli.add_argument('--reference', action='store_true', help='Also check against the local 8 m build sources')
    cli.add_argument('--preview', action='store_true', help='Link the campus library in memory without saving the city')
    args = cli.parse_args(sys.argv[sys.argv.index('--')+1:])
    if args.action == 'render':
        render(args)
    elif args.action == 'check':
        check(bpy.context.scene if Path(bpy.data.filepath).resolve() == MASTER else None)
    else:
        {'build':build, 'attach':attach}[args.action]()
