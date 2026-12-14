// Run node sandbox/check_motoring.mjs from the checkout. No network or WebGL.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {buildGround} from './ground.js';
import {createPhysics} from './physics.js';
import {driver} from './driving.js';
import {verges} from './verges.js';
import {animateCar,chaseRig,createCar,laneGuide,parkedCars,poseCar} from './motoring.js';

const file=path=>readFileSync(new URL('../'+path,import.meta.url));
const report=name=>JSON.parse(file('reports/'+name+'.json'));
const V=(...xyz)=>new T.Vector3(...xyz);
function approx(a,b,tol=1e-5){assert(Math.abs(a-b)<tol,a+' vs '+b);}
function valid(g){
  const {position:p,normal:n,color:c}=g.attributes;
  assert(p.count===n.count&&n.count===c.count);
  const f=g.index.array;
  assert(f.length%3===0&&f.length>0);
  for(let i=0;i<n.count;i++){
    approx(V().fromBufferAttribute(n,i).length(),1);
    for(const a of [c,p])assert(V().fromBufferAttribute(a,i).toArray().every(Number.isFinite));
  }
  let volume=0;
  for(let i=0;i<f.length;i+=3){
    const [a,b,c]=[f[i],f[i+1],f[i+2]];
    const u=V().fromBufferAttribute(p,a),v=V().fromBufferAttribute(p,b),w=V().fromBufferAttribute(p,c);
    const face=v.sub(u).cross(w.sub(u));
    assert(face.length()>1e-8);
    const normal=V().fromBufferAttribute(n,a).add(V().fromBufferAttribute(n,b)).add(V().fromBufferAttribute(n,c));
    assert(face.dot(normal)>0,'reversed triangle '+i/3);
    volume+=face.dot(u)/6;
  }
  assert(volume>0);
}

function budget(root){
  let draws=0,faces=0;
  root.traverseVisible(o=>{
    if(!o.isMesh)return;
    draws++;
    faces+=(o.isInstancedMesh?o.count:1)*o.geometry.index.count/3;
  });
  return {draws,faces};
}
const costs={};
for(const [detail,draws,faces] of [['hero',10,11000],['traffic',6,2300],['far',3,500]]){
  const car=createCar({detail}),wheels=car.getObjectByName('Axles');
  assert(wheels.isInstancedMesh&&wheels.count===4);
  costs[detail]=budget(car);
  assert(costs[detail].draws<=draws&&costs[detail].faces<=faces);
  for(const m of car.children){
    valid(m.geometry);
    assert(m.material.isMeshStandardMaterial);
    if(['Finish paint','Finish glass'].includes(m.name)){
      const shader={...T.ShaderLib.standard,uniforms:{}};
      m.material.onBeforeCompile(shader);
      assert(shader.fragmentShader.includes('inverseTransformDirection(reflect('));
      assert.equal(shader.uniforms.motorDim.value,0);
    }
  }
  const box=new T.Box3().setFromObject(car,true);
  assert(box.min.x>=-.92&&box.max.x<=.92&&box.min.z>=-2.2&&box.max.z<=2.2);
  assert(box.min.y>=-1e-4&&box.max.y<=1.55);
  const old=wheels.instanceMatrix.array.slice();
  const lit=key=>car.getObjectByName('Finish '+key).material.emissive.r;
  animateCar(car,{speed:-6,brake:true,dark:1,signal:1,steer:.17},.2);
  assert.notDeepEqual(old,wheels.instanceMatrix.array);
  if(detail!=='far')assert(lit('head')>1&&lit('tail')>1);
  if(detail==='hero')assert(lit('reverse')>1&&lit('left')===0&&lit('right')>1);
  animateCar(car,{speed:4,signal:1},.45);
  if(detail!=='far')assert(lit('head')<1&&lit('tail')<1);
  if(detail==='hero')assert(lit('reverse')===0&&lit('right')===0);
  poseCar(car,(x,z)=>.057*x-.09*z,{x:4,z:1,yaw:0});
  assert(V(0,1,0).applyQuaternion(car.quaternion).dot(V(-.057,1,.09).normalize())>.99999);
}
// Fine rear-window wires use a filtered pass in the live view only. The
// standalone car keeps all ten geometric wire elements when exported.
const filtered=createCar({heatedGlass:true});
costs.live=budget(filtered);
assert.equal(costs.live.faces,costs.hero.faces-200);
assert.equal(costs.live.draws,costs.hero.draws);
const shader={...T.ShaderLib.standard,uniforms:{}};
filtered.getObjectByName('Finish glass').material.onBeforeCompile(shader);
assert(shader.vertexShader.includes('coupeLocal=position;'));
assert(shader.fragmentShader.includes('fwidth(wire)'));
for(const m of filtered.children)valid(m.geometry);
// Fixture right-hand lanes with a turn onto a one-way road. Connected
// junction vertices must still match exactly in both directions of travel.
const straight=[1,0,0,1400,0,10000,0,5000,0,0],turn=[2,1,1,1200,0,0,10000,0];
const source={drive:{names:['North','East'],ways:[straight,turn]},traffic:{widths:{1:680,2:700}}};
const guided=laneGuide(source),flat=Object.assign(()=>.065,{blocked:()=>false,terrain:()=>0});
assert.equal(source.drive.ways.length,2);
assert.deepEqual(guided.drive.ways.map(row=>row[2]),[1,1,1]);
assert.deepEqual(guided.drive.ways[2],turn);
const test=driver(guided,flat);
approx(test.start(-1,42,Math.PI).x,-1.7);
approx(test.start(1,42,0).x,1.7);
let moved;
for(let i=0;i<240;i++)moved=test.step(1/30,1,1);
assert(moved.street==='East'&&moved.x>20);

