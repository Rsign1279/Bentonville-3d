// No renderer or network. Use the actual street network and city solids after
// checking the traffic controller and the pedestrian rigs in isolation.
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {buildGround} from './ground.js';
import {createPhysics} from './physics.js';
import {pedestrian} from './pedestrians.js';
import {trafficPhysics,signal,createTraffic} from './traffic.js';

const file=path=>readFileSync(new URL('../'+path,import.meta.url));
const report=name=>JSON.parse(file('reports/'+name+'.json'));
const cfg={drive:report('drive'),traffic:report('traffic'),habitat:file('reports/habitat.bin').toString('base64')};
const data=file('realtime/Bentonville.glb');
globalThis.self=globalThis;
globalThis.createImageBitmap=async()=>({width:1,height:1});
const {scene:city}=await new GLTFLoader().parseAsync(
  data.buffer.slice(data.byteOffset,data.byteOffset+data.length),'');
const ground=buildGround(city);
const physics=await createPhysics(city,ground,cfg);

// Test every live wardrobe and a full gait cycle. Count geometric edges
// per indexed surface, reject degenerate faces, check sole support in metres.
let maxTriangles=0,maxFootError=0;
const shirts=new Set(),fabric=new T.MeshStandardMaterial({vertexColors:true});
for(let j=1;j<=18;j++){
  const actor=pedestrian(Math.imul(j,2246822519)>>>0,fabric);
  const g=actor.mesh.geometry;
  shirts.add(g.attributes.color.array.slice(90,93).join(','));
  maxTriangles=Math.max(maxTriangles,g.index.count/3);
  const a=new T.Vector3(),b=new T.Vector3(),c=new T.Vector3(),normal=new T.Vector3();
  for(let frame=0;frame<32;frame++){
    actor.walk(frame*Math.PI/16,1);
    g.computeBoundingBox();
    maxFootError=Math.max(maxFootError,Math.abs(g.boundingBox.min.y*actor.height));
    const h=g.boundingBox.max.y*actor.height;
    assert(h>1.5&&h<1.94);
    assert(g.attributes.normal.array.every(Number.isFinite));
    const edges=new Map();
    let volume=0;
    for(let i=0;i<g.index.count;i+=3){
      const u=g.index.getX(i),v=g.index.getX(i+1),w=g.index.getX(i+2);
      a.fromBufferAttribute(g.attributes.position,u);
      b.fromBufferAttribute(g.attributes.position,v);
      c.fromBufferAttribute(g.attributes.position,w);
      volume+=a.dot(normal.crossVectors(b,c))/6;
      assert(normal.crossVectors(b.sub(a),c.sub(a)).length()>1e-7);
      if(frame===0)for(const [l,r] of [[u,v],[v,w],[w,u]]){
        assert(!edges.has(l*4096+r));
        edges.set(l*4096+r,r*4096+l);
      }
    }
    assert(volume>.04&&volume<.18);
    for(const reverse of edges.values())assert(edges.has(reverse));
  }
}
assert(shirts.size>=6);
assert(maxFootError<.008);
console.log('18 walkers, 576 poses', {maxTriangles,maxFootError,shirts:shirts.size});

const flat=()=>0,open={clear:()=>true,sweep:()=>null};
for(const walk of [true,false]){
  const actor={x:3210,y:0,z:5000,walk,yaw:0};
  const dynamic=trafficPhysics(open,[actor]);
  const p=z=>({x:3210,y:1.32,z:5000+z});
  for(const mode of ['car','walk','fly']){
    assert(!dynamic.clear(p(0),mode));
    assert(dynamic.clear(p(8),mode));
    const hit=dynamic.sweep(p(35),p(-35),mode,0,.17);
    assert(hit&&hit.toi>.4&&hit.toi<.5&&hit.kind===(walk?'pedestrian':'car'));
  }
  const near={toi:.07,kind:'wall'};
  assert.equal(trafficPhysics({sweep:()=>near},[actor]).sweep(p(35),p(-35),'car'),near);
}

// A single synthetic test road isolates the direction, timer, stopping
// distance, queue and player guard. No fixture geometry enters the scene.
for(let i=0;i<340;i++){
  const north=signal(i/10,0,-1),east=signal(i/10,1,0);
  assert(north==='red'||east==='red');
  assert.equal(signal(i/10,-1,0),east);
}
assert.deepEqual([0,12,15,17,29,32,34].map(t=>signal(t,1,0)),
  ['red','red','red','green','yellow','red','red']);
