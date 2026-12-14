// Regression suite with the published city GLB and the production driver.
// Run from any working directory with node sandbox/check_physics.mjs.
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {buildGround} from './ground.js';
import {createPhysics} from './physics.js';
import {driver} from './driving.js';

const file=path=>readFileSync(new URL('../'+path,import.meta.url));
const report=name=>JSON.parse(file('reports/'+name+'.json'));
const data=file('realtime/Bentonville.glb');
assert.equal(createHash('sha256').update(data).digest('hex'),report('realtime').readback.sha256);
globalThis.self=globalThis;
globalThis.createImageBitmap=async()=>({width:1,height:1});
const {scene:root}=await new GLTFLoader().parseAsync(
  data.buffer.slice(data.byteOffset,data.byteOffset+data.length),'');
const streams=file('realtime/Creeks.glb');
const {scene:channels}=await new GLTFLoader().parseAsync(
  streams.buffer.slice(streams.byteOffset,streams.byteOffset+streams.length),'');
channels.traverse(m=>{
  if(!m.isMesh)return;
  m.userData.group='water';
  m.material.name='Water tone • creek';
});
const baseCity=process.argv.includes('--base-city');
if(!baseCity)root.add(channels);
const ground=buildGround(root),habitat=file('reports/habitat.bin');
const cfg={habitat:habitat.toString('base64'),drive:report('drive')};
const physics=await createPhysics(root,ground,cfg);
const {sweep,clear,stats}=physics;
assert.match(stats.engine,/^Rapier /);
assert.equal(stats.trees,115000);
assert.equal(stats.rockShapes,baseCity?8002:7990);
assert.equal(stats.tiles,111361);
assert.deepEqual(stats.triangles,{
  terrain:217872,edge:9768,building:1639224,pole:201764,pavement:1697106,
  car:106336,structure:388810,fence:9864,tree:128680,bridge:3876,
});
console.log('Verified city collider source',JSON.stringify(stats));

function required(a,b,kind,mode='fly',yaw=0){
  const hit=sweep(a,b,mode,yaw);
  assert(hit&&Number.isFinite(hit.toi)&&hit.toi>=0&&hit.toi<1,
    'Missed crossing '+JSON.stringify({a,b,hit,kind}));
  if(kind)assert.equal(hit.kind,kind,JSON.stringify({a,b,hit}));
  return hit;
}
function at(x,z,eye=1.32){
  const y=ground(x,z);
  assert(Number.isFinite(y));
  return {x,y:y+eye,z};
}

// Check downhill and upward casts at live DEM positions, independently
// centered on rendered top triangles and on the actual boundary skirts.
const samples={terrain:0,west:0,edge:0,westEdge:0,building:0,tree:0,rock:0,
  fence:0,pole:0,bridge:0,car:0,clearFrames:0};
