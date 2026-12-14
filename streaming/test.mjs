// Node 24 can load the TypeScript directly. The browser probe also decodes embedded images.
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {fileURLToPath,pathToFileURL} from 'node:url';
import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import {BentonvilleStream,decodeCollision,sampleWater} from './BentonvilleStream.ts';

globalThis.self=globalThis;
globalThis.createImageBitmap=async blob=>{
  assert(blob.size>0);
  return {width:1,height:1};
};
const root=process.env.REPLICA_DIR ? pathToFileURL(process.env.REPLICA_DIR+'/') :
  new URL(import.meta.url.includes('/loader/')?'../':'../.tmp/p6/export/',import.meta.url);
const url=new URL('manifest.json',root);
const local=async(path,init)=>{
  const bytes=await readFile(fileURLToPath(path),{signal:init?.signal});
  return new Response(bytes);
};
const manifest=JSON.parse(await readFile(url));
const length=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
const near=(a,b)=>length(a,b)<.0001;
const town=manifest.spawns.find(s=>s.id==='square');
const lake=[-312,1421];
await RAPIER.init();
function setup(opts={}){
  const root=new THREE.Group(),world=new RAPIER.World({x:0,y:-9.8,z:0});
  return {root,world,near:24,far:35,margin:0,fetch:local,...opts};
}

test('All published hashes, scoped graph IDs, legal lane direction, complete water and portal data',async()=>{
  const fields=Object.keys(manifest.counts),maps=Object.fromEntries(fields.map(k=>[k,new Map()]));
  const opt=setup(),stream=await BentonvilleStream.open(url,opt);
  let repeated=0,triangles=0,rooms=0,transitions=0;
  for(const t of manifest.tiles){
    const data=await stream.readData(t);
    const parent=new Set(data.roads.map(r=>r.id));
    for(const lane of data.lanes)assert(parent.has(lane.road));
    for(const k of fields)for(const row of data[k]){
      if(maps[k].has(row.id)){
        repeated++;
        assert.deepEqual(maps[k].get(row.id),row);
      }
      maps[k].set(row.id,row);
    }
    for(const role of ['near','far','collision']){
      const file=await readFile(new URL(t[role],root));
      assert.equal(file.length,t.bytes[role]);
      assert.equal(createHash('sha256').update(file).digest('hex'),t.sha256[role]);
      if(role!=='collision'){
        assert.equal(file.readUInt32LE(8),file.length);
        continue;
      }
      const chunks=decodeCollision(file.buffer.slice(file.byteOffset,file.byteOffset+file.length),t.ranges);
      assert(chunks.has('terrain'));
      for(const {points,faces} of chunks.values()){
        const c=opt.world.createCollider(RAPIER.ColliderDesc.trimesh(points,faces));
        assert.equal(c.shapeType(),RAPIER.ShapeType.TriMesh);
        triangles+=faces.length/3;
        opt.world.removeCollider(c,false);
      }
    }
  }
  assert.equal(opt.world.colliders.len(),0);
  for(const key of fields)assert.equal(maps[key].size,manifest.counts[key]);
  assert(repeated>0 && triangles>0);
  const endpoint=(lane,end)=>maps.roads.get(lane.road)[!!lane.reverse===end?'a':'b'];
  for(const lane of maps.lanes.values()){
    const road=maps.roads.get(lane.road);
    assert(!(lane.reverse && road.oneWay));
    assert(length(lane.a,endpoint(lane,false))<=road.width/2+.001);
    assert(length(lane.b,endpoint(lane,true))<=road.width/2+.001);
    assert(length(lane.a,lane.b)>0);
    for(const id of lane.next){
      const next=maps.lanes.get(id);
      assert(next && next.road!==lane.road && near(endpoint(lane,true),endpoint(next,false)));
      transitions++;
    }
  }
  assert(transitions>maps.lanes.size);
  for(const side of maps.sidewalks.values())assert(length(side.a,side.b)>0 && side.width>0);
  for(const door of maps.doors.values()){
    assert(door.point.every(Number.isFinite) && door.width>0);
    assert(Math.abs(Math.hypot(...door.normal)-1)<.001);
    assert.deepEqual(door.entry,door.rooms[0].slice(1,4));
    for(const [kind,...pose] of door.rooms)assert(kind && pose.every(Number.isFinite));
    rooms+=door.rooms.length;
  }
  assert.equal(rooms,manifest.rooms);
  for(const site of manifest.landmarks){
    assert.equal(maps.doors.get(site.id).name,site.name);
    assert.deepEqual(maps.doors.get(site.id).point,site.point);
  }
  for(const w of maps.water.values()){
    const center=w.top[0].map((_,i)=>w.top.reduce((s,v)=>s+v[i]/3,0));
    const hit=sampleWater(w,center[0],center[2]);
    assert(hit && Math.abs(hit.surface-center[1])<1e-5 && hit.bed<hit.surface);
    assert(!sampleWater(w,1e5,1e5));
  }
  console.log({tiles:manifest.tiles.length,triangles,transitions,repeated,rooms,...manifest.counts});
  stream.dispose();
  opt.world.free();
});

