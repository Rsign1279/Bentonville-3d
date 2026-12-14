// Read the baked chunks with the same Three and Rapier versions as the game
// sample. Work one physical tile at a time, including both levels of detail.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import R from '../streaming/node_modules/@dimforge/rapier3d-compat/rapier.mjs';
import {decodeCollision} from '../streaming/BentonvilleStream.ts';
import {doorOffset} from './skin6.js';

const root=process.argv[2] || '.tmp/p6/export';
const index=JSON.parse(readFileSync(join(root,'tiles.json')));
for(const [file,hash] of Object.entries(index.inputs))
  assert.equal(createHash('sha256').update(readFileSync(file)).digest('hex'),hash,'Rebuild tiles after '+file+' changed');
const {tiles,origin:[ox,oz],size}=index;
const {buildings}=JSON.parse(readFileSync('reports/volume6.json'));
const owners=Map.groupBy(buildings,({door:[x,,z]})=>[Math.floor((x-ox)/size),Math.floor((z-oz)/size)].join('_'));
assert.equal(tiles.length,155);
assert.equal(new Set(tiles.map(t=>t.id)).size,tiles.length);
assert.equal(T.REVISION,'180');
await R.init();
assert.equal(R.version(),'0.19.3');

// Node lacks a native image decoder. Pillow decodes all embedded pixels in
// the exporter. Verify each payload reaches the texture loader rather than
// letting a broken reference silently resolve to an untextured material.
let decoded=0;
globalThis.self=globalThis;
globalThis.createImageBitmap=async blob=>{
  assert(blob.size>16 && ['image/jpeg','image/png'].includes(blob.type));
  decoded++;
  return {width:1,height:1,close(){}};
};
globalThis.ProgressEvent??=class extends Event{constructor(k,o){super(k);Object.assign(this,o);}};
const manager=new T.LoadingManager();
const errors=[];
manager.onError=url=>errors.push(url);
const loader=new GLTFLoader(manager);
const stats={near:0,far:0,trees:0,triangles:0,colliders:0,terrainRays:0,doorFaces:0,sites:0,visualRays:0};
const layers={};
const shared=new Map();
stats.stairHits=stats.landingHits=stats.seamPoints=stats.triggers=0;
const missing={wall:[],roof:[],door:[]};
const roofVertexRetries=[];

function bytes(tile,key){
  const raw=readFileSync(join(root,tile[key]));
  assert.equal(raw.byteLength,tile.bytes[key]);
  assert.equal(createHash('sha256').update(raw).digest('hex'),tile.sha256[key]);
  return raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength);
}

async function readScene(tile,key){
  const data=bytes(tile,key);
  const header=new DataView(data);
  assert.equal(header.getUint32(8,true),data.byteLength);
  const json=JSON.parse(Buffer.from(data,20,header.getUint32(12,true)).toString());
  assert.equal(json.buffers.length,1);
  assert(!json.buffers[0].uri && json.images.every(i=>!i.uri && i.bufferView>=0));
  const {scene}=await loader.parseAsync(data,'');
  const terrain=[], trees=[], doors=[], pads=[];
  let count=0;
  scene.traverse(o=>{
    if(!o.isMesh)return;
    const {index,attributes}=o.geometry;
    const {group}=o.userData;
    assert(group);
    assert(index.count>0 && index.count%3===0);
    const n=attributes.position.count;
    for(const a of Object.values(attributes)){
      assert.equal(a.count,n);
      assert(a.array.every(Number.isFinite));
    }
    assert(index.array.every(v=>v<n));
    const t=index.count/3*(o.isInstancedMesh?o.count:1);
    count+=t;
    if(key==='near')layers[group]=(layers[group]||0)+t;
    if(['terrain','west_ground'].includes(group))terrain.push(o.geometry);
    if(group==='woodland'){
      assert(o.isInstancedMesh && o.count && o.instanceMatrix.array.every(Number.isFinite));
      const m=o.instanceMatrix.array;
      for(let j=0;j<o.count;j++)trees.push(m[j*16+12],m[j*16+13],m[j*16+14]);
    }
    if(group==='landings')pads.push(o.geometry);
    if(group==='frontages' && o.material.name==='Painted joinery')doors.push(o);
  });
  assert.equal(count,tile[key+'Triangles']);
  assert(terrain.length);
  stats[key]+=count;
  const bounds=new T.Box3().setFromObject(scene);
  const min=new T.Vector3().fromArray(tile.bounds);
  const max=new T.Vector3().fromArray(tile.bounds,3);
  assert(new T.Box3(min,max).expandByScalar(.01).containsBox(bounds),tile.id);
  return {scene,terrain,trees,doors,pads};
}

