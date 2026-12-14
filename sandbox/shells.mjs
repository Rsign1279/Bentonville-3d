// Read the shipped model using the same parsing and entry math as the browser.
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { buildGround } from './ground.js';
import { groundSites } from './visits.js';
import { numberHomes } from './district.js';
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
const lots = JSON.parse(readFileSync(path('reports/clarendon_roads.json'))).overlay.lots;
assert.equal(lots.length,74);
const homes = numberHomes(index,lots);
// Locally inspect the runtime envelopes without publishing source GIS.
const shells=index.list.map(s=>{
 const {start,radius,area,floor,top,bottom,boundary}=makeRoom(s,ground);
 return {id:s.id,type:s.type,name:s.name,start,radius,area,floor,top,bottom,boundary};
});
writeFileSync(path('.tmp/p2/shells.json'),JSON.stringify(shells));
for(const s of shells) if(['landmarks','bcc_shell','west'].includes(s.type)||s.name.endsWith('Lot 1')) console.log(s.id,s.name,s.start,s.radius.toFixed(2),s.area.toFixed(1), (s.bottom-s.floor).toFixed(2));
