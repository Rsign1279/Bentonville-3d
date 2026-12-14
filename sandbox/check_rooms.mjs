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
assert.deepEqual([...homes.keys()].sort((a,b)=>a-b),Array.from({length:72},(_,i)=>i+1));
const bcc = index.list.filter(s => s.type==='bcc_shell');
assert.equal(bcc.length,1);
const community = makeRoom(bcc[0],ground);
assert.equal(community.eye,1.68);
assert(Math.abs(community.area-5462.15)<.1);
assert.equal(index.nearest(-945.53,3656.563,4),bcc[0]);
const tally = {}, failed = [];
let short=0, steps=0, minRadius=Infinity, minEye=Infinity;
for (const s of index.list) {
  try {
    const a=makeRoom(s,ground);
    assert(a.eye>1 && a.floor>s.low && a.eye+a.floor<a.bottom);
    const [x,z]=a.start;
    assert(!a.allows(s.x0-1,z) && !a.allows(x,s.z1+1));
    assert(a.allows(x+a.margin*.5,z) && a.allows(x,z-a.margin*.5));
    assert(ground.blocked(x,z));
    if (a.eye<1.68) short++;
    minRadius=Math.min(a.radius,minRadius); minEye=Math.min(minEye,a.eye);
    steps+=2; tally[s.type]=(tally[s.type]||0)+1;
  } catch(e) {failed.push([s.id,s.type,s.x0,s.z0,e.message]);}
}
const records=JSON.parse(readFileSync(path('reports/ground_visits.json'))).sites;
const coverage=JSON.parse(readFileSync(path('reports/coverage.json'))).footprints;
const survey=groundSites(records,ground,index.list.length);
const siteVisits=survey.sites.length;
assert.equal(siteVisits,coverage.unknown+1);
assert.equal(coverage.merged,siteVisits+index.list.length-1);
let surveySteps=0;
for (const s of survey.sites) {
  const [x,z]=s.start;
  assert(s.allows(x,z) && Number.isFinite(s.floor) && s.margin>0 && s.area>0);
  assert(!s.allows(s.x0-1,z) && !s.allows(x,s.z1+1));
  assert(survey.nearest(x,z,.001));
  const before=surveySteps;
  for (const [dx,dz] of [[1,0],[0,1],[-1,0],[0,-1]])
    if (s.allows(x+s.margin*dx,z+s.margin*dz)) surveySteps++;
  assert(surveySteps-before>=2);
}
assert(surveySteps>=2*siteVisits);
const result={sha256,siteVisits,surveySteps,clarendonLots:lots.length,clarendonHomes:homes.size,bccArea:community.area,bccEyeHeight:community.eye,buildings:index.list.length,tally,short,steps,minRadius,minEye,failures:failed.length};
console.log(result);
if (failed.length) console.log(failed.slice(0,8));
assert.equal(failed.length,0);
assert.equal(index.list.length,report.buildings);
for (const [family,n] of Object.entries(tally)) assert.equal(n,report.readback.closed_solids[family]);
if (process.argv.includes('--report')) writeFileSync(path('reports/rooms.json'),JSON.stringify(result,null,2)+'\n');
