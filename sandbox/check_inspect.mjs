// Run with node sandbox/check_inspect.mjs after generating the GLB and dimensions.csv.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { Box3, Vector3 } from 'three';
import { measure } from './inspect.js';

const file = (path) => readFileSync(new URL('../' + path, import.meta.url));
globalThis.self = globalThis;
// Geometry-only test. The separate GLB validator decodes the actual textures.
globalThis.createImageBitmap = async () => ({ width: 1, height: 1 });
const data = file('realtime/Bentonville.glb');
const { scene, parser } = await new GLTFLoader().parseAsync(
  data.buffer.slice(data.byteOffset, data.byteOffset + data.length), '',
);
scene.updateMatrixWorld(true);
const terrain = new Box3();
const groups = new Map();
for (const node of scene.children) {
  const group = node.userData.group;
  if (group === 'terrain') terrain.expandByObject(node);
  // West has one independent, fully closed terrain piece. It must be
  // measurable without including the gap to the municipal terrain.
  if (group === 'west_ground') {
    const patch = new Box3().setFromObject(node, true);
    assert.deepEqual([patch.min.x,patch.min.z,patch.max.x,patch.max.z],[-7896,-2104,-6936,-1144]);
  }
  const id = parser.associations.get(node).nodes;
  assert(Number.isInteger(id));
  const count = node.children[0]?.count ?? node.count;
  const instances = group === 'trees' ? [0, Math.floor(count / 2), count - 1] : [-1];
  for (const instance of new Set(instances)) {
    const key = [group, group === 'terrain' ? -1 : id, instance].join(',');
    groups.set(key, { node, instance, rows: [] });
  }
}

// Match connected parts by bounding-box center and span. No dependency on the
// order in which Python versus Three.js enumerates components across materials.
const lines = file('reports/dimensions.csv').toString().trim().split(/\r?\n/);
for (const line of lines.slice(1)) {
  const row = line.split(',');
  const entry = groups.get(row.slice(0, 3).join(','));
  if (entry) entry.rows.push(row.slice(4, 10).map(Number));
}
const tests = {}, errors = [], touched = new Set();
let maxSpan = 0, maxCenter = 0;
for (const [key, { node, instance, rows }] of groups) {
  assert(rows.length, 'No inventory for ' + key);
  if (['west', 'west_ground'].includes(node.userData.group)) assert.equal(rows.length, 1);
  node.traverse((mesh) => {
    if (!mesh.isMesh) return;
    const faces = mesh.geometry.index;
    const count = (faces?.count ?? mesh.geometry.attributes.position.count) / 3;
    for (const n of new Set([0, Math.floor(count / 2), count - 1])) {
      const face = { a: faces ? faces.getX(3 * n) : 3 * n };
      const { box } = measure({ object: mesh, face, instanceId: instance }, terrain);
      const c = box.getCenter(new Vector3()), d = box.getSize(new Vector3());
      const material = mesh.material.name;
      const layer = node.userData.group;
      const category = layer === 'markings' && !material.startsWith('Crossing') ? 'vehicles' : layer;
      tests[category] = (tests[category] ?? 0) + 1;
      const matched = rows.some(([x, y, z, dx, dy, dz], i) => {
        const center = Math.max(Math.abs(c.x - x), Math.abs(-c.z - y), Math.abs(c.y - z));
        if (!(center <= 0.00006)) return false;
        const span = Math.max(Math.abs(d.x - dx), Math.abs(d.z - dy), Math.abs(d.y - dz));
        if (!(span <= 0.000002) || Math.min(d.x, d.y, d.z) <= 0) return false;
        maxSpan = Math.max(maxSpan, span);
        maxCenter = Math.max(maxCenter, center);
        touched.add(key + ',' + i);
        return true;
      });
      if (!matched) errors.push({ key, material, n, center: c.toArray(), span: d.toArray() });
    }
  });
}
for (const layer of ['buildings', 'landmarks', 'infill', 'facade_depth', 'paving', 'water',
                     'furniture', 'vehicles', 'markings', 'trees', 'terrain', 'bcc_shell', 'bcc', 'bcc_site',
                     'clarendon', 'clarendon_roads', 'clarendon_trim', 'corridors', 'streetscape',
                     'places', 'grove', 'west_ground', 'west', 'west_details']) assert(tests[layer], layer);
console.log({ tests, distinctParts: touched.size, maxSpan, maxCenter, mismatches: errors.length });
if (errors.length) console.error(errors.slice(0, 6));
assert.equal(errors.length, 0);
