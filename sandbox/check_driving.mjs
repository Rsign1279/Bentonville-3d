// Run with node sandbox/check_driving.mjs after building the streets and GLB.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { gzipSync } from 'node:zlib';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { driver } from './driving.js';
import { buildGround } from './ground.js';

const file = (path) => readFileSync(new URL('../' + path, import.meta.url));
const raw = file('reports/drive.json'), drive = JSON.parse(raw);
assert(gzipSync(raw).length < 1_800_000);
const flat = Object.assign(() => .065, {blocked: () => false, terrain: () => 0});

// Isolated control tests. No fixture coordinates enter the city model.
const fixture = { drive: {
  names: ['North', 'East', 'Overpass'],
  ways: [[1, 0, 0, 1200, 0, 8000, 0, 0, 0, -8000],
         [2, 1, 0, 1200, -8000, 0, 0, 0, 8000, 0],
         [3, 2, 1, 1500, -8000, 4500, 8000, 4500]],
} };
function run(car, seconds, throttle=1, steer=0, brake=false, check=null) {
  let s;
  for(let i=0; i<seconds*30; i++) {
    s=car.step(1/30, throttle, steer, brake);
    assert(Number.isFinite(s.speed + s.x + s.z + s.yaw));
    if(check) check(s);
  }
  return s;
}
for(const turn of [-1,0,1]) {
  const d = driver(fixture,flat);
  const start=d.start(0,70,0);
  assert.equal(start.street,'North');
  const s=run(d,9,1,turn);
  if (turn===0) assert(s.z<0 && s.x===0 && s.street==='North');
  else assert(s.x*turn>0 && s.z===0 && s.street==='East');
  assert.equal(run(d,2,0,0,true).speed,0);
  const back=run(d,11,-1);
  assert(back.z>0 && back.speed<0 && back.street==='North');
}
const pulse=driver(fixture,flat);
pulse.start(0,30,0);
const approaching=run(pulse,3);
assert(approaching.z>8 && approaching.z<10);
pulse.step(1/30,1,-1);
const queued=run(pulse,2);
assert(queued.street==='East' && queued.x<0);
const rolling=run(pulse,1,0);
assert(rolling.speed>0 && rolling.speed<queued.speed && rolling.x<queued.x);
const blocked=driver(fixture, Object.assign(() => .065, {blocked: (x,z)=>z<60}));
blocked.start(0,70,0);
const stop=run(blocked,4);
assert(stop.z>=60 && stop.z<60.4 && stop.speed===0);
const grass=driver(fixture, Object.assign(() => 0, {blocked: ()=>false, terrain:()=>0}));
assert.equal(grass.start(0,50,0),null);
const dead=driver(fixture, flat);
assert(Math.abs(dead.start(40,45,-Math.PI/2).yaw - Math.PI/2)<1e-6);
assert.equal(run(dead,8).speed,0);
assert(run(dead,3,-1).x<80);

// Real road and building geometry. Texture decoding is covered separately.
globalThis.self = globalThis;
globalThis.createImageBitmap = async () => ({ width: 1, height: 1 });
const data = file('realtime/Bentonville.glb');
const { scene } = await new GLTFLoader().parseAsync(
  data.buffer.slice(data.byteOffset, data.byteOffset + data.length), '',
);
const ground = buildGround(scene), car=driver({drive},ground);
// Probe three sections of every parked vehicle, including the shared white paint.
const parked=JSON.parse(file('reports/streetscape.json')).vehicles_local_e_n_deg_paint;
assert.equal(parked.length,182);
assert.equal(parked.filter(v=>v[3]==='w').length,56);
for(const [x,y,deg,color] of parked) {
  const a=deg*Math.PI/180;
  for(const d of [-1.8,0,1.8]) {
    assert(ground.blocked(x+d*Math.cos(a),-y-d*Math.sin(a)), 'Missing car collision at '+[x,y,d,color]);
  }
}
console.log('Verified',parked.length*3,'collision probes for',parked.length,'parked vehicles');
let samples=0, missing=0, blockedCenters=0, oneWay=0, positions=0;
for (const row of drive.ways) {
  oneWay += row[2];
  assert(row[3]>0 && row[3]<=3000);
  for (let j=4;j+3<row.length;j+=2) {
    const dx=row[j+2]-row[j], dz=row[j+3]-row[j+1];
    const n=Math.ceil(Math.hypot(dx,dz)/300);
    assert(n>0);
    positions++;
    for(let i=0; i<n; i++) {
      const x=(row[j]+dx*(i+.5)/n)/100, z=(row[j+1]+dz*(i+.5)/n)/100;
      samples++;
      const y=ground(x,z);
      if (!Number.isFinite(y) || y<ground.terrain(x,z)+.035) missing++;
      if (ground.blocked(x,z)) blockedCenters++;
    }
  }
}
console.log({samples, missing, blockedCenters, oneWay, positions});
assert(missing < samples * .01 && blockedCenters < samples * .01);
let checked = 0;
function verify(s) {
  assert(!ground.blocked(s.x,s.z));
  assert(ground(s.x,s.z) >= ground.terrain(s.x,s.z) + .035);
  checked++;
}
assert.equal(car.start(-7416,-1624,0),null); // Separate West High School site
assert.equal(car.start(-7416,-1390,0),null);
const initial=car.start(535,-840,0);
assert.equal(initial.street,'Southwest 2nd Street');
const turned = run(car,15,1,1,false,verify);
assert.equal(turned.street,'Southwest A Street');
assert(turned.z < -870 && turned.speed > 0);
const start=car.start(3257.23,-2192.51,0);
assert(start.street.includes('I-49'));
const end=run(car,100,1,0,false,verify);
assert(end.street.includes('I-49') && end.speed > 20);
assert(Math.hypot(end.x-start.x,end.z-start.z) > 2000);
console.log({ways: drive.ways.length, names: drive.names.length, gzip: gzipSync(raw).length,
  checked, downtown: turned.street, interstate: end.street, highwaySpeed: end.speed});