const targets=new Map([
  ['Facade and footing','building'],['Fence timber','fence'],['Galvanized posts','pole'],
  ['Bridge edge barrier','bridge'],
]);
root.traverse(obj=>{
  if(!obj.isMesh)return;
  const name=obj.material.name,group=obj.userData.group||obj.parent.userData.group;
  if(obj.isInstancedMesh){
    if(!/Broadleaf|Needleleaf/.test(name))return;
    const m=obj.instanceMatrix.array;
    for(let i=0;i<obj.count;i+=Math.ceil(obj.count/9)){
      const x=m[16*i+12],z=m[16*i+14],y=m[16*i+13]+m[16*i+5]*.1;
      assert(!clear({x,y,z},'fly'),'camera allowed in trunk at '+[x,y,z]);
      const hit=required({x:x-4,y,z},{x:x+4,y,z});
      if(hit.kind==='tree')samples.tree++;
    }
    return;
  }
  const map=group==='terrain'||group==='west_ground';
  const edge=map&&/cut earth/i.test(name);
  if(!map&&!targets.has(name))return;
  const p=obj.geometry.attributes.position,f=obj.geometry.index.array;
  const stride=edge?3:map?f.length:3*Math.ceil(f.length/60);
  for(let i=0;i<f.length;i+=stride){
    const a=f[i],b=f[i+1],c=f[i+2];
    const x=(p.getX(a)+p.getX(b)+p.getX(c))/3;
    const z=(p.getZ(a)+p.getZ(b)+p.getZ(c))/3;
    const y=(p.getY(a)+p.getY(b)+p.getY(c))/3;
    if(edge){
      // Use high altitude to isolate edge guards. Cross the middle of a
      // true boundary from either direction. Even far endpoints outside
      // terrain must hit at the wall, not rely on a null-height fallback.
      if(i%(group==='terrain'?291:57))continue;
      const j=p.getX(a)===p.getX(b)&&p.getZ(a)===p.getZ(b)?c:b;
      const dx=p.getX(j)-p.getX(a),dz=p.getZ(j)-p.getZ(a),length=Math.hypot(dx,dz);
      if(!length||Math.abs((p.getX(c)-p.getX(a))*dz-(p.getZ(c)-p.getZ(a))*dx)>.0001)continue;
      const start={x:p.getX(a)+dx/2+dz*3/length,y:900,z:p.getZ(a)+dz/2-dx*3/length};
      const end={x:start.x-dz*6/length,y:900,z:start.z+dx*6/length};
      const hit=required(start,end,'edge');
      assert(hit.toi>.35&&hit.toi<.55,'edge time fraction '+hit.toi);
      samples[group==='terrain'?'edge':'westEdge']++;
    }else if(map){
      // The near skyward pass can hit a tree, roof or pavement first. A
      // short rising cast from below should detect the other side as well.
      if(samples.terrain>60&&group==='terrain')continue;
      assert(Math.abs(ground.terrain(x,z)-y)<.005);
      const hit=required({x,y:y+26,z},{x,y:y-2,z});
      if(hit.kind==='terrain')samples[group==='terrain'?'terrain':'west']++;
      required({x,y:y-3,z},{x,y:y+4,z});
    }else{
      const kind=targets.get(name);
      const point={x,y,z};
      assert(!clear(point,'fly'),'camera allowed on '+name+' mesh');
      const hit=required({x:x-1.1,y,z},{x:x+1.1,y,z});
      if(hit.kind===kind)samples[kind]++;
    }
  }
});

for(let i=0;i<habitat.length&&samples.rock<20;i+=6){
  if(habitat[i+4]!==3)continue;
  const x=habitat.readInt16LE(i)*.5,z=-habitat.readInt16LE(i+2)*.5;
  const y=ground.terrain(x,z);
  if(!Number.isFinite(y)||ground.blocked(x,z)||ground(x,z)>y+.018)continue;
  const hit=required({x,y:y+1,z},{x,y:y-1,z});
  if(hit.kind==='rock')samples.rock++;
}
for(const [x,n] of report('streetscape').vehicles_local_e_n_deg_paint){
  const start=at(x,-n,1.96),end=at(x,-n,.45);
  const hit=required(start,end);
  if(hit.kind==='car')samples.car++;
  assert(!clear(at(x,-n),'car'),'Unblocked parked car center');
}
console.log('Map probes',JSON.stringify(samples));
for(const name of ['terrain','west','edge','westEdge','tree','rock','building','fence','pole','bridge','car'])
  assert(samples[name]>0,'No direct hit for '+name);
assert.equal(samples.terrain,61);
assert.equal(samples.edge,99);
assert.equal(samples.westEdge,13);
assert.equal(samples.tree,31);
assert.equal(samples.rock,20);
assert.equal(samples.car,182);
assert.deepEqual([samples.building,samples.fence,samples.pole,samples.bridge],[2284,10,32,22]);

// Repeat the two control routes using the production swept chassis.
// Verify endpoint overlap separately at every output frame.
for(const [x,z,turn,seconds] of [[535,-840,1,15],[3257.23,-2192.51,0,100]]){
  const car=driver(cfg,ground,physics);
  const initial=car.start(x,z,0);
  let state=initial;
  for(let frame=0;frame<seconds*30;frame++){
    state=car.step(1/30,1,turn);
    assert(!state.impact,JSON.stringify({frame,state}));
    assert(clear(at(state.x,state.z),'car',state.yaw),'Unresolved overlap at '+JSON.stringify(state));
    samples.clearFrames++;
  }
  if(turn){
    assert.equal(state.street,'Southwest A Street');
    assert(state.z< -870&&state.speed>0);
  }else{
    assert(state.street.includes('I-49')&&state.speed>20);
    assert(Math.hypot(state.x-initial.x,state.z-initial.z)>2000);
  }
}
assert(stats.resident<=16&&stats.loaded>stats.resident);
assert(stats.casts>10000&&stats.overlaps>=3450);
console.log('PHYSICS PASS',JSON.stringify(samples),stats.casts,'CCD casts,',stats.resident,'resident tiles');
physics.dispose();
assert.equal(stats.resident,0);
