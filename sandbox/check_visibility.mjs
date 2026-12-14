// Run with node sandbox/check_visibility.mjs. This checks geometry, selection
// and estimated primary draw cost. GPU and shader timing belong to benchmark.py.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';
import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { visibility } from './visibility.js';
import { buildGround } from './ground.js';
import { detailForest } from './forest.js';
import { habitat } from './habitat.js';
import { cladding } from './cladding.js';
import { entrances } from './rooms.js';
import { measure } from './inspect.js';
import { lighting } from './lighting.js';

const file = name => readFileSync(new URL('../' + name, import.meta.url));
const report = name => JSON.parse(file('reports/' + name + '.json'));
const data = file('realtime/Bentonville.glb');
const hash = x => createHash('sha256').update(x).digest('hex');
const model = report('realtime');
assert.equal(hash(data), model.readback.sha256);
globalThis.self = globalThis;
globalThis.createImageBitmap = async () => ({width:1, height:1});
const {scene: root} = await new GLTFLoader().parseAsync(
  data.buffer.slice(data.byteOffset, data.byteOffset + data.byteLength), '');
const ground = buildGround(root);
const scene = new T.Scene(), camera = new T.PerspectiveCamera(58, 1.6, .16, 16000);
const treeCells = [], sites = report('cameras'), tours = report('tours');
const eye = new Map(sites.filter(s => s.id.endsWith('_eye')).map(s => [s.ref, s]));
const viewer = file('sandbox/viewer.js').toString();

