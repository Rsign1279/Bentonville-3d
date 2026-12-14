// Exercise simulation time directly, independent of browser rendering speed.
// Only the interface widgets and outdoor test shoreline use stand-ins.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import * as T from 'three';
import {createPhysics} from './physics.js';
import {swimController} from './swim.js';
import {study} from './studio/plan.js';
import {roomSolids} from './studio/solids.js';
import {buildBasin,swimmingArea,Z} from './studio/basin.js';
import {types} from './studio/catalog.js';

const widgets=new Map(),classes=new Set();
function ui(id) {
  if (!widgets.has(id)) widgets.set(id,{
    dataset:{},style:{},setAttribute(k,v){this[k]=String(v);},
  });
  return widgets.get(id);
}
globalThis.document={getElementById:ui,body:{classList:{
  add:key=>classes.add(key),remove:key=>classes.delete(key),
}}};
const rig=ui('swimDock'), messages=[];
const pos=new T.Vector3(0,1.68,4);
const base=()=>0;
base.terrain=base;
base.blocked=()=>false;
const mesh=new T.Scene();
function box(x,y,z,w,h,d){
  const o=new T.Mesh(new T.BoxGeometry(w,h,d),new T.MeshBasicMaterial());
  o.userData.group='places';
  o.material.name='Bridge span';
  o.position.set(x,y,z);
  mesh.add(o);
}
box(1.9,0,0,1.3,.1,1.5); // A shallow overhead obstacle with clear water below.
box(-2.1,.4,3,.4,2,.3); // A blocked approach and exit.
const physics=await createPhysics(mesh,base);
let room=null,restores=0,roomCheck;
const remember=()=>pos.clone();
const water={sample:(x,z)=>Math.abs(x)<=3 && Math.abs(z)<=3 ? {surface:0,depth:3.8}:null};
const free=(x,z)=>!water.sample(x,z) && physics.clear({x,y:1.68,z},'walk');
const swim=swimController({pos,water,physics,ground:base,free,room:()=>room,
  face:()=>{},restore:p=>{pos.copy(p);restores++;},hud:line=>messages.push(line),
  resetKeys:()=>{},refresh:()=>{}});
const air=()=>Number(ui('oxygen')['aria-valuenow']);
let ticks=0;
function run(seconds,forward=0,side=0,hz=30) {
  for(let i=0;i<Math.ceil(seconds*hz);i++) {
    const prior=pos.clone();
    swim.move(1/hz,forward,side,0);
    assert(Number.isFinite(pos.x+pos.y+pos.z));
    if(swim.active) {
      assert(air()>=0&&air()<=100);
      assert(!rig.hidden && classes.has('afloat'));
      if(!room) {
        assert(physics.clear(pos,'swim'),'Unexpected intersection at '+pos.toArray());
        assert(!physics.sweep(prior,pos,'swim'),'Swept through an obstacle');
      } else roomCheck(prior);
    } else assert(!classes.has('afloat'));
    ticks++;
  }
}
const checkDry=()=>assert(!swim.active&&rig.hidden&&!classes.has('afloat'));
function go(x=0){
  pos.set(x,1.68,3.37);
  assert(swim.enter(x,2.98,remember));
  assert.equal(rig.dataset.state,'tread');
  assert.equal(air(),100);
  assert(swim.active&&!classes.has('wet'));
}

