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
// The campus in Centerton has a separate terrain patch. Its coordinates
// are projected metres east and south from the same origin as the city.
const west = index.list.filter(s => s.type==='west');
const westBuildings = west.length, cityBuildings = index.list.length - westBuildings;
assert.equal(westBuildings,1);
assert.equal(westBuildings,report.outlying_buildings);
assert.equal(cityBuildings,17411);
assert.equal(cityBuildings,report.city_buildings);
const campus = JSON.parse(readFileSync(path('reports/west.json')));
const westModel = campus.models['32'];
const school = makeRoom(west[0],ground);
assert.equal(school.eye,1.68);
assert(Math.abs(school.area-campus.plan_area_m2)<.2);
assert(Math.abs(350+school.top-westModel.building.max_roof_m)<.001);
assert(Math.abs(350+school.bottom-westModel.building.min_roof_m)<.001);
assert.equal(index.nearest(...school.start,1),west[0]);
assert.match(west[0].name, /West High School/);
const westBounds = [-7896,-2104,-6936,-1144];
const [x0,z0,x1,z1] = westBounds;
let westSamples=0;
for (let z=z0;z<=z1;z+=16) for (let x=x0;x<=x1;x+=16) {
  const grade=ground.terrain(x,z);
  assert(Number.isFinite(grade) && grade+350>=westModel.ground.z_min-.001 &&
         grade+350<=westModel.ground.z_max+.001);
  assert(ground(x,z)>=grade);
  westSamples++;
}
// A gap around the outlying patch must not become a fictitious walking surface.
for (const [x,z] of [[x0-1,z0+480],[x1+1,z0+480],[x0+480,z0-1],[x0+480,z1+1]])
  assert.equal(ground(x,z),null);
let westPicks=0;
for (const node of scene.children.filter(n=>n.userData.group==='west')) {
  node.traverse(m=>{
    if (!m.isMesh) return;
    const a=m.geometry.index.getX(0);
    assert.equal(index.fromHit({object:m,face:{a}}),west[0]);
    westPicks++;
  });
}
assert(westPicks>=3);
let westDetailPicks=0;
for (const node of scene.children.filter(n=>n.userData.group==='west_details')) {
  node.traverse(m=>{
    if (!m.isMesh) return;
    const a=m.geometry.index.getX(0), p=m.geometry.attributes.position;
    const point={x:p.getX(a),z:p.getZ(a)};
    assert.equal(index.fromHit({object:m,point}),west[0]);
    westDetailPicks++;
  });
}
assert.equal(westDetailPicks,Object.keys(westModel.details.parts).length);
// Check that the tour approach has room for a street-level landing outside
// the footprint along the same sightline used by the viewer.
const tour = JSON.parse(readFileSync(path('reports/tours.json'))).find(s=>s.id==='tour_west');
const [px,pn]=tour.position, [tx,tn]=tour.target;
const length=Math.hypot(px-tx,pn-tn);
let westLanding,clear=0;
for (let d=13;d<=210;d++) {
  const x=tx+(px-tx)*d/length,z=-tn-(pn-tn)*d/length;
  const open=ground(x,z)!==null && [[0,0],[.34,0],[-.34,0],[0,.34],[0,-.34]]
    .every(([dx,dz])=>!ground.blocked(x+dx,z+dz));
  clear=open?clear+1:0;
  if (clear>=6) { westLanding=[x,ground(x,z),z]; break; }
}
assert(westLanding && !school.inside(westLanding[0],westLanding[2]));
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
assert.equal(coverage.solid_count,cityBuildings);
assert.equal(coverage.merged,siteVisits+cityBuildings-1);
assert.equal(survey.sites[0].id,index.list.length+1);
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
const result={sha256,siteVisits,surveySteps,clarendonLots:lots.length,clarendonHomes:homes.size,bccArea:community.area,bccEyeHeight:community.eye,buildings:index.list.length,
  cityBuildings,westBuildings,westSamples,westPicks,westDetailPicks,westLanding,westArea:school.area,westEyeHeight:school.eye,tally,short,steps,minRadius,minEye,failures:failed.length};
console.log(result);
if (failed.length) console.log(failed.slice(0,8));
assert.equal(failed.length,0);
assert.equal(index.list.length,report.buildings);
assert.equal(tally.west,westBuildings);
assert.equal(Object.values(tally).reduce((sum,n)=>sum+n,0),cityBuildings+westBuildings);
for (const [family,n] of Object.entries(tally)) assert.equal(n,report.readback.closed_solids[family]);
if (process.argv.includes('--report')) writeFileSync(path('reports/rooms.json'),JSON.stringify(result,null,2)+'\n');
