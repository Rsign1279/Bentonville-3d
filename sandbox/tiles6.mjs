// Small binary bridge between the production Three meshes and scripts/tiles6.py.
// Each mesh contributes JSON byte count, vertex count, triangle count (3 x u32),
// UTF-8 material metadata, then separate packed XYZ, linear RGB and index arrays.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { clipRoads6 } from './pressure6.js';
import { buildGround } from './ground.js';
import { skinTile6 } from './skin6.js';

globalThis.self = globalThis;
globalThis.createImageBitmap = async () => ({width: 1, height: 1});
globalThis.ProgressEvent ??= class extends Event { constructor(k, o) { super(k); Object.assign(this, o); } };
const buf = readFileSync('realtime/Bentonville.glb');
const {scene} = await new GLTFLoader().parseAsync(buf.buffer.slice(buf.byteOffset, buf.byteOffset+buf.byteLength), '');
const volume6 = JSON.parse(readFileSync('reports/volume6.json'));
const trim6 = JSON.parse(readFileSync('reports/trim6.json'));
const treecuts6 = JSON.parse(readFileSync('reports/treecuts6.json'));
clipRoads6(scene, {trim6, volume6, treecuts6});
const ground = buildGround(scene);
const {buildings} = volume6;
const write = array => process.stdout.write(Buffer.from(array.buffer, array.byteOffset, array.byteLength));
const [size, x0, z0] = process.argv.slice(2).map(Number);
assert(size > 0 && Number.isFinite(x0+z0));
const byTile = Map.groupBy(buildings, ({door:[x,,z]}) =>
  [Math.floor((x-x0)/size), Math.floor((z-z0)/size)].join('_'));
for (const sites of byTile.values()) {
  const root = skinTile6(sites, ground, {lod: 1, compact: true});
  root.updateMatrixWorld(true);
  root.traverseVisible(mesh => {
    if (!mesh.isMesh) return;
    const {geometry: g, material: m} = mesh;
    assert(!Array.isArray(m) && !mesh.isInstancedMesh && !m.map);
    const p = g.attributes.position.clone().applyMatrix4(mesh.matrixWorld);
    const c = g.attributes.color;
    assert(p.itemSize === 3 && c.itemSize === 3 && p.count === c.count);
    const idx = g.index ? Uint32Array.from(g.index.array) : Uint32Array.from({length: p.count}, (_,j)=>j);
    if (!idx.length) return;
    const spec = Buffer.from(JSON.stringify({
      door: sites[0].door, name: mesh.name || m.name || 'Exterior', shell: Boolean(mesh.userData.shell),
      color: m.color.toArray(), roughness: m.roughness, metalness: m.metalness, doubleSided: m.side === T.DoubleSide,
    }));
    write(new Uint32Array([spec.length, p.count, idx.length/3]));
    process.stdout.write(spec);
    write(Float32Array.from(p.array));
    write(Float32Array.from(c.array));
    write(idx);
  });
}