function release(asset){
  asset.scene.traverse(o=>{
    if(!o.isMesh)return;
    if(o.isInstancedMesh)o.dispose();
    o.geometry.dispose();
    for(const x of Object.values(o.material))if(x?.isTexture)x.dispose();
    o.material.dispose();
  });
}

function pressure(tile,a,b){
  assert.deepEqual(a.trees,b.trees);
  stats.trees+=a.trees.length/3;
  assert.equal(a.terrain.length,b.terrain.length);
  const meshes=decodeCollision(bytes(tile,'collision'),tile.ranges);
  const w=new R.World({x:0,y:-9.81,z:0});
  const colliders=new Map();
  for(const [key,{points,faces}] of meshes){
    assert(faces.every(i=>3*i<points.length));
    const c=w.createCollider(R.ColliderDesc.trimesh(points,faces));
    assert(c.isValid() && c.isEnabled());
    stats.triangles+=faces.length/3;
    stats.colliders++;
    colliders.set(key,c);
  }
  w.step();
  const ground=meshes.get('terrain');
  let offset=0;
  for(const [i,g] of a.terrain.entries()){
    const pos=g.attributes.position.array, f=g.index.array;
    assert.deepEqual(pos,b.terrain[i].attributes.position.array);
    for(let j=0;j<pos.length;j+=3){
      if((pos[j]-ox)%size && (pos[j+2]-oz)%size)continue;
      const key=pos[j]+','+pos[j+2];
      if(shared.has(key)){
        assert.equal(shared.get(key),pos[j+1],tile.id+' seam at '+key);
        stats.seamPoints++;
      }
      shared.set(key,pos[j+1]);
    }
    assert.deepEqual(f,b.terrain[i].index.array);
    for(const v of f){
      const p=ground.faces[offset++];
      for(let k=0;k<3;k++)assert.equal(ground.points[p*3+k],pos[v*3+k]);
    }
    // Interior barycentres include both halves of the triangular lattice.
    for(let j=0;j<f.length;j+=3*43){
      const at=k=>(pos[3*f[j]+k]+pos[3*f[j+1]+k]+pos[3*f[j+2]+k])/3;
      const ray=new R.Ray({x:at(0),y:at(1)+2,z:at(2)},{x:0,y:-1,z:0});
      const hit=colliders.get('terrain').castRay(ray,3,false);
      assert(Math.abs(hit-2)<.005,tile.id+' terrain '+hit);
      stats.terrainRays++;
    }
  }
  assert.equal(offset,ground.faces.length);
  for(const g of a.pads){
    // Probe the first sloping station on each emitted entrance landing.
    const pos=g.attributes.position;
    const p=new T.Vector3().fromBufferAttribute(pos,0).lerp(new T.Vector3().fromBufferAttribute(pos,6),.5);
    const hit=colliders.get('roads').castRay(new R.Ray({x:p.x,y:p.y+.25,z:p.z},{x:0,y:-1,z:0}),1,false);
    assert(Math.abs(hit-.25)<.02,tile.id+' landing '+hit);
    stats.landingHits++;
  }

  const registry=owners.get(tile.id)||[];
  assert.equal(tile.entries,registry.length);
  const doorFaces=a.doors.reduce((n,m)=>n+m.geometry.index.count/3,0);
  // Two compact faces plus pairs of closed twelve-triangle hoods where
  // low proxy roofs would otherwise obscure the door.
  assert(doorFaces>=registry.length*4 && (doorFaces-registry.length*4)%24===0,tile.id);
  stats.doorFaces+=doorFaces;
  const raycaster=new T.Raycaster();
  for(const s of registry){
    const [x,y,z]=s.door,[nx,nz]=s.normal;
    // The courthouse threshold is on the top landing well above terrain.
    if(s.key==='w577226262')for(const d of [.2,.5,.8,1.2]){
      const down=new R.Ray({x:x+d*nx,y:y+1,z:z+d*nz},{x:0,y:-1,z:0});
      assert(Math.abs(colliders.get('roads').castRay(down,3,false)-1)<.005,'Courthouse steps');
      stats.stairHits++;
    }
    const shell=colliders.get('buildings');
    const origin={x:x+.5*nx,y:y+Math.min(1,(s.doorTop-y)*.5),z:z+.5*nz};
    const dir={x:-nx,y:0,z:-nz};
    const t=shell.castRay(new R.Ray(origin,dir),.9,false);
    if(Math.abs(t-.5)>.025)missing.wall.push([s.id,t]);
    const [u,v]=s.start;
    const roof=shell.castRay(new R.Ray({x:u,y:s.top+3,z:v},{x:0,y:-1,z:0}),s.top-s.base+4,false);
    if(!(roof>=0)){
      // A zero-width f32 ray through a shared vertex can miss all adjacent
      // faces. Require that vertex, agreement from all four neighbours, and
      // a nonzero-radius shape cast at the original coordinate.
      const {points}=meshes.get('buildings');
      const vertex=points.findIndex((x,j)=>j%3===0 && Math.abs(x-u)<.0005 && Math.abs(points[j+2]-v)<.0005 && points[j+1]>y);
      const near=[[.002,0],[0,.002],[-.002,0],[0,-.002]].map(([dx,dz])=>
        shell.castRay(new R.Ray({x:u+dx,y:s.top+3,z:v+dz},{x:0,y:-1,z:0}),s.top-s.base+4,false));
      const shape=shell.castShape({x:0,y:0,z:0},new R.Ball(.12),{x:u,y:s.top+3,z:v},
        {x:0,y:0,z:0,w:1},{x:0,y:-1,z:0},0,s.top-s.base+4,true);
      if(vertex<0 || !shape || near.some(t=>t<0 || Math.abs(s.top+3-t-points[vertex+1])>.01))missing.roof.push(s.id);
      else roofVertexRetries.push(s.id);
    }
    // Centerline of the compact door leaf, 131 mm in front of its wall.
    const reveal=doorOffset(s);
    raycaster.set({x:origin.x+nx*reveal,y:origin.y,z:origin.z+nz*reveal},dir);
    raycaster.far=.55;
    const hits=raycaster.intersectObjects(a.doors,false);
    if(!hits.some(h=>Math.abs(h.distance-.369)<.005))missing.door.push(s.id);
    stats.sites++; stats.visualRays++;
  }
  // A host can attach a transient outdoor entry trigger without perforating
  // the exterior. Exercise an initial overlap and a complete exit in Rapier.
  if(registry.length){
    const {door:[x,y,z],normal:[nx,nz]}=registry[0];
    const center={x:x+.68*nx,y:y+1,z:z+.68*nz};
    const sensor=w.createCollider(R.ColliderDesc.ball(.5).setSensor(true).setTranslation(center.x,center.y,center.z));
    const body=w.createRigidBody(R.RigidBodyDesc.dynamic().setGravityScale(0).setTranslation(center.x,center.y,center.z));
    const player=w.createCollider(R.ColliderDesc.capsule(.48,.21),body);
    w.step();
    assert(w.intersectionPair(sensor,player),tile.id);
    body.setTranslation({...center,y:center.y+6},true);
    w.step();
    assert(!w.intersectionPair(sensor,player),tile.id);
    stats.triggers++;
  }
  w.free();
}

