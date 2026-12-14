// Browser-only test harness. Nothing here is imported by the city or the exports.
import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { buildGround } from './ground.js';
import { driver } from './driving.js';
import { createPhysics } from './physics.js';

const round = (n) => Number(n.toFixed(4));
function requireTest(test, note, data) {
  if (!test) throw Error(note + ' ' + JSON.stringify(data));
}
const report = { fixtures: [], casts: [], city: [], extra: [] };

// Insert a virtual lane on the terrain for negative tests. Mapped roads ordinarily
// avoid buildings and trees, and ground.blocked would otherwise hide a missed
// physics contact. The actual collision mesh is left entirely unchanged.
function approach(physics, ground, {label, x, z=0, side=1, kind, city=false, margin=2.05, max=3.6}) {
  const distance = city ? 144 : 370, limit = city ? 30 : 55;
  const begin = z + distance * side;
  const target = z - (city ? 175 : 470) * side;
  const cm = v => Math.round(v*100);
  const drive = {names:[label], ways:[[1,0,1,limit*100,cm(x),cm(begin),cm(x),cm(target)]]};
  const lane = Object.assign((x,z)=>{
    const h = ground.terrain(x,z);
    return h === null ? null : h+.065;
  }, { terrain:ground.terrain, blocked:()=>false });
  const car = driver({drive}, lane, physics);
  const start = car.start(x,begin,side===1?0:Math.PI);
  requireTest(start && Math.abs(start.z-begin)<.01, label+' failed to launch',start);
  function verify(s) {
    const pos={x:s.x,z:s.z,y:lane(s.x,s.z)+1.32};
    requireTest(physics.clear(pos,'car',s.yaw),label+' overlaps at reported position',s);
  }
  let s, hit, min=Infinity, samples=0, peak=0;
  // A sequence of smooth frames interrupted by long frames. At 55 m/s
  // the largest step requests 13.75 metres, over a thousand wall thicknesses.
  for (let frame=0; frame<320; frame++) {
    const dt=[1/60,1/30,.08,.25][frame%4];
    s=car.step(dt,1);
    verify(s);
    const gap = side*(s.z-z);
    min=Math.min(min,gap);
    peak=Math.max(peak,s.speed);
    samples++;
    requireTest(Number.isFinite(gap+s.speed+s.x) && gap>=margin,
      label+' penetrated the obstacle', {s,gap,frame});
    if (s.impact) { hit=s.impact; break; }
  }
  requireTest(hit && hit.kind===kind && hit.toi>=0 && hit.toi<=1,
    label+' missed expected production contact', {s,min,kind,peak});
  requireTest(hit.speed>limit*.9 && min<=max && Math.abs(s.speed)<hit.speed*.3,
    label+' failed speed or stopping bounds', {hit,min,peak,s});
  const post = s.speed;
  requireTest(post<0 && post>=-1.66,label+' missing damped recoil',s);
  for (let i=0;i<20;i++) {
    s=car.step(.08,1);
    verify(s);
    min=Math.min(min,side*(s.z-z));
    requireTest(!s.impact && min>=margin && s.speed<=0 && Math.abs(s.speed)<hit.speed*.3,
      label+' crossed obstacle under held throttle',s);
  }
  requireTest(s.speed===0,label+' did not settle',s);
  const stopped = s.z;
  for (let i=0;i<35;i++) {s=car.step(.08,-1); verify(s);}
  requireTest((s.z-stopped)*side>2 && s.speed<0,label+' could not back away',s);
  const detail={label,x,z,side,kind,peak_mps:round(peak),impact_mps:round(hit.speed),
    outgoing_mps:round(post),closest_center_m:round(min),frames_to_hit:samples,
    reverse_distance_m:round((s.z-stopped)*side)};
  if(city && kind==='terrain') {
    const grade=(ground.terrain(x,z-side*32)-ground.terrain(x,z))/32;
    requireTest(grade>.55,label+' is no longer a steep terrain test',grade);
    detail.rise_per_metre=round(grade);
  }
  (city ? report.city : report.fixtures).push(detail);
  console.log('Checked '+label+' at '+detail.impact_mps+' m/s, minimum center gap '+detail.closest_center_m+' m');
}