// Colliding with the camera arm should shorten the shot, then retreat
// inside the vehicle, never jump the far side of the obstacle.
let toi=.7;
const clipped=chaseRig(new T.Group(),flat,{sweep(a,b,mode){assert.equal(mode,'fly');return {toi};}});
clipped.update({x:0,z:0,yaw:0,speed:0},0);
let lens=clipped.capture();
approx(V(...lens.eye).distanceTo(V(...lens.target)),6.45*toi-.065);
toi=.3;
assert.equal(clipped.capture(),null);

globalThis.self=globalThis;
globalThis.createImageBitmap=async()=>({width:1,height:1});
async function parse(name){
  const data=file('realtime/'+name+'.glb');
  return (await new GLTFLoader().parseAsync(data.buffer.slice(data.byteOffset,data.byteOffset+data.length),'')).scene;
}
const root=await parse('Bentonville'),channels=await parse('Creeks');
channels.traverse(m=>{
  if(!m.isMesh)return;
  m.userData.group='water';
  m.material.name='Water tone • creek';
});
root.add(channels);
const ground=buildGround(root),cfg={habitat:file('reports/habitat.bin').toString('base64'),
  verges:file('reports/verges.bin').toString('base64'),drive:report('drive'),
  traffic:report('traffic'),parked:report('streetscape').vehicles_local_e_n_deg_paint};
