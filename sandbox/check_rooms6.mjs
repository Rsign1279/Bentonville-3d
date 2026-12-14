// Every placement against the loaded GLB or the supplementary roof. Exercise
// actual visitor collisions, portals, steps and disposal without a DOM/GPU.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {Vector3} from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import R from '@dimforge/rapier3d-compat';
import {entrances,envelope} from './rooms.js';
import {buildGround} from './ground.js';
import {portals6} from './portals6.js';
import {installRooms6,visit6} from './rooms6.js';
import {types,sizes} from './studio/catalog.js';

const file=path=>readFileSync(new URL('../'+path,import.meta.url));
const report=name=>JSON.parse(file('reports/'+name+'.json'));
const registry=report('volume6');
const cfg={interiors:report('interior_layouts'),use:report('interior_uses')};
const old=cfg.interiors.layout.map(rows=>rows.map(([k])=>k));
const quick=process.argv.includes('--quick');
globalThis.self=globalThis;
globalThis.createImageBitmap=async()=>({width:1,height:1});
const glb=file('realtime/Bentonville.glb');
const {scene}=await new GLTFLoader().parseAsync(glb.buffer.slice(glb.byteOffset,glb.byteOffset+glb.length),'');
const index=entrances(scene),ground=buildGround(scene),portals=portals6(registry);
portals.addShells(index);
assert.equal(index.list.length,19367);
installRooms6(cfg,index.list,registry);
await R.init();
const count={buildings:0,rooms:0,entered:0,solids:0,lights:0,upper:0,scaledHeights:0,scaledPlans:0,
  floorHits:0,furnitureHits:0,exits:0,links:0,treads:0,templates:{}};
const failures=[],variants=new Set(),pos=new Vector3();
const almost=(a,b)=>Math.abs(a-b)<1e-6;
function separated(a,b){
  const [k,x,z,r,t]=a,[j,u,v,angle,scale]=b;
  const [w,d]=sizes[types[k]],[p,q]=sizes[types[j]];
  const C=Math.abs(Math.cos(angle-r)),S=Math.abs(Math.sin(angle-r));
  const dx=u-x,dz=v-z,c=Math.cos(r),sn=Math.sin(r);
  return Math.abs(c*dx-sn*dz)>w*t/2+.03+(p*scale/2+.03)*C+(q*scale/2+.03)*S||
    Math.abs(c*dz+sn*dx)>d*t/2+.03+(p*scale/2+.03)*S+(q*scale/2+.03)*C;
}

function placement(s,row){
  const [k,x,z,r,scale,dy=0]=row;
  assert(row.every(Number.isFinite)&&scale>0&&scale<=1);
  const plan=envelope(s),[w,d]=sizes[types[k]],c=Math.cos(r),q=Math.sin(r);
  const local=(a,b)=>[(a-x)*c-(b-z)*q,(a-x)*q+(b-z)*c];
  const W=w*scale*.5+.03,D=d*scale*.5+.03;
  assert(plan.inside(x,z),'Room center outside shell');
  // Segment vs closed rectangle using clipped parametric intervals.
  for(const [a,b,u,v] of plan.boundary){
    const [p,t]=local(a,b),[j,h]=local(u,v);
    let lo=0,hi=1;
    for(const [val,delta,L] of [[p,j-p,W],[t,h-t,D]]){
      if(Math.abs(delta)<1e-10){if(Math.abs(val)>L)hi=-1;continue;}
      const a=(-L-val)/delta,b=(L-val)/delta;
      lo=Math.max(lo,Math.min(a,b));hi=Math.min(hi,Math.max(a,b));
    }
    assert(lo>hi,'Wall crosses shell');
  }
  if(dy)count.upper++;
  if(scale<1)count.scaledPlans++;
  if(scale*(sizes[types[k]][2]+.14)+dy>registry.buildings[s.id-1].height+.0001)count.scaledHeights++;
}

function walk(room,u,v){
  const [x,z]=room.global(u,v);
  const n=Math.max(1,Math.ceil(Math.hypot(x-pos.x,z-pos.z)/(.087*room.scale)));
  const dx=(x-pos.x)/n,dz=(z-pos.z)/n;
  for(let j=0;j<n;j++)for(const [px,pz] of [[pos.x+dx,pos.z],[pos.x+dx,pos.z+dz]]){
    if(room.exitAt(px,pz))return 'street';
    const next=room.adjacentAt(px,pz);
    if(next!==undefined)return next;
    assert(room.allows(px,pz),'Blocked step '+JSON.stringify(room.local(px,pz)));
    const h=room.eyeAt(px,pz);
    assert(Number.isFinite(h)&&Math.abs(h-pos.y)<=.1701);
    if(Math.abs(h-pos.y)>.0001)count.treads++;
    pos.set(px,h,pz);
  }
}