// An unobstructed start AND end make a pure end-position test fail. This
// deliberately bypasses the car's integration substeps for a second CCD check.
function through(physics, x, kind, mode, y, from, to) {
  const a={x,y,z:from}, b={x,y,z:to}, heading=from>to?0:Math.PI;
  const hit=physics.sweep(a,b,mode,heading);
  requireTest(physics.clear(a,mode,heading)&&physics.clear(b,mode,heading),
    'Sweep endpoint was obstructed',{a,b,mode});
  requireTest(hit && hit.kind===kind && hit.toi>0 && hit.toi<.51,
    'Sweep crossed barrier',{a,b,mode,kind,hit});
  const gap = Math.sign(from)*(from+(to-from)*hit.toi);
  requireTest(gap>0 && (mode!=='car' || gap>=2.05),'Late contact',{mode,kind,gap});
  report.casts.push({kind,mode,from,to,toi:round(hit.toi),center_m:round(gap)});
}

function fixtureMesh(scene,group,name,geometry,x=0,y=0,z=0) {
  const m=new T.Mesh(geometry,new T.MeshBasicMaterial());
  m.material.name=name;
  m.name=name;
  m.userData.group=group;
  m.position.set(x,y,z);
  scene.add(m);
}

// Swept height profiles use real triangles with positive-Y normals. These are
// isolated stress cases in metres and never become geographical data.
function ribbon(scene, x, profile) {
  const pts=[], idx=[];
  for (const [z,y] of profile) {
    const n=pts.length/3;
    pts.push(x-8,y,z,x+8,y,z);
    if (n) idx.push(n-2,n-1,n,n,n-1,n+1);
  }
  const g=new T.BufferGeometry();
  g.setAttribute('position',new T.Float32BufferAttribute(pts,3));
  g.setIndex(idx);
  g.computeVertexNormals();
  fixtureMesh(scene,'terrain','Terrain course',g);
}

