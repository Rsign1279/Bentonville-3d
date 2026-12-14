"""Blender 4.3 instance layers for the registered 8 m terrain understory.

Use build() from blend.py, then verify(project_root, reference=True) on reload.
Standalone smoke test from the project root:
blender -b --factory-startup --offline-mode --python-exit-code 1 -P scripts/blend_grove.py
"""
import hashlib
import json
from pathlib import Path

import bpy
import numpy as np


FAMILIES = ('Prairie grass', 'Woodland shrub', 'Shore stone')
SITES = 'Understory sites · '
TEMPLATE = 'Understory prototype · '
VECTOR_INPUTS = (('size_m', 'Scale'), ('rotation', 'Rotation'))


def finish(k, i, rgb):
    """Use the prototype's sRGB palette and small procedural surface relief."""
    name = f'{FAMILIES[k // 3]} · {k}.{i}'
    mat = bpy.data.materials.new(name)
    cs = np.asarray(rgb, dtype=float) / 255.
    linear = np.where(cs <= .04045, cs / 12.92, ((cs + .055) / 1.055) ** 2.4)
    mat.diffuse_color = (*linear, 1)
    mat.use_nodes = True
    graph = mat.node_tree
    shader = graph.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = mat.diffuse_color
    woody = 3 <= k < 6 and not i
    mineral = k >= 6
    shader.inputs['Roughness'].default_value = .93 if mineral else .85 if woody else .72
    if not (woody or mineral):
        shader.inputs['Subsurface Weight'].default_value = .025
    grain = graph.nodes.new('ShaderNodeTexNoise')
    grain.location = (-795, 15)
    grain.inputs['Scale'].default_value = 22 if mineral else 55
    grain.inputs['Detail'].default_value = 3
    grain.inputs['Roughness'].default_value = .65
    bump = graph.nodes.new('ShaderNodeBump')
    bump.location = (-265, -210)
    bump.inputs['Distance'].default_value = .012 if mineral else .003 if woody else .001
    bump.inputs['Strength'].default_value = .31 if mineral else .19
    graph.links.new(grain.outputs['Fac'], bump.inputs['Height'])
    graph.links.new(bump.outputs['Normal'], shader.inputs['Normal'])
    tint = graph.nodes.new('ShaderNodeValToRGB')
    tint.location = (-430, 290)
    for end, pos, level in zip(tint.color_ramp.elements, (.28, .74), (.71, 1.26)):
        end.position = pos
        end.color = (*(linear * level), 1)
    graph.links.new(grain.outputs['Fac'], tint.inputs['Fac'])
    graph.links.new(tint.outputs['Color'], shader.inputs['Base Color'])
    return mat


def prototype(source, k):
    key = str(k)
    v, f, materials, colors = (source[name + key] for name in ('v', 'f', 'mat', 'colors'))
    mesh = bpy.data.meshes.new(TEMPLATE + key)
    mesh.from_pydata(v.tolist(), [], f.tolist())
    for i, rgb in enumerate(colors):
        mesh.materials.append(finish(k, i, rgb))
    mesh.polygons.foreach_set('material_index', np.ascontiguousarray(materials, 'i'))
    if 3 <= k < 6:
        mesh.polygons.foreach_set('use_smooth', np.asarray(materials != 0))
    mesh.update()
    assert not mesh.validate(verbose=False)
    # Unlinked source objects are retained through the geometry nodes reference.
    return bpy.data.objects.new(mesh.name, mesh)