function check(s,num,rows){
  const room=visit6(s,ground,pos,cfg,num);
  try {
    const {record,entryPose,solids,scaleY,type,start}=room;
    const reset=()=>pos.set(entryPose.x,room.eyeAt(entryPose.x,entryPose.z),entryPose.z);
    const [a,b]=room.local(...start);
    assert(solids.walk(a,b)&&room.inside(...start));
    assert(scaleY>0&&room.floor+(record.h+.14)*scaleY<=registry.buildings[s.id-1].top+.001);
    assert(record.items.some(o=>o.mat==='floor'));
    assert(record.items.some(o=>o.mat==='ceiling'));
    assert(record.items.filter(o=>o.mat==='wall').length>=4);
    const lights=record.items.filter(o=>o.mat==='glow').length;
    assert(lights>0&&record.items.some(o=>o.text==='EXIT'));
    count.lights+=lights;count.solids+=room.colliderCount;
    reset();
    const [u,v]=room.local(pos.x,pos.z);
    assert(almost(u,0)&&almost(v,record.d/2-.48));
    assert(!room.exitAt(...room.global(0,v-.065)));
    assert(solids.walk(u,v,[a,b])||
      (solids.walk(a,v,[a,b])&&solids.walk(u,v,[a,v]))||
      (solids.walk(u,b,[a,b])&&solids.walk(u,v,[u,b])),
    'Original camera blocked from return doorway');
    assert(!room.allows(...room.global(record.w/2+.1,v)));
    if(type!=='stairs'){
      assert(!solids.swim(u,-.25,v,[u,.37,v]),'Passable floor');
      count.floorHits++;
      const hit=record.blocks.some(([x,z])=>!solids.walk(x,z));
      assert(hit,'No occupied furniture or actor bounds');
      count.furnitureHits++;
    }
    assert.equal(walk(room,0,record.d/2-.12),'street');
    count.exits++;
    if(room.next){
      reset();
      const [x,z]=room.next;
      if(type!=='stairs')assert.equal(walk(room,x,v),undefined);
      const target=room.level?num-1:(num+1)%rows.length;
      assert.equal(walk(room,x,z),target);
      count.links++;
      if(type==='stairs'){
        assert(almost(room.eyeAt(pos.x,pos.z)-room.floor-room.eye,rows[target][5]));
        const down=visit6(s,ground,pos,cfg,num,target);
        try {
          const {x,z}=down.entryPose;
          pos.set(x,down.eyeAt(x,z),z);
          assert(almost(pos.y-room.floor-room.eye,rows[target][5]));
          assert.equal(walk(down,0,record.d/2),'street');
        } finally {down.dispose();}
      }
    }
    count.entered++;
  } finally {room.dispose();}
}
for(const s of index.list){
  const site=registry.buildings[s.id-1],rows=cfg.interiors.layout[s.id-1];
  const exterior=portals.outside(site);
  assert(rows.length&&rows.every(row=>types[row[0]]));
  for(const k of old[s.id-1]||[])assert(rows.some(r=>r[0]===k),'Missing original program '+s.id);
  const special={church:'sanctuary',temple:'sanctuary',apartments:'mail',warehouse:'freight',restaurant:'dining'}[site.type];
  if(special)assert.equal(types[rows[0][0]],special);
  for(const [i,row] of rows.entries())for(const prev of rows.slice(0,i))
    assert(separated(row,prev)||separated(prev,row),'Overlapping rooms in '+s.id);
  assert(!envelope(s).inside(exterior.x,exterior.z),'Exterior exit inside '+s.id);
  assert(ground(exterior.x,exterior.z)!==null);
  for(const [i,row] of rows.entries()){
    const kind=types[row[0]];
    count.templates[kind]=(count.templates[kind]||0)+1;
    count.rooms++;
    try{
      placement(s,row);
      const key=kind+'/'+(i===0)+'/'+(rows.length>1)+'/'+(row[5]||0)+'/'+(s.type==='west');
      if(quick&&variants.has(key))continue;
      variants.add(key);
      check(s,i,rows);
    } catch(error) {
      if(failures.length<8)console.error('Failed',s.id,i,kind,error.stack);
      failures.push([s.id,i,kind,error.message]);
    }
  }
  count.buildings++;
  if(!quick&&s.id%2500===0)console.log(s.id,'buildings checked,',failures.length,'failures');
}
console.log(count,'failures',failures.length);
assert.equal(failures.length,0);
assert.equal(count.upper,count.templates.stairs);
assert(count.upper>0);
assert.equal(Object.keys(count.templates).length,types.length);
if(!quick){
  assert.equal(count.rooms,count.entered);
  assert.equal(count.entered,count.exits);
  assert(count.treads>=count.upper*36);
}