async function fixtures() {
  const root = new T.Scene();
  const lanes = [
    ['thin wall','building','buildings','Masonry',new T.BoxGeometry(9,4,.01),2],
    ['trunk','tree','trees','Bark',new T.CylinderGeometry(.13,.15,5,16),2.5],
    ['pole','pole','furniture','Steel post',new T.CylinderGeometry(.026,.026,4,12),2],
    ['fence','fence','streetscape','Fence timber',new T.BoxGeometry(10,.22,.028),1.08],
    ['parked car','car','streetscape','Vehicle graphite',new T.BoxGeometry(4.3,1.25,1.8),.85],
    ['bridge pier','bridge','places','Bridge support',new T.BoxGeometry(1,6,1),3],
  ];
  for (const [i,[, ,group,name,geometry,y]] of lanes.entries()) {
    ribbon(root,i*24,[[500,0],[-500,0]]);
    fixtureMesh(root,group,name,geometry,i*24,y);
  }
  ribbon(root,144,[[500,0],[0,0],[-10,8.5],[-500,8.5]]);
  ribbon(root,168,[[500,0],[0,0],[-18,135],[-500,135]]);
  ribbon(root,192,[[500,0],[0,0],[-.05,14],[-500,14]]);
  ribbon(root,216,[[500,0],[-500,0]]);
  fixtureMesh(root,'rocks','Stone cover',new T.IcosahedronGeometry(1.2,1),216,.2,0);
  ribbon(root,240,[[500,0],[0,0]]);
  fixtureMesh(root,'terrain','Cut earth',new T.PlaneGeometry(16,3),240,-1.5);
  ribbon(root,264,[[500,0],[-500,0]]);
  fixtureMesh(root,'places','Bridge span',new T.BoxGeometry(12,.4,8),264,4.7);
  ribbon(root,240,[[-7,0],[-500,0]]);
  fixtureMesh(root,'terrain','Cut earth',new T.PlaneGeometry(16,3),240,-1.5,-7);
  ribbon(root,288,[[500,0],[-500,0]]);
  fixtureMesh(root,'buildings','Masonry',new T.BoxGeometry(10,10,10),288,5);
  ribbon(root,312,[[500,0],[-500,0]]);
  fixtureMesh(root,'places','Bridge support',new T.BoxGeometry(2,6,2),312,-.5);
  const ground=buildGround(root);
  const physics=await createPhysics(root,ground,{});
  try {
    for (const [i,[label,kind]] of lanes.entries()) {
      const x=i*24;
      approach(physics,ground,{label,x,kind});
      // 11 m falls inside a single Rapier cast interval. The second
      // length checks both sides of a multi-cast segment boundary.
      for (const direction of [1,-1]) {
        for (const half of [5.5,12]) {
          const from=direction*half;
          through(physics,x,kind,'car',1.385,from,-from);
          through(physics,x,kind,'fly',1.08,from,-from);
          through(physics,x,kind,'walk',1.68,from,-from);
          through(physics,x,kind,'swim',1.08,from,-from);
        }
      }
    }
    // A front corner sweeps through a pole although neither endpoint
    // touches it. The pivot stays stationary throughout a 90-degree turn.
    const pivot={x:49.48,y:1.385,z:1.48};
    for (const [start,end] of [[0,-Math.PI/2],[-Math.PI/2,0]]) {
      requireTest(physics.clear(pivot,'car',start)&&physics.clear(pivot,'car',end),
        'Pivot endpoints should be clear',pivot);
      const hit=physics.sweep(pivot,pivot,'car',start,end);
      requireTest(hit?.kind==='pole'&&hit.toi>0&&hit.toi<1,'Rotational pass-through',hit);
      report.extra.push({label:'pivot',from_rad:round(start),to_rad:round(end),toi:round(hit.toi)});
    }
    // Off-center impact, then a clean pass 10 cm outside the swept body.
    through(physics,5.1,'building','car',1.385,12,-12);
    requireTest(!physics.sweep({x:5.52,y:1.385,z:12},{x:5.52,y:1.385,z:-12},'car'),
      'Clearance outside a wall unexpectedly blocked');
    const under=physics.sweep({x:264,y:1.385,z:9},{x:264,y:1.385,z:-9},'car');
    const rising=physics.sweep({x:264,y:1.68,z:0},{x:264,y:12,z:0},'fly');
    requireTest(!under && rising?.kind==='bridge' && rising.toi>0 && rising.toi<.3,
      'Bridge failed to distinguish underpass from upward impact',{under,rising});
    report.extra.push({label:'bridge overpass',drive_clear:true,flight_toi:round(rising.toi)});
    const vertical=physics.sweep({x:264,y:200,z:16},{x:264,y:-150,z:16},'fly');
    requireTest(vertical?.kind==='terrain' && vertical.toi>.56 && vertical.toi<200/350,
      'Flight over terrain did not stop at surface',vertical);
    report.extra.push({label:'350 m vertical sweep',toi:round(vertical.toi)});
    // The endpoints both lie on modeled ground but a hole separates them.
    through(physics,240,'edge','fly',3200,12,-12);
    through(physics,240,'edge','walk',1.68,12,-12);
    through(physics,240,'edge','car',1.385,12,-12);
    // Swimmers may cross the old terrain surface to the new bed. Submerged
    // bridge supports stay solid and flying retains a terrain floor.
    through(physics,312,'bridge','swim',-1.5,5.5,-5.5);
    const dive=physics.sweep({x:312,y:2,z:8},{x:312,y:-2,z:8},'swim');
    const sink=physics.sweep({x:312,y:-2,z:8},{x:312,y:-3,z:8},'fly');
    requireTest(!dive && sink?.kind==='terrain' && sink.toi===0,
      'Incorrect floor treatment while submerged',{dive,sink});
    report.extra.push({label:'submerged terrain',swim_clear:true,flight_blocked:true});
    for (const mode of ['car','walk','fly','swim']) {
      const p={x:288,y:2,z:0};
      const tangent=physics.sweep({x:288,y:2,z:5},{x:289,y:2,z:5},mode);
      requireTest(!physics.clear(p,mode)&&tangent?.kind==='building'&&tangent.toi===0,
        'Failed closed-solid or wall-plane check',{mode,tangent});
      report.extra.push({label:'embedded and tangent',mode,blocked:true});
    }
    approach(physics,ground,{label:'rock',x:216,kind:'rock'});
    through(physics,216,'rock','car',1.385,12,-12);
    for (const mode of ['fly','car','walk']) {
      const y={fly:3200,car:1.385,walk:1.68}[mode];
      const hit=physics.sweep({x:240,y,z:5},{x:240,y,z:-5},mode);
      requireTest(hit && hit.kind==='edge' && hit.toi>0 && hit.toi<.5,
        'Failed full height world guard',{mode,hit});
      report.casts.push({kind:'edge',mode,from:5,to:-5,toi:round(hit.toi),center_m:round(5-10*hit.toi)});
    }
    for (const [label,x] of [['hill',144],['mountain',168],['cliff',192]]) {
      approach(physics,ground,{label,x,kind:'terrain',margin:1.55,max:3.25});
    }
  } finally { physics.dispose(); }
}