def placement(obj, asset, k):
    mod = obj.modifiers.new('Understory placement', 'NODES')
    graph = mod.node_group = bpy.data.node_groups.new(f'Understory · {k}', 'GeometryNodeTree')
    for direction in ('INPUT', 'OUTPUT'):
        graph.interface.new_socket(name='Geometry', in_out=direction, socket_type='NodeSocketGeometry')
    src = graph.nodes.new('NodeGroupInput')
    src.location = (-500, 320)
    ref = graph.nodes.new('GeometryNodeObjectInfo')
    ref.location = (-500, 95)
    ref.inputs['Object'].default_value = asset
    ref.inputs['As Instance'].default_value = True
    scatter = graph.nodes.new('GeometryNodeInstanceOnPoints')
    out = graph.nodes.new('NodeGroupOutput')
    out.location = (285, 0)
    graph.links.new(src.outputs[0], scatter.inputs['Points'])
    graph.links.new(ref.outputs['Geometry'], scatter.inputs['Instance'])
    for i, (name, socket) in enumerate(VECTOR_INPUTS):
        attr = graph.nodes.new('GeometryNodeInputNamedAttribute')
        attr.location = (-500, -195 - 190 * i)
        attr.data_type = 'FLOAT_VECTOR'
        attr.inputs['Name'].default_value = name
        graph.links.new(attr.outputs['Attribute'], scatter.inputs[socket])
    graph.links.new(scatter.outputs[0], out.inputs[0])
    # Match the forest's lightweight editing mode. Cycles uses all instances.
    mod.show_viewport = False
    mod.show_render = True


def vectors(source, rows):
    rot = np.zeros((len(rows), 3), dtype='f')
    rot[:, 2] = source['angle'][rows]
    return source['sites'][rows], source['scale'][rows], rot