for(const kind of [0,2]){
  const sample={drive:{ways:[[1,0,1,800,-6000,0,0,0,6000,0,14000,0]]},
    traffic:{widths:{1:600},controls:[[1,0,0,kind,10000,0]],paths:[]}};
  const c=createTraffic(new T.Scene(),sample,flat,open);
  const p={x:-12,y:1.68,z:8};
  c.update(p,0,null,0,0,false);
  const car=c.agents.find(a=>a.x<0);
  assert(car);
  const lamp=c.lampsNear[0]?.mesh.geometry.attributes.color;
  if(kind===2)assert(lamp.getX(48)>1&&lamp.getY(0)<.1);
  let firstCross=Infinity,stopped=0;
  for(let i=1;i<=200;i++){
    c.update(p,.1,null,0,0,false);
    if(Math.abs(car.x+3)<.01&&car.speed===0)stopped+=.1;
    if(car.x>=0)firstCross=Math.min(firstCross,i/10);
    if(kind===2&&i<=170)assert(car.x<=-3+1e-6);
  }
  assert(firstCross<20);
  if(kind===2){
    assert(firstCross>=17&&stopped>10);
    assert(lamp.getY(0)>1&&lamp.getX(48)<.1);
  }else assert(firstCross>=6&&firstCross<10&&stopped>=1.19);
  const barrier={x:27,z:0,yaw:Math.PI/2};
  for(let i=0;i<120;i++)c.update(p,.1,barrier,0,0,false);
  for(const a of c.agents)assert(Math.abs(a.x-barrier.x)>4.5);
  if(kind===2)assert(Math.abs(car.x-barrier.x-(-5.36))<.1&&car.brake);
  console.log(kind===2?'Signal':'Stop sign',{firstCross,stopped:+stopped.toFixed(2)});
}

const street=createTraffic(city,cfg,ground,physics);
const {roads,walks,masts}=street.net;
assert.equal(new Set(cfg.drive.ways.map(row=>row[0])).size,Object.keys(cfg.traffic.widths).length);
assert.equal(masts.length,report('furniture').assets.vehicle_signal);
assert.equal(new Set(roads.filter(e=>e.control?.kind===2).map(e=>e.control.id)).size,masts.length);
assert(roads.length>27000&&walks.length>12000);
for(const e of roads){
  assert(e.len>0&&Number.isFinite(e.yaw));
  if(e.offset)assert(e.offset>=1.25&&e.offset<=1.82);
  if(e.next){
    assert.equal(e.b,e.next.a);
    assert(Math.hypot(e.x+e.dx*e.len-e.next.x,e.z+e.dz*e.len-e.next.z)<1e-6);
  }
}
const ordered=[...masts].sort((a,b)=>Math.hypot(a.x,a.z)-Math.hypot(b.x,b.z));
const sample=ordered.filter((_,i)=>!(i%10));
const results=[];
for(const [level,carLimit,walkLimit,callLimit,faceLimit] of [
  [0,3,3,16,14000],[1,5,5,31,21000],[2,7,8,45,31000],[3,10,11,64,42000]]){
  let maxCalls=0,maxFaces=0,totalCars=0,totalWalkers=0,travel=0;
  for(const m of sample){
    const p={x:m.x,z:m.z,y:ground(m.x,m.z)+1.68};
    const tick=dt=>street.update(p,dt,null,.3,level,false);
    const snapshot=()=>street.agents.map(a=>[a.id,a.x,a.z]);
    tick(0);
    const first=snapshot();
    street.update(p,0,null,.3,level,true);
    assert.equal(street.root.children.length,0);
    tick(0);
    assert.deepEqual(snapshot(),first);
    const original=[...street.agents];
    assert(street.lampsNear.some(l=>l.control===m));
    for(let i=0;i<12;i++){
      tick(.1);
      let calls=0,faces=0;
      street.root.traverseVisible(o=>{
        if(!o.isMesh)return;
        calls++;
        faces+=(o.geometry.index?.count??o.geometry.attributes.position.count)/3*(o.isInstancedMesh?o.count:1);
      });
      maxCalls=Math.max(maxCalls,calls);maxFaces=Math.max(maxFaces,faces);
      const cars=street.agents.filter(a=>!a.walk);
      const walkers=street.agents.filter(a=>a.walk);
      assert(cars.length<=carLimit&&walkers.length<=walkLimit);
      if(i===0){totalCars+=cars.length;totalWalkers+=walkers.length;}
      for(const a of street.agents){
        assert(Math.abs(a.y-ground(a.x,a.z))<.001);
        assert(a.speed>=0&&a.speed<31);
        assert(Math.hypot(a.x-a.edge.x-a.s*a.edge.dx,a.z-a.edge.z-a.s*a.edge.dz)<1e-6);
        const others=street.agents.filter(b=>b!==a);
        const body={x:a.x,z:a.z,y:a.y+(a.walk?1.68:1.32)};
        assert(trafficPhysics(open,others).clear(body,a.walk?'walk':'car',a.yaw));
      }
    }
    travel+=original.reduce((sum,a)=>sum+a.distance,0);
    street.update(p,0,null,0,level,true);
  }
  assert(totalCars>=25&&totalWalkers>=20&&travel>100);
  assert(maxCalls<=callLimit&&maxFaces<=faceLimit,JSON.stringify({level,maxCalls,maxFaces}));
  results.push({level,maxCalls,maxFaces,totalCars,totalWalkers,travel:+travel.toFixed(2)});
}
physics.dispose();
console.log('Verified mapped traffic', {
  lanes:roads.length,walks:walks.length,masts:masts.length,sites:sample.length,results});
