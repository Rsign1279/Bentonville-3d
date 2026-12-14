// Run with node sandbox/check_habitat.mjs after generating reports/habitat.bin.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import * as T from 'three';
import { habitat } from './habitat.js';

const data = readFileSync(new URL('../reports/habitat.bin', import.meta.url));
const result = JSON.parse(readFileSync(new URL('../reports/plantings.json', import.meta.url)));
assert.equal(data.length, 6 * result.habitat.samples);
const scene = new T.Scene();
const ground = (x, z) => x * .015 + z * .025;
ground.terrain = ground;
ground.blocked = () => false;
const update = habitat({ habitat: data.toString('base64') }, ground, scene);
assert.equal(scene.children.length, 8);

function validateMesh(mesh) {
  const geom = mesh.geometry;
  const idx = geom.index.array, points = geom.attributes.position;
  const n = points.count, parent = Array.from({ length: n }, (_, i) => i);
  function find(i) {
    while (parent[i] !== i) i = parent[i];
    return i;
  }
  const edges = new Map(), volumes = [];
  for (const attr of Object.values(geom.attributes)) {
    assert.equal(attr.count, n);
    assert(attr.array.every(Number.isFinite));
  }
  assert(mesh.material.map.image.data.length > 0);
  assert(mesh.material.isMeshStandardMaterial);
  assert.equal(mesh.material.side, T.FrontSide);
  assert.equal(mesh.material.transparent, false);
  function v(i) {
    return new T.Vector3().fromBufferAttribute(points, i);
  }
  for (let j = 0; j < idx.length; j += 3) {
    const a = idx[j], b = idx[j + 1], c = idx[j + 2];
    assert(Math.max(a,b,c) < n);
    const normal = v(b).sub(v(a)).cross(v(c).sub(v(a)));
    assert(normal.length() > 1e-9, 'Degenerate face');
    if (!mesh.material.flatShading) {
      const combined = new T.Vector3();
      for (const id of [a,b,c]) combined.add(new T.Vector3().fromBufferAttribute(geom.attributes.normal,id));
      assert(normal.dot(combined) > 0, 'Inverted shading normal');
    }
    volumes.push([a, normal.dot(v(a)) / 6]);
    for (const [u, w] of [[a,b],[b,c],[c,a]]) {
      parent[find(u)] = find(w);
      const e = u * n + w;
      assert(!edges.has(e), 'Duplicate edge');
      edges.set(e, w * n + u);
    }
  }
  for (const e of edges.values()) assert(edges.has(e), 'Open boundary');
  const sum = new Map();
  for (const [id, value] of volumes) {
    const part = find(id);
    sum.set(part, (sum.get(part) ?? 0) + value);
  }
  for (const vol of sum.values()) assert(vol > 1e-10, mesh.name + ' nonpositive volume ' + vol);
  return sum.size;
}

const parts = scene.children.reduce((total, mesh) => total + validateMesh(mesh), 0);
const visited = new Set();
let peak = 0, calls = 0;
function test(x, z, viewer = scene, render = update) {
  const pos = new T.Vector3(x, ground(x,z) + 1.68, z);
  const changed = render(pos);
  assert.equal(render(pos), false);
  const m = new T.Matrix4();
  let faces = 0;
  for (const mesh of viewer.children) {
    assert.equal(mesh.visible, mesh.count > 0);
    assert(mesh.count <= mesh.instanceMatrix.count);
    if (!mesh.visible) continue;
    visited.add(mesh);
    assert(mesh.boundingSphere && Number.isFinite(mesh.boundingSphere.radius));
    faces += mesh.geometry.index.count / 3 * mesh.count;
    for (let i = 0; i < mesh.count; i++) {
      mesh.getMatrixAt(i, m);
      assert(m.determinant() > 0);
      const [px, py, pz] = m.elements.slice(12, 15);
      assert(Math.abs(ground(px,pz) - py) < .0001);
      assert(Math.hypot(px - x, pz - z) < 83);
    }
  }
  peak = Math.max(peak, faces);
  assert(faces <= 60000);
  calls++;
  return changed;
}
for (let offset = 0; offset < data.length; offset += 803 * 6) {
  test(data.readInt16LE(offset) * .5, -data.readInt16LE(offset + 2) * .5);
}
assert.equal(visited.size, scene.children.length);
update(new T.Vector3(0, 1000, 0));
assert(scene.children.every(m => !m.visible && m.count === 0));
const dense = Buffer.alloc(6 * 41 * 41);
for (let i = 0; i < 41 * 41; i++) {
  dense.writeInt16LE((i % 41 - 20) * 6, i * 6);
  dense.writeInt16LE((Math.floor(i / 41) - 20) * 6, i * 6 + 2);
  dense[i * 6 + 4] = 2;
  dense[i * 6 + 5] = 9;
}
const stress = new T.Scene(), refresh = habitat({habitat:dense.toString('base64')}, ground, stress);
assert(test(0, 0, stress, refresh));
assert(peak > 59000);
assert(refresh(new T.Vector3(0, 1000, 0)));
assert(stress.children.every(m => !m.visible && m.count === 0));
assert.equal(habitat({}, ground, scene)(new T.Vector3()), false);
console.log(JSON.stringify({sites: data.length / 6, components: parts, calls, peak_triangles: peak}));