// Execute the viewer's own pure batching, landing and camera orientation helpers
// against the loaded geometry. Do not initialise a browser or a WebGL context.
function excerpt(first, last) {
  const a = viewer.indexOf(first), b = viewer.indexOf(last, a + first.length);
  assert(a >= 0 && b > a, 'Update the viewer test adapter for ' + first);
  return viewer.slice(a, b);
}
const pose = runInNewContext([
  'let yaw, pitch;',
  excerpt('function batchTrees(root)', '// Project fine-grain'),
  excerpt('const free =', 'function setMode('),
  excerpt('function walkStart(site)', 'function enter('),
  'batchTrees(root);',
  '(site, walk) => { if(walk) {if(!walkStart(site)) return null;} else {pos.copy(point(site.position));face(point(site.target));}',
  'return [yaw,clamp(pitch,-1.52,1.5)]; }',
].join('\n'), { T, treeCells, ground, root, pos:camera.position, eye, eyeLevel:1.68, clamp:T.MathUtils.clamp });
// High keeps the 640 m reach used for all 99 original benchmark poses.
// Exercise every graphics tier and the ceiling using the viewer's live code.
const reachCode = '(pos,agl) => {' + excerpt('const reach = Math.min(', 'scene.fog.density =') + '}';
const quality = {level:2};
const setReach = runInNewContext(reachCode, {treeCells, quality});
for (const [level, base] of [298,440,640,760].entries()) {
  const probes = [-.01,0,.01].map(() => ({x:0,z:0,group:{}}));
  const update = runInNewContext(reachCode, {treeCells:probes, quality:{level}});
  for (const altitude of [0,30,4000]) {
    const limit = Math.min(4850, base + altitude * 1.5);
    probes.forEach((cell,i) => { cell.x = limit + (i-1) * .01; });
    update({x:0,z:0}, altitude);
    assert.deepEqual(probes.map(cell => cell.group.visible), [true,false,false]);
  }
}
const updateForest = detailForest(root, T), updateWalls = cladding(root,T,ground);
const originals = new Map(), identity = new T.Matrix4();
function group(m) { return m.userData.group || m.parent.userData.group; }
root.traverse(m => {
  if (!m.isMesh || m.isInstancedMesh) return;
  if (group(m)==='grove') m.visible=false;
  m.castShadow = !m.name.startsWith('Terrain');
  m.receiveShadow = true;
  originals.set(m, [m.geometry.index, hash(m.geometry.index.array)]);
});
// Exercise both light rigs with the Three material templates. Geometry tests
// deliberately skip WebGL compilation and texture decoding.
scene.fog = new T.FogExp2(0xcbdadb, .00046);
const sky = new T.Mesh(new T.SphereGeometry(), new T.ShaderMaterial());
const sun = new T.DirectionalLight(), skyLight = new T.HemisphereLight();
const anchors = report('streetscape').lights;
const lights = lighting(scene, sun, sky, skyLight, anchors);
const decorated = new Set();
root.traverse(m=>{
  if (!m.isMesh || decorated.has(m.material)) return;
  decorated.add(m.material);
  lights.decorate(m.material);
  if (!m.material.isMeshStandardMaterial) return;
  const trial = {...T.ShaderLib.standard, uniforms:{}};
  m.material.onBeforeCompile(trial);
  if (trial.uniforms.dark) {
    assert.equal(trial.uniforms.dark,lights.dark);
    assert(trial.vertexShader.includes('site=') && trial.fragmentShader.includes('uniform float dark;'));
  }
});
for (const state of [false,true,false]) {
  lights.setNight(state);
  assert.equal(lights.dark.value, Number(state));
  assert.equal(sky.material.uniforms.dark.value, Number(state));
  let lit = 0;
  scene.traverseVisible(m=>{if(m.isPointLight) lit++;});
  assert.equal(lit,state ? anchors.length : 0);
}
const lists = visibility(root, scene);
const updateHabitat = habitat({habitat:file('reports/habitat.bin').toString('base64')},ground,root);
scene.add(root);
const directory = entrances(root);
assert.equal(directory.list.length, model.buildings);
const draw = scene.getObjectByName('Local draw lists');
const ray = new T.Raycaster(), pick = new T.Raycaster();
pick.layers.enable(1);
const sources = new Map(), matches = new Map(), packets = new Map();
for (const [m,[index,digest]] of originals) {
  assert.equal(m.geometry.index, index);
  assert.equal(hash(index.array), digest);
  if (group(m)==='grove') { assert(!m.visible && !m.layers.isEnabled(1)); continue; }
  if (!m.layers.isEnabled(1)) {
    assert(['terrain','west_ground'].includes(group(m)), 'Unexpected unpartitioned ' + group(m));
    continue;
  }
  assert(m.matrixWorld.equals(identity) && m.visible && !camera.layers.test(m.layers));
  assert(pick.layers.test(m.layers));
  const pos = m.geometry.attributes.position;
  if (!sources.has(pos)) sources.set(pos, new Map());
  assert(!sources.get(pos).has(m.material), 'Ambiguous source material');
  sources.get(pos).set(m.material, m);
  packets.set(m, []);
}
assert.equal(packets.size, lists.stats.source);
assert(lists.stats.input === lists.stats.output && lists.stats.input > 0);
// Make all packets active once, including the detached Centerton patch.
lists.update(new T.Vector3(), 20000);
const all = draw.children.slice();
assert.equal(all.length, lists.stats.packets);
for (const m of all) {
  const g = m.geometry, orig = sources.get(g.attributes.position)?.get(m.material);
  assert(orig && m.visible && m.matrixWorld.equals(identity));
  assert(camera.layers.test(m.layers) && !m.layers.isEnabled(1));
  assert.notEqual(g.index, orig.geometry.index);
  for (const [key, attr] of Object.entries(orig.geometry.attributes)) assert.equal(g.attributes[key],attr);
  packets.get(orig).push(m);
  matches.set(m,orig);
}
// Match exact oriented triangle triples, including multiplicity. Linked lists
// keyed by first vertex avoid allocating one string or JS object per triangle.
let triangles = 0, groups = new Set(), faceChecks = 0;
const sourceFaces = new Map();
for (const [source, parts] of packets) {
  groups.add(group(source));
  const src = source.geometry.index.array, p = source.geometry.attributes.position;
  const first = new Int32Array(p.count), next = new Int32Array(src.length / 3);
  for (let j = 0; j < src.length; j += 3) {
    next[j/3] = first[src[j]];
    first[src[j]] = j/3 + 1;
  }
  const point = new T.Vector3();
  let indices = 0;
  for (const part of parts) {
    const g = part.geometry, packed = g.index.array;
    const faceIDs = new Uint32Array(packed.length / 3);
    sourceFaces.set(part,faceIDs);
    for (let j = 0; j < packed.length; j += 3) {
      const a = packed[j];
      let prev = 0, cur = first[a];
      while (cur && (src[cur*3-2] !== packed[j+1] || src[cur*3-1] !== packed[j+2])) {
        prev = cur;
        cur = next[cur - 1];
      }
      assert(cur, 'Missing or repeated triangle in ' + group(source));
      faceIDs[j/3] = cur-1;
      if (prev) next[prev-1] = next[cur-1];
      else first[a] = next[cur-1];
    }
    for (const i of packed) {
      point.fromBufferAttribute(p,i);
      assert(g.boundingBox.containsPoint(point));
      assert(g.boundingSphere.distanceToPoint(point) < 1e-6);
    }
    indices += packed.length;
  }
  assert.equal(indices, src.length);
  triangles += indices / 3;
}
assert.equal(triangles * 3, lists.stats.input);
console.log({sha256:model.readback.sha256, groups:groups.size, triangles, ...lists.stats});