try {
  // Reject dry ground and a blocked entry without moving the camera.
  pos.set(-2.1,1.68,3.52);
  const before=pos.clone();
  assert(!swim.enter(-2.1,3.3,remember));
  assert(!swim.enter(-2.1,2.98,remember));
  assert(pos.equals(before));
  go();
  run(.72,1);
  assert.equal(rig.dataset.state,'breast');
  const breast=Number(rig.dataset.distance);
  ui('stroke').onclick();
  run(.72,1);
  assert.equal(rig.dataset.state,'free');
  assert(Number(rig.dataset.distance)-breast>breast);
  run(.5);
  assert.equal(rig.dataset.state,'tread');
  ui('dive').onclick();
  run(3);
  assert.equal(rig.dataset.state,'dive');
  assert.equal(rig.dataset.under,'true');
  assert(pos.y < -2.5 && pos.y > -3.8);
  assert(air()>75&&air()<95);
  swim.descend(false);
  run(2.5);
  assert.equal(rig.dataset.state,'tread');
  assert(pos.y>0);
  run(8);
  assert.equal(air(),100);

  // A swimmer who does nothing automatically surfaces before air runs out.
  // Repeat with fine and coarse frame intervals and require full recovery.
  for(const hz of [60,13]){
    swim.descend(true);
    run(19,0,0,hz);
    assert(air()<23 && air()>15);
    swim.descend(true);
    assert.match(messages.at(-1),/breath/i);
    run(2.5,0,0,hz);
    assert.match(messages.at(-1),/surface/i);
    assert(air()>0 && air()<15);
    run(2,0,0,hz);
    assert(pos.y>0 && rig.dataset.under==='false' && air()>0);
    run(6,0,0,hz);
    assert.equal(air(),100);
  }

  swim.ascend();
  run(6);
  checkDry();
  assert(free(pos.x,pos.z)&&Math.abs(pos.y-1.68)<1e-6);
  assert(classes.has('wet'));
  run(16.1);
  assert(!classes.has('wet'));
  go();
  run(.1,-1);
  assert.equal(rig.dataset.state,'climb');
  run(1.4);
  checkDry();
  assert(classes.has('wet')&&free(pos.x,pos.z));
  go();
  swim.descend(true);
  run(2.5);
  ui('backDry').onclick();
  checkDry();
  assert(pos.distanceTo(new T.Vector3(0,1.68,3.37))<1e-6 && restores===1);

  // Swim beneath the platform. A failed ascent must recover to the dry
  // entry without ever placing the eye through the overhead structure.
  go();
  swim.descend(true);
  run(2,1);
  run(1.24,0,1);
  assert(pos.y<-.5 && pos.x>1.3 && pos.x<2.5 && Math.abs(pos.z)<.72,pos.toArray().join(','));
  run(23);
  checkDry();
  assert.equal(restores,2);
  assert.match(messages.at(-1),/recover/i);
  assert.equal(pos.z,3.37);
  assert.equal(pos.y,1.68);

  const saved=remember();
  assert(swim.start({x:-2.1,z:1.7},saved));
  run(2,-1);
  assert(swim.active && pos.z>1.8 && pos.z<2.6 && pos.x===-2.1);
  swim.ascend();
  run(5);
  checkDry();
  assert(free(pos.x,pos.z) && pos.x<-3);

  // Use the actual rotated BCC room transform, pool and its Rapier objects.
  const load=id=>JSON.parse(readFileSync(new URL('../reports/'+id+'.json',import.meta.url)));
  const uses=load('interior_uses'), id=uses.heroes.bcc;
  const [,x,z,r,k]=load('interior_layouts').layout[id-1].find(([n])=>types[n]==='pool');
  const c=Math.cos(r),s=Math.sin(r);
  const global=(a,b)=>[x+k*(a*c+b*s),z+k*(b*c-a*s)];
  const local=(a,b)=>[((a-x)*c-(b-z)*s)/k,((a-x)*s+(b-z)*c)/k];
  const record=study('pool',id,false,uses.names[id]);
  buildBasin(record);
  const solids=roomSolids(record);
  try {
    const floor=21.32;
    const pool=swimmingArea({local,global,solids,floor,pos,r});
    room={pool,floor,eye:record.camera[4]};
    roomCheck=prior=>{
      const [u,v]=local(pos.x,pos.z),y=pos.y-floor;
      const [a,b]=local(prior.x,prior.z);
      assert(solids.swim(u,y,v,[a,prior.y-floor,b]),'Pool eye intersects a prop at '+[u,y,v]);
    };
    for(const a of [-5.25,5.25]){
      const [sx,sz]=global(a,12.28);
      pos.set(sx,floor+room.eye,sz);
      assert(swim.enter(...global(a,11.8),remember));
      swim.descend(true);
      run(3);
      assert.equal(rig.dataset.state,'dive');
      assert(pos.y<floor-1 && pos.y>floor-2.15);
      swim.ascend();
      run(5);
      checkDry();
      const [u,v]=local(pos.x,pos.z);
      assert(v>Z && Math.abs(a-u)<.8 && solids.walk(u,v));
      assert.equal(pos.y,floor+room.eye);
      assert(classes.has('wet'));
    }
    for(const end of [-8.9,8.9])for(let lane=0;lane<8;lane++){
      const a=(lane-3.5)*2.1,[sx,sz]=global(a,end);
      assert(swim.start({x:sx,z:sz},remember()));
      swim.ascend();
      run(6);
      checkDry();
      const [u,v]=local(pos.x,pos.z);
      assert(!pool.sample(pos.x,pos.z)&&solids.walk(u,v),[lane,u,v].join(','));
    }
  } finally {solids.dispose();}
  swim.stop();
  assert(!classes.has('wet'));
  console.log('SWIM LOGIC PASS',ticks,'steps, two automatic ascents, blocked ascent recovery, blocked and clear shores, two BCC ladders and both ends of eight lanes');
} finally {physics.dispose();}