for(const tile of tiles){
  const near=await readScene(tile,'near'),far=await readScene(tile,'far');
  pressure(tile,near,far);
  release(near); release(far);
}
assert.deepEqual(errors,[]);
assert.deepEqual(layers,index.nearLayers);
const {landings}=JSON.parse(readFileSync('reports/trim6.json'));
assert.equal(stats.landingHits,landings.length);
assert.equal(stats.stairHits,4);
assert.equal(layers.landings,landings.reduce((count,x)=>count+x.index.length/3,0));
// The BCC site contains ornamental plantings independent of the canopy.
const cuts=JSON.parse(readFileSync('reports/treecuts6.json')).patches;
assert.equal(cuts.length,4);
assert.equal(cuts.reduce((n,p)=>n+p.drop.length,0),3*(24+80+160+80));
assert.equal(layers.bcc_site,193028-3*(24+80+160+80));
assert.equal(stats.trees,115000);
assert.equal(stats.sites,19367);
assert(stats.near>stats.far*10);
assert(stats.terrainRays>5000);
assert(stats.seamPoints>1000 && stats.triggers===owners.size);
assert(decoded>500);
console.log({tiles:tiles.length,decoded,...stats,roofVertexRetries});
for(const [k,list] of Object.entries(missing))if(list.length)console.log(k,list.length,list.slice(0,15));
assert.deepEqual(missing,{wall:[],roof:[],door:[]});
console.log('TILES PASS');