// Count source material triangles before building Rapier's spatial index.
// The bottom cap lies below the terrain. Vertical skirts become edge guards.
// Vegetation instances and streamed stone prototypes have separate counters.
function auditStatic(scene) {
  let city=0,west=0,cut=0,staticCount=0,terrain=0;
  scene.traverse(mesh=>{
    if (!mesh.isMesh||mesh.isInstancedMesh) return;
    const group=mesh.userData?.group||mesh.parent.userData?.group;
    if (group==='grove'||group==='water'||mesh.material.name==='Pool water tone') return;
    const geo=mesh.geometry;
    const count=(geo.index?.count??geo.attributes.position.count)/3;
    if (group==='terrain') city+=count;
    if (group==='west_ground') west+=count;
    if (group==='terrain'||group==='west_ground') {
      if (/cut earth/i.test(mesh.material.name)) {
        cut+=count;
        return;
      }
      terrain+=count;
    }
    staticCount+=count;
  });
  requireTest(city===230400 && west===2160 && cut===14688 &&
    terrain===city+west-cut,'Terrain audit',{city,west,cut,terrain});
  return {city,west,cut,staticCount,terrain};
}

async function city() {
  const binary=await (await fetch('/city.glb')).arrayBuffer();
  const {scene}=await new GLTFLoader().parseAsync(binary,'');
  const creeks=await new GLTFLoader().parseAsync(await (await fetch('/creeks.glb')).arrayBuffer(),'');
  creeks.scene.traverse(m=>{
    if(!m.isMesh)return;
    m.userData.group='water';
    m.material.name='Water tone • creek';
    m.castShadow=false;
  });
  scene.add(creeks.scene);
  const source=auditStatic(scene);
  const ground=buildGround(scene);
  const drive=await (await fetch('/drive.json')).json();
  const raw=new Uint8Array(await (await fetch('/habitat.bin')).arrayBuffer());
  let text='';
  for (let i=0;i<raw.length;i+=16384)
    text+=String.fromCharCode(...raw.subarray(i,i+16384));
  const cfg={drive,habitat:btoa(text)};
  const physics=await createPhysics(scene,ground,cfg);
  try {
    // Coordinates from reports/dimensions.csv. +Z points south.
    const courses=[
      {label:'City tree',kind:'tree',x:-3562.47,z:3847.50},
      {label:'City wall',kind:'building',x:4427.12,z:-2289.48,side:-1,margin:5,max:15},
      {label:'City lamp',kind:'pole',x:548.94,z:-321.63,side:-1},
      {label:'City white vehicle',kind:'car',x:1141.7,z:1943.00,side:-1,margin:3.6,max:5.5},
      {label:'City parked vehicle',kind:'car',x:1144.40,z:1943.00,side:-1,margin:3.6,max:5.5},
      {label:'City hill',kind:'terrain',x:-2552,z:-3064,side:-1,margin:1.2,max:3.25},
      // The last 32 m of the approach already climb 24.4%. Suspension
      // pitch lets the front axle ride up the transition onto the 62% grade.
      // Check the actual oriented collider every frame in addition to the
      // center remaining on the approach side of the mapped grade break.
      {label:'City hill ascending',kind:'terrain',x:-312,z:-6936,margin:.55,max:3.25},
    ];
    for (const spec of courses) approach(physics,ground,{city:true,...spec});
    // Two boundary segments on each terrain piece, approached from the
    // interior. There is no DEM beyond the vertical edge at each test point.
    const guards=[[-1704,-7832,-1],[-712,-6616,1],[-7880,-1144,-1],[-6952,-2104,1]];
    for (const [x,z,side] of guards) {
      const entry=ground(x,z+side*5);
      requireTest(Number.isFinite(entry)&&ground(x,z-side*5)===null,'Invalid city boundary',{x,z,side});
      for (const mode of ['walk','fly','car']) {
        const y=entry+{walk:1.68,fly:3200,car:1.32}[mode];
        const a={x,y,z:z+side*5},b={x,y,z:z-side*5};
        const hit=physics.sweep(a,b,mode,side===1?0:Math.PI);
        requireTest(hit?.kind==='edge' && hit.toi>0 && hit.toi<.5,
          'City edge failed to stop swept body',{a,b,mode,hit});
        report.extra.push({label:'map edge',x,z,side,mode,toi:round(hit.toi)});
      }
    }
    const car=driver(cfg,ground,physics);
    const start=car.start(3257.23,-2192.51,0);
    requireTest(start && start.street.includes('I-49'),'I-49 start',start);
    let s,peak=0;
    for (let i=0;i<3000;i++) {
      s=car.step(1/30,1);
      peak=Math.max(peak,s.speed);
      requireTest(!s.impact && !ground.blocked(s.x,s.z) &&
        ground(s.x,s.z)>=ground.terrain(s.x,s.z)+.035,
        'I-49 travel unexpectedly interrupted',{s,i});
    }
    const dist=Math.hypot(s.x-start.x,s.z-start.z);
    requireTest(dist>2000 && s.speed>20 && s.street.includes('I-49'),'I-49 travel',{s,dist,peak});
    const {engine,tiles,trees,rockShapes,triangles,resident}=physics.stats;
    const staticCount=Object.values(triangles).reduce((sum,n)=>sum+n,0)-triangles.edge;
    requireTest(engine.startsWith('Rapier ') && tiles>10000 && trees===115000 && rockShapes===7990 &&
      triangles.terrain===source.terrain && triangles.edge===9768 &&
      source.staticCount===staticCount && resident<=16,
      'City collider index incomplete',{source,staticCount,index:physics.stats});
    report.index={engine,tiles,trees,rockShapes,triangles,resident,source};
    report.interstate={frames:3000,metres_moved:round(dist),peak_mps:round(peak)};
  } finally { physics.dispose(); }
}

async function run() {
  await fixtures();
  await city();
  return report;
}
run().then(data=>{window.result=data;}).catch(e=>{window.failure=String(e.stack||e);});