test('Every door triggers on an inward approach at local ground height',async()=>{
  const opt=setup({near:4,far:4});
  const stream=await BentonvilleStream.open(url,opt);
  const tested=new Set(),failures=[],seams=[];
  const {origin:[ox,oz],size}=manifest;
  function check(d,tileId){
    const [a,h,b]=d.point,[nx,nz]=d.normal;
    const y=stream.groundAt(a+nx*d.trigger,b+nz*d.trigger,h+1.2);
    const approach=distance=>[a+nx*distance,y,b+nz*distance];
    if(y===undefined || stream.crossedDoor(approach(d.trigger+.19),approach(d.trigger-.19))?.id!==d.id ||
      stream.nearbyDoor(approach(d.trigger+.06))?.id!==d.id)failures.push([d.id,tileId,h,y]);
  }
  for(const t of manifest.tiles){
    if(!t.entries)continue;
    const [x,y,z,u,v,w]=t.bounds;
    await stream.update((x+u)/2,(z+w)/2);
    const data=stream.tiles.get(t.id)?.data;
    assert(data,t.id);
    opt.world.step();
    for(const d of data.doors){
      const [a,h,b]=d.point,[nx,nz]=d.normal;
      if(Math.floor((a-ox)/size)!==t.i || Math.floor((b-oz)/size)!==t.j)continue;
      tested.add(d.id);
      const px=a+nx*d.trigger,pz=b+nz*d.trigger;
      const i=Math.floor((px-ox)/size),j=Math.floor((pz-oz)/size);
      if(i!==t.i || j!==t.j)seams.push({d,px,pz,owner:i+'_'+j});
      else check(d,t.id);
    }
  }
  // At a seam the supporting terrain belongs to a different tile from the door.
  for(const {d,px,pz,owner} of seams){
    await stream.update(px,pz);
    opt.world.step();
    assert(stream.tiles.get(owner)?.data?.doors.some(r=>r.id===d.id),owner);
    check(d,owner);
  }
  assert(seams.length>0);
  stream.dispose();
  opt.world.free();
  console.log('Inward approaches',tested.size,'seams',seams.length,'misses',failures.length,failures.slice(0,10));
  assert.equal(tested.size,manifest.counts.doors);
  assert.equal(failures.length,0);
});