def build(root=Path('.')):
    root = Path(root)
    collection = bpy.data.collections.new('04   Understory')
    bpy.context.scene.collection.children.link(collection)
    with np.load(root / 'derived/understory.npz') as source:
        kind = source['kind']
        assert set(kind) == set(range(9)) and len(kind) == 80000
        for k in range(9):
            asset = prototype(source, k)
            rows = np.flatnonzero(kind == k)
            xyz, scale, rot = vectors(source, rows)
            mesh = bpy.data.meshes.new(SITES + str(k))
            obj = bpy.data.objects.new(mesh.name, mesh)
            collection.objects.link(obj)
            obj['count'] = int(len(rows))
            obj['family'] = FAMILIES[k // 3]
            mesh.vertices.add(len(rows))
            mesh.vertices.foreach_set('co', np.ascontiguousarray(xyz, 'f').ravel())
            mesh.update()
            for (name, _), values in zip(VECTOR_INPUTS, (scale, rot)):
                attr = mesh.attributes.new(name, 'FLOAT_VECTOR', 'POINT')
                attr.data.foreach_set('vector', np.ascontiguousarray(values, 'f').ravel())
            placement(obj, asset, k)
    return verify(root, reference=True)


def verify(root=Path('.'), reference=False):
    """Read just the stored meshes and placement attributes when caches are absent."""
    root = Path(root)
    manifest = json.loads((root / 'reports/understory.json').read_text())
    data = {}
    if reference:
        with np.load(root / 'derived/understory.npz') as source:
            data = {key: source[key] for key in source.files}
    scene = bpy.context.scene
    assert sum(o.name.startswith(SITES) for o in scene.objects) == manifest['prototypes'] == 9
    digest = hashlib.sha256()
    counts, total_faces = [], 0
    for k, entry in enumerate(manifest['meshes']):
        key = str(k)
        obj = scene.objects[SITES + key]
        points = obj.data
        count = len(points.vertices)
        counts.append(count)
        assert count == obj['count'] == manifest['by_prototype'][k]
        assert not obj.hide_render and not obj.users_collection[0].hide_render
        mod = obj.modifiers[0]
        assert mod.type == 'NODES' and mod.show_render
        nodes = mod.node_group.nodes
        scatter = next(n for n in nodes if n.type == 'INSTANCE_ON_POINTS')
        assert scatter.inputs['Points'].links[0].from_node.type == 'GROUP_INPUT'
        assert scatter.outputs[0].links[0].to_node.type == 'GROUP_OUTPUT'
        ref = scatter.inputs['Instance'].links[0].from_node
        assert ref.type == 'OBJECT_INFO' and ref.inputs['As Instance'].default_value
        asset = ref.inputs['Object'].default_value
        assert asset.name == TEMPLATE + key and not asset.users_collection
        mesh = asset.data
        nv, nf = len(mesh.vertices), len(mesh.polygons)
        assert nv == entry['vertices'] and nf == entry['faces'] and len(mesh.loops) == 3 * nf
        total_faces += nf
        assert len(mesh.materials) == 5 and all(m and m.use_nodes for m in mesh.materials)
        v, f, mat = np.empty((nv, 3), 'f'), np.empty((nf, 3), 'i'), np.empty(nf, 'i')
        mesh.vertices.foreach_get('co', v.ravel())
        mesh.loops.foreach_get('vertex_index', f.ravel())
        mesh.polygons.foreach_get('material_index', mat)
        assert np.isfinite(v).all() and f.min() >= 0 and f.max() < nv
        assert mat.min() >= 0 and mat.max() < 5
        xyz = np.empty((count, 3), 'f')
        points.vertices.foreach_get('co', xyz.ravel())
        placement_data = [xyz]
        for name, socket in VECTOR_INPUTS:
            assert scatter.inputs[socket].links[0].from_node.inputs['Name'].default_value == name
            values = np.empty_like(xyz)
            points.attributes[name].data.foreach_get('vector', values.ravel())
            placement_data.append(values)
        assert (placement_data[1] > 0).all() and all(np.isfinite(a).all() for a in placement_data)
        if reference:
            indices = np.flatnonzero(data['kind'] == k)
            for stored, expected in zip(placement_data, vectors(data, indices)):
                assert np.array_equal(stored, expected), (k, 'placement')
            for name, stored in zip(('v', 'f', 'mat'), (v, f, mat)):
                assert np.array_equal(stored, data[name + key]), (k, name)
        for array in (v, f, mat, *placement_data):
            digest.update(array.tobytes())
    assert counts == manifest['by_prototype'] and sum(counts) == manifest['count'] == 80000
    groups = {name: sum(counts[k:k+3]) for k, name in zip((0, 3, 6), ('grass', 'shrubs', 'rock_candidates'))}
    assert all(count == manifest[name] for name, count in groups.items())
    return dict(count=sum(counts), prototypes=len(counts), faces=total_faces, by_prototype=counts,
                sha256=digest.hexdigest(), **groups)


def smoke_test():
    """Save, reload and count the evaluated instances, keeping viewport changes ephemeral."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    expected = build()
    target = Path('.tmp/grove-test/Understory.blend').resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target))
    assert expected == verify() == verify(reference=True)
    for obj in bpy.context.scene.objects:
        obj.modifiers[0].show_viewport = True
    graph = bpy.context.evaluated_depsgraph_get()
    with np.load('derived/understory.npz') as source:
        xyz, kind = source['sites'], source['kind']
        angle, scale = source['angle'], source['scale']
    by_location = {tuple(p): i for i, p in enumerate(xyz)}
    transforms = np.zeros((len(xyz), 3, 3), dtype='f')
    totals = [0] * 9
    for instance in graph.object_instances:
        if instance.is_instance:
            family = int(instance.object.original.name.split('· ')[1])
            row = by_location.pop(tuple(instance.matrix_world.translation))
            assert family == kind[row]
            transforms[row] = np.asarray(instance.matrix_world.to_3x3())
            totals[family] += 1
    assert not by_location
    want = np.zeros_like(transforms)
    want[:, 0, 0] = want[:, 1, 1] = np.cos(angle)
    want[:, 0, 1] = -np.sin(angle)
    want[:, 1, 0] = np.sin(angle)
    want[:, 2, 2] = 1
    error = np.max(np.abs(transforms - want * scale[:, None, :]))
    assert error < 1e-5
    print('Maximum evaluated rotation and scale coefficient error', float(error))
    assert totals == expected['by_prototype'], totals
    print('UNDERSTORY PASS', json.dumps(expected, sort_keys=True), flush=True)


if __name__ == '__main__':
    smoke_test()
