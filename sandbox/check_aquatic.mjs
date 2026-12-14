// Offline, independent of Chromium. Rebuild the hydrology lookup from both
// shipped GLBs and compare against the triangle plane at interior probes.
import R from '@dimforge/rapier3d-compat';
await R.init();
import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import {createPhysics} from './physics.js';
import {buildGround} from './ground.js';
import {aquatic} from './aquatic.js';
globalThis.self=globalThis;
globalThis.createImageBitmap=async()=>({width:1,height:1});
const read=name=>readFileSync(new URL('../'+name,import.meta.url));
const load=async(path,expected)=>{
 const data=read('realtime/'+path+'.glb');
 assert.equal(createHash('sha256').update(data).digest('hex'),expected);
 return (await new GLTFLoader().parseAsync(data.buffer.slice(data.byteOffset,data.byteOffset+data.byteLength),'')).scene;
};
const root=await load('Bentonville',JSON.parse(read('reports/realtime.json')).readback.sha256);
const streams=await load('Creeks',JSON.parse(read('reports/creeks.json')).sha256);
streams.traverse(m=>{if(m.isMesh){
 m.userData.group='water';m.material.name='Water tone • creek';
}});
root.add(streams);
const scene=new T.Scene();
scene.add(root);
const ground=buildGround(root),water=aquatic(root,scene,ground);
let samples=0,triangles=0,decks=0,area=0;
const center=new T.Vector3();
const a=new T.Vector3(),b=new T.Vector3(),c=new T.Vector3(),normal=new T.Vector3();
root.traverse(mesh=>{
 if(!mesh.isMesh||!(/^(Water tone|Intermittent basin|Pool water tone)/.test(mesh.material.name)))return;
 const geo=mesh.geometry;
 for(let i=0;i<geo.index.count;i+=3){
   for(const [j,p] of [a,b,c].entries())
     p.fromBufferAttribute(geo.attributes.position,geo.index.getX(i+j)).applyMatrix4(mesh.matrixWorld);
   T.Triangle.getNormal(a,b,c,normal);
   if(normal.y<=0)continue;
   area+=new T.Triangle(a,b,c).getArea()*normal.y;
   triangles++;
   for(const [p,q,r] of [[a,b,c],[b,c,a],[c,a,b]]){
     center.copy(p).multiplyScalar(.6).addScaledVector(q,.2).addScaledVector(r,.2);
     const {x,y,z}=center,hit=water.sample(x,z,true),deck=ground.dry(x,z);
     assert(hit&&Math.abs(hit.surface-y)<.00002,'Mismatch at '+JSON.stringify(center));
     assert(hit.depth>=.899&&hit.depth<4.13&&Math.abs(hit.surface-hit.depth-hit.bed)<1e-7);
     const wet=water.sample(x,z);
     assert.equal(!!wet,deck==null);
     if(!wet)decks++;
     samples++;
   }
 }
});
assert.equal(triangles,water.stats.lake+water.stats.creek+water.stats.seasonal+water.stats.pool);
assert.equal(triangles,18400);
assert(Math.abs(area-water.stats.squareMetres)<.001 && decks>0);
assert.equal(water.destinations.length,5);
// The launch point must also be physically clear after all layers load.
const physics=await createPhysics(root,ground,{habitat:read('reports/habitat.bin').toString('base64')});
const pool=water.destinations.find(p=>p.pool);
assert.equal(pool?.name,'Memorial Park pool');
for(const p of water.destinations){
 const eye={x:p.x,y:p.surface+.18,z:p.z};
 assert(physics.clear(eye,'swim'),p.name+' has a blocked entry');
 const dive={...eye,y:p.surface-Math.min(1.25,p.depth-.36)};
 assert.equal(physics.sweep(eye,dive,'swim'),null,p.name+' has a blocked dive');
 assert.equal(physics.sweep(dive,eye,'swim'),null,p.name+' has a blocked return');
 if(p.pool){
   let last=eye;
   for(let i=1;i<=40;i++){
     const x=p.x+Math.sin(p.heading)*i,z=p.z-Math.cos(p.heading)*i;
     const s=water.sample(x,z);
     assert(s?.pool);
     const to={x,y:s.surface+.18,z};
     assert.equal(physics.sweep(last,to,'swim'),null,'Obstructed lane at '+i+' m');
     last=to;
   }
 }
}
physics.dispose();
console.log('LAUNCH PASS five outdoor entries and dives, 40 m clear in the Memorial Park lane');
const bed=scene.getObjectByName('Shoal · illustrative depth');
const habitats=scene.getObjectByName('Underwater habitat');
for(const p of water.destinations){
 assert(water.sample(p.x,p.z));
 water.update(p,0,false);
 const pp=bed.geometry.getAttribute('position');
 assert(pp.count>0&&pp.count%3===0&&pp.array.every(Number.isFinite));
 for(const m of habitats.children){
   assert(m.count>=0&&m.count<=m.instanceMatrix.count);
   assert(m.instanceMatrix.array.every(Number.isFinite));
 }
 if(p.name==='Lake Bentonville'){
   for(const m of habitats.children)assert(m.count>0,m.name);
   const animal=habitats.getObjectByName('slider');
   const first=animal.instanceMatrix.array.slice(0,16);
   water.update({...p,y:p.y-1.45},200,true);
   const stone=habitats.getObjectByName('stone');
   if(stone.count){
     const m=new T.Matrix4();
     stone.getMatrixAt(0,m);
     const origin=new T.Vector3().setFromMatrixPosition(m);
     assert(water.obstructed(origin.clone().add(new T.Vector3(0,1,0)),origin));
   }
   assert.notDeepEqual(animal.instanceMatrix.array.slice(0,16),first);
   assert.equal(scene.getObjectByName('Submerged light').visible,true);
 }
 water.update({...p,y:p.y+50},300,false);
 assert(!habitats.visible&&!bed.visible);
}
console.log('AQUATIC PASS',triangles,'wet triangles,',samples,'surface and depth probes,',decks,
 'deck overrides,',water.destinations.length,'destination builds, fish, turtles and culling');