test('Real spawns have ground, room to stand or park, and matching streamed features',async()=>{
  const opt=setup(),stream=await BentonvilleStream.open(url,opt), w=opt.world;
  let failures=[];
  for(const s of manifest.spawns){
    const [x,z]=s.at;
    assert(await stream.update(x,z));
    w.step();
    const support=w.castRay(new RAPIER.Ray({x,y:200,z},{x:0,y:-1,z:0}),500,false,
      undefined,undefined,undefined,undefined,stream.supportsGround);
    assert(support,s.id);
    const y=200-support.timeOfImpact;
    assert(Math.abs(y-s.y)<.02 && Math.abs(y-stream.groundAt(x,z))<1e-4);
    const drive=s.kind==='drive';
    const shape=drive?new RAPIER.Cuboid(.95,.55,2.3):new RAPIER.Capsule(.56,.31);
    const rot={x:0,y:Math.sin(s.yaw/2),z:0,w:Math.cos(s.yaw/2)};
    const blocked=w.intersectionWithShape({x,y:y+.96,z},rot,shape);
    if(blocked||stream.waterAt(x,z))failures.push(s.id);
    assert([...stream.tiles.values()].some(t=>t.data?.[drive?'lanes':'sidewalks'].some(r=>r.id===s.segment)));
    console.log(s.id, 'ground',y.toFixed(3),'m','resident',stream.tiles.size,'blocked',!!blocked);
  }
  await stream.update(...town.at);
  const door=[...stream.tiles.values()].flatMap(t=>t.data?.doors??[]).find(d=>d.id===1);
  const at=(d,y=0)=>[door.point[0]+d*door.normal[0],door.point[1]+y,door.point[2]+d*door.normal[1]];
  assert.equal(stream.nearbyDoor(at(1)).id,door.id);
  assert.equal(stream.crossedDoor(at(1),at(.5)).id,door.id);
  assert.equal(stream.crossedDoor(at(.5),at(1)),undefined);
  assert.equal(stream.crossedDoor(at(1,4),at(.5,4)),undefined);
  await stream.update(...lake);
  assert.equal(stream.waterAt(...lake)?.volume.kind,'lake');
  assert.equal(stream.waterAt(...lake,17339),undefined);
  await stream.update(-1023,3662);
  assert.equal(stream.waterAt(-1023,3662,17339)?.volume.kind,'pool');
  assert.equal(stream.waterAt(-1023,3662),undefined);
  stream.dispose();
  assert.equal(w.colliders.len(),0);
  assert.equal(opt.root.children.length,0);
  w.free();
  assert.deepEqual(failures,[]);
});

test('Overlapping requests, LOD swaps, aborted work, failed downloads, rollback and retry',async()=>{
  let failed=false,reads=0;
  const opt=setup({near:20,far:580,fetch:async(path,init)=>{
    reads++;
    if(failed && path.pathname.endsWith('.col'))return new Response(null,{status:503});
    return local(path,init);
  }});
  const stream=await BentonvilleStream.open(url,opt);
  const [x,z]=town.at;
  const canceled=stream.update(x,z);
  assert(await stream.update(...lake));
  assert.equal(await canceled,false);
  assert(await stream.update(x,z));
  const snapshot=reads;
  assert(await stream.update(x,z));
  assert.equal(reads,snapshot);
  const far=manifest.tiles.find(t=>stream.tiles.get(t.id)?.lod==='far');
  assert(far);
  const old=stream.tiles.get(far.id);
  assert(!old.data && !old.colliders.size);
  const middle=[(far.bounds[0]+far.bounds[3])/2,(far.bounds[2]+far.bounds[5])/2];
  failed=true;
  await assert.rejects(stream.update(...middle),/503/);
  assert.equal(stream.tiles.get(far.id),old);
  failed=false;
  assert(await stream.update(...middle));
  assert.equal(old.scene.parent,null);
  assert(stream.tiles.get(far.id).data);
  await stream.update(x,z);
  assert.equal(stream.tiles.get(far.id).lod,'far');
  await stream.update(1e6,1e6);
  assert.equal(opt.root.children.length,0);
  assert.equal(opt.world.colliders.len(),0);
  const last=stream.update(x,z);
  stream.dispose();
  assert.equal(await last,false);
  await assert.rejects(stream.update(x,z));
  opt.world.free();
});

test('Malformed binary is rejected before reaching physics',()=>{
  assert.throws(()=>decodeCollision(new ArrayBuffer(4),{}),/header/);
  assert.throws(()=>decodeCollision(new ArrayBuffer(16),{}),/length/);
  const f=new Uint32Array([1,1,0,0,0,0,0,1]);
  assert.throws(()=>decodeCollision(f.buffer,{terrain:[0,1]}),/index/);
  assert.throws(()=>decodeCollision(f.buffer,{terrain:[1,1]}),/range/);
  assert.throws(()=>decodeCollision(f.buffer,{}),/ranges/);
});