// Check the true far-tree batch bounds, including each crown's dimensions.
// The source GLB uses positive diagonal scales without rotations.
const far = new Map();
for (const {group:m, x, z} of treeCells) {
  assert(m.isInstancedMesh && m.boundingSphere);
  const key = [m.parent.id,x,z].join('/');
  if (!far.has(key)) far.set(key,[]);
  far.get(key).push(m);
  const a = m.instanceMatrix.array;
  if (!m.geometry.boundingBox) m.geometry.computeBoundingBox();
  const {min,max} = m.geometry.boundingBox;
  for (let i = 0; i < a.length; i += 16) {
    const dx = a[i+12] - x, dy = a[i+13] - m.boundingSphere.center.y, dz = a[i+14] - z;
    assert(Math.abs(dx) <= 128 && Math.abs(dz) <= 128);
    const span = (d,lo,hi,k) => Math.max(Math.abs(d+lo*k),Math.abs(d+hi*k));
    const r = Math.hypot(span(dx,min.x,max.x,a[i]), span(dy,min.y,max.y,a[i+5]), span(dz,min.z,max.z,a[i+10]));
    assert(r <= m.boundingSphere.radius);
  }
}
for (const pair of far.values()) {
  assert.equal(pair.length,2);
  assert.deepEqual(pair[0].instanceMatrix.array,pair[1].instanceMatrix.array);
}
// Map local X/Z pairs to original GLB positions. A promoted tree must leave
// both matching far draws, and must keep its actual base elevation.
const keyFor = (x,z) => x + ':' + z;
const baseBySite = new Map();
for (const [tree] of far.values()) {
  const m = tree.instanceMatrix.array;
  for (let i=0; i < tree.count*16; i+=16) {
    const id = keyFor(m[i+12],m[i+14]);
    assert(!baseBySite.has(id));
    baseBySite.set(id,m[i+13]);
  }
}
assert.equal(baseBySite.size, model.tree_instances);
const detailed = root.children.filter(m=>/^(Near|Mid) canopy/.test(m.name));
assert.equal(detailed.length,8);
const desktop = [...sites.filter(s=>s.view==='aerial'),...tours].map(s=>({...s}));
const byID = key => desktop.find(s=>s.id===key);
const original = ['square','clarendon'].map(id=>({...byID(id), id:id+'_original'}));
Object.assign(byID('square'), {position:[682,879,113],target:[589,960,48]});
Object.assign(byID('clarendon'), {position:[-946,-5660,285],target:[-1000,-5440,42]});
const mobile = {...byID('clarendon'),id:'clarendon_mobile',position:[-965,-5620,470]};
const rows = [];
const view = new T.Frustum(), projection = new T.Matrix4();
const center = new T.Vector2();
let roomPicks = 0, matchedPicks = 0;
function examine(site, walk = false) {
  const id = site.id + (walk ? '_walk' : '');
  const orientation = pose(site,walk);
  assert(orientation, 'No landing for ' + id);
  const [yaw,pitch] = orientation, pos = camera.position;
  const floor = ground(pos.x,pos.z), agl = pos.y - floor;
  assert(Number.isFinite(floor) && agl > 0, 'Bad ground or altitude for ' + id + ' ' + agl);
  if (walk) assert(!ground.blocked(pos.x,pos.z));
  camera.rotation.set(pitch, -yaw, 0, 'YXZ');
  camera.fov = site === mobile ? 74 : 58;
  camera.aspect = site === mobile ? 390/844 : 960/600;
  camera.near = Math.max(.11,Math.min(20,agl*.024));
  camera.updateProjectionMatrix();
  camera.updateMatrixWorld(true);
  view.setFromProjectionMatrix(projection.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse));
  lists.update(pos,agl);
  setReach(pos,agl);
  updateHabitat(pos);
  updateForest(pos);
  updateWalls(pos);
  scene.updateMatrixWorld(true);
  assert(draw.children.length > 0 && draw.children.length < all.length, id);
  const active = new Set(draw.children);
  assert.equal(active.size,draw.children.length);
  for (const m of all) {
    const {center:c,radius:r} = m.geometry.boundingSphere;
    assert.equal(active.has(m), m.visible && m.parent === draw);
    // Every triangle in the four benchmark poses, and one from every
    // active and inactive packet in all other poses.
    const ids = sourceFaces.get(m);
    const n = ['clarendon','bcc','crystal_bridges','square_walk'].includes(id) ? ids.length : 1;
    const eligible = matches.get(m).userData.drawnFace;
    for(let i=0;i<n;i++) {
      assert.equal(eligible(ids[i]), m.visible);
      faceChecks++;
    }
    // All groups have at least 220 m range. Keep a guard for the update stride.
    if ((c.x-pos.x)**2 + (c.z-pos.z)**2 < (190+r)**2) assert(active.has(m), id + ' lost local surface');
  }
  let near = 0, mid = 0, kept = 0;
  for (const pair of far.values()) {
    assert.equal(pair[0].count,pair[1].count);
    assert.equal(pair[0].visible,pair[1].visible);
    kept += pair[0].count;
  }
  const promoted = new Set();
  for (const m of detailed) {
    const high = m.name.startsWith('Near');
    if (high) near += m.count;
    else mid += m.count;
    const data = m.instanceMatrix.array;
    for (let i = 0; i < m.count * 16; i += 16) {
      const siteID = keyFor(data[i+12],data[i+14]);
      assert(!promoted.has(siteID) && baseBySite.get(siteID)===data[i+13]);
      promoted.add(siteID);
      const d = Math.hypot(data[i+12]-pos.x, data[i+13]+.48*data[i+5]-pos.y, data[i+14]-pos.z);
      assert(d <= (high ? 65 : 205) + 8.001);
    }
  }
  for (const [bark,crown] of far.values()) {
    if (bark.count === bark.instanceMatrix.count) continue;
    const a=bark.instanceMatrix.array,b=crown.instanceMatrix.array;
    for (let i=0;i<bark.count*16;i+=16) {
      assert(a[i+12]===b[i+12] && a[i+13]===b[i+13] && a[i+14]===b[i+14]);
      assert(!promoted.has(keyFor(a[i+12],a[i+14])));
    }
  }
  assert(near <= 80 && near + mid <= 600);
  assert.equal(kept + near + mid, model.tree_instances);
  let calls = 0, faces = 0, herbs = 0, treeFaces = 0, walls = 0;
  scene.traverseVisible(m => {
    if (!m.isMesh || !m.layers.test(camera.layers) || (m.isInstancedMesh && !m.count)) return;
    const count = m.geometry.index.count / 3 * (m.isInstancedMesh ? m.count : 1);
    if (m.userData.habitatLabel) herbs += count;
    if (m.frustumCulled && !view.intersectsObject(m)) return;
    if (m.name === 'Facade relief') walls += count;
    if (m.isInstancedMesh && !m.userData.habitatLabel && m.name !== 'Facade relief') treeFaces += count;
    calls++;
    faces += count;
  });
  assert(herbs <= 60000 && faces > 0 && calls > 0);
  // Compare a real centre pick on an active packet to the same triangle on
  // the original survey mesh using the inspector's two enabled layers.
  for (const r of [ray,pick]) {
    r.setFromCamera(center,camera);
    r.near=camera.near;
    r.far=camera.far;
  }
  const hit = ray.intersectObjects(draw.children,false)[0];
  if (hit) {
    const source = matches.get(hit.object);
    assert.equal(ray.intersectObject(source,false).length,0);
    const original = pick.intersectObject(source,false).find(h=>h.face.a===hit.face.a &&
      h.face.b===hit.face.b && h.face.c===hit.face.c && Math.abs(h.distance-hit.distance)<.0001);
    assert(original, 'Failed centre pick on ' + id);
    assert(source.userData.drawnFace(original.faceIndex));
    const dim = measure(original, new T.Box3()).box.getSize(new T.Vector3());
    assert(Math.min(dim.x,dim.y,dim.z) > 0);
    if (['buildings','landmarks','infill','west','clarendon','bcc_shell'].includes(group(source))) {
      assert(directory.fromHit(original));
      roomPicks++;
    }
    matchedPicks++;
  }
  rows.push({id, packets:active.size,calls,faces,treeFaces,walls,herbs,near,mid});
}
for (const site of [...desktop,...original,mobile]) examine(site);
for (const site of desktop) examine(site,true);
assert(matchedPicks>0 && roomPicks>0 && rows.some(r=>r.near>0) && rows.some(r=>r.mid>0));
const peak = key => rows.reduce((best,row)=>row[key]>best[key]?row:best);
const median = key => rows.map(r=>r[key]).sort((a,b)=>a-b)[Math.floor(rows.length/2)];
const metrics={aerial:desktop.length, walk:desktop.length, cameras:rows.length, faceChecks, matchedPicks, roomPicks,
  medianFaces:median('faces'), medianCalls:median('calls'), peakFaces:peak('faces'), peakCalls:peak('calls'),
  maxNear:peak('near').near, maxMid:peak('mid').mid, maxHabitatFaces:peak('herbs').herbs};
assert.equal(metrics.cameras,99);
assert.equal(metrics.aerial,48);
assert(metrics.faceChecks>17000000 && metrics.matchedPicks>=60 && metrics.roomPicks>=35);
assert(metrics.maxNear<=44 && metrics.maxMid<=260 && metrics.maxHabitatFaces<=60000);
console.log(metrics);
if(process.argv.includes('--report')){
  const detail={sha256:hash(data),partition:lists.stats,metrics,rows};
  writeFileSync(new URL('../reports/visibility.json',import.meta.url),JSON.stringify(detail,null,2)+'\n');
}
console.table(process.argv.includes('--all') ? rows : rows.filter(r=>['clarendon','bcc','crystal_bridges','square_walk','tour_west'].includes(r.id)));
console.log('VISIBILITY PASS');