root.add(verges(cfg,ground).contacts);
const physics=await createPhysics(root,ground,cfg),road=driver(laneGuide(cfg),ground,physics);
const scene=new T.Group(),rig=chaseRig(scene,ground,physics),camera=new T.PerspectiveCamera(71,1.6,.12,2500);
const parked=parkedCars(root,scene,cfg,ground),inserts=scene.getObjectByName('Parked coupe details');
valid(inserts.geometry);
assert.equal(inserts.count,182);
const cars=inserts.instanceMatrix.array;
for(let i=0;i<182;i++){
  const [x,n]=cfg.parked[i],offset=i*16;
  approx(cars[offset+12],x,.001);
  approx(cars[offset+13],ground(x,-n),.001);
  approx(cars[offset+14],-n,.001);
}
rig.quality(0);
parked.quality(0);
rig.show(true);
const shots=[];
for(const [x,z,a,street] of [[-1046,5455,0,'Southwest Twining Road'],[1130,-866,-90,'East Central Avenue'],
  [3257.23,-2192.51,133,'I-49 / US 71']]){
  const s=road.start(x,z,a*Math.PI/180);
  assert.equal(s.street,street);
  assert(Math.abs(s.yaw-a*Math.PI/180)<.06);
  rig.update(s,0);
  const frame=rig.capture();
  approx(frame.fov,48);
  approx(V(...frame.eye).distanceTo(V(...frame.target)),6.45);
  assert(!physics.sweep(V(...frame.target),V(...frame.eye),'fly'));
  shots.push(frame);
  camera.position.set(s.x,ground(s.x,s.z)+1.32,s.z);
  camera.rotation.set(frame.pitch+.128-.055,-s.yaw,0,'YXZ');
  const prior=camera.position.clone();
  rig.render(camera,()=>{
    assert(camera.position.distanceTo(V(...frame.eye))<.001);
    approx(camera.getWorldDirection(V()).dot(V(...frame.target).sub(camera.position).normalize()),1);
    approx(camera.fov,48);
    const axle=scene.getObjectByName('Axles').matrixWorld.elements;
    approx(axle[12],s.x);approx(axle[14],s.z);
  });
  assert.equal(camera.fov,71);
  assert(prior.equals(camera.position));
  camera.rotation.y-=.32;
  approx(rig.capture(camera).heading,s.yaw+.32);
  camera.rotation.y+=.32;
  approx(rig.capture(camera).heading,s.yaw);
  if(street.startsWith('I-49')){
    const portrait=camera.clone();
    portrait.aspect=390/810;
    const mobile=rig.capture(portrait);
    approx(V(...mobile.eye).distanceTo(V(...mobile.target)),8.05);
    approx(mobile.fov,62);
    rig.render(portrait,()=>{
      // At 390 × 810 the road controls begin about 72% down the screen.
      const car=scene.getObjectByName('Player vehicle');
      for(const x of [-.92,.92])for(const z of [-2.2,2.2]){
        const tyre=V(x,0,z).applyMatrix4(car.matrixWorld).project(portrait);
        assert((1-tyre.y)*.5<.72&&Math.abs(tyre.x)<1);
      }
    });
  }
  assert.equal(rig.toggle(),false);
  rig.render(camera,()=>assert(prior.equals(camera.position)));
  assert(!scene.getObjectByName('Player vehicle').visible);
  assert.equal(rig.toggle(),true);
}
for(const [x,n] of cfg.parked){
  parked.update({x,z:-n});
  const d=budget(scene);
  assert(d.draws<=12&&d.faces<=9000);
  if(d.faces>(costs.low?.faces||0))costs.low=d;
}
parked.update({x:0,z:30000});assert.equal(inserts.count,0);
let s;
for(let i=0;i<62;i++){
  s=road.step(1/30,1);
  assert(!s.impact);
  rig.update(s,1/30);
}
const moving=rig.capture();
assert(s.speed>7&&moving.fov>49&&moving.fov<57);
rig.quality(2);
rig.update({...s,yaw:s.yaw+.16},1/30,{brake:true,dark:1});
const drift=rig.capture().heading-s.yaw;
assert(drift>0&&drift<.16);
assert(scene.getObjectByName('Dipped beam').intensity>0);
const restore=camera.position.clone();
camera.rotation.y=-s.yaw;
assert.throws(()=>rig.render(camera,()=>{throw Error('simulated draw failure');}),/simulated draw failure/);
assert(restore.equals(camera.position)&&camera.fov===71);
console.log('MOTORING PASS',JSON.stringify({costs,shots,speed:s.speed,fov:moving.fov,drift}));
