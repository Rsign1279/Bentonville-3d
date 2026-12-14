// Read the shipped model using the same parsing and entry math as the browser.
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { buildGround } from './ground.js';
import { entrances, makeRoom } from './rooms.js';
const path = f => new URL('../'+f,import.meta.url);
globalThis.self = globalThis;
globalThis.createImageBitmap = async () => ({ width:1,height:1 });
const data = readFileSync(path('realtime/Bentonville.glb'));
const report = JSON.parse(readFileSync(path('reports/realtime.json')));
const sha256 = createHash('sha256').update(data).digest('hex');
assert.equal(sha256, report.readback.sha256);
const {scene} = await new GLTFLoader().parseAsync(data.buffer.slice(data.byteOffset,data.byteOffset+data.byteLength),'');
const ground = buildGround(scene), index = entrances(scene);
const tally = {}, failed = [];
let short=0, steps=0, minRadius=Infinity, minEye=Infinity;
for (const s of index.list) {
  try {
    const a=makeRoom(s,ground);
    assert(a.floor>s.low && a.eye+a.floor<a.bottom);
    const [x,z]=a.start;
    assert(!a.allows(s.x0-1,z) && !a.allows(x,s.z1+1));
    assert(a.allows(x+a.margin*.5,z) && a.allows(x,z-a.margin*.5));
    assert(ground.blocked(x,z));
    if (a.eye<1.68) short++;
    minRadius=Math.min(a.radius,minRadius); minEye=Math.min(minEye,a.eye);
    steps+=2; tally[s.type]=(tally[s.type]||0)+1;
  } catch(e) {failed.push([s.id,s.type,s.x0,s.z0,e.message]);}
}
const result={sha256,buildings:index.list.length,tally,short,steps,minRadius,minEye,failures:failed.length};
console.log(result);
if (failed.length) console.log(failed.slice(0,8));
assert.equal(failed.length,0);
assert.equal(index.list.length,report.buildings);
for (const [family,n] of Object.entries(tally)) assert.equal(n,report.readback.closed_solids[family]);
if (process.argv.includes('--report')) writeFileSync(path('reports/rooms.json'),JSON.stringify(result,null,2)+'\n');
