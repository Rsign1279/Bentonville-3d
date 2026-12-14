// Small, material-batched solid + door layer for tools without a streaming API.
import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {GLTFExporter} from 'three/addons/exporters/GLTFExporter.js';
import {readFileSync as read,writeFileSync as write} from 'node:fs';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import {buildGround} from './ground.js';
import {skinTile6} from './skin6.js';
import {clipRoads6} from './pressure6.js';
globalThis.FileReader=class{async readAsArrayBuffer(b){this.result=await b.arrayBuffer();this.onloadend();}};
globalThis.self=globalThis;
globalThis.createImageBitmap=async()=>({width:1,height:1});
globalThis.ProgressEvent??=class extends Event{constructor(k,o){super(k);Object.assign(this,o);}};
const registry=read('reports/volume6.json'),{buildings}=JSON.parse(registry);
const decode=async bytes=>(await new GLTFLoader().parseAsync(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.length),'')).scene;
const base=await decode(read('realtime/Bentonville.glb'));
clipRoads6(base,{treecuts6:JSON.parse(read('reports/treecuts6.json')),volume6:{buildings},trim6:JSON.parse(read('reports/trim6.json'))});
const web=buildGround(base);
const masterMode=process.argv.includes('--master');

function master(){
  const b=read('derived/surface8.bin'),[x0,y0,h,w]=new Int32Array(b.buffer,b.byteOffset,4);
  const data=new Float32Array(b.buffer,b.byteOffset+16,h*w);
  function terrain(x,z){
    let u=(x-x0)/8,v=(-z-y0)/8;
    const i=Math.floor(u),j=Math.floor(v),k=j*w+i;
    if(i<0||i>=w-1||j<0||j>=h-1)return web.terrain(x,z);
    u-=i;v-=j;
    return data[k]*(1-Math.max(u,v))+data[k+w+1]*Math.min(u,v)+data[k+1]*Math.max(0,u-v)+data[k+w]*Math.max(0,v-u);
  }
  function g(x,z){return terrain(x,z)+Math.max(0,web(x,z)-web.terrain(x,z));}
  return Object.assign(g,{terrain,blocked:web.blocked});
}

const ground=masterMode ? master() : web;
if(masterMode)for(const site of buildings){
  const [x,y,z]=site.door;
  const dy=ground(x,z)-web(x,z);
  if(!Number.isFinite(dy))continue;
  if(site.layer==='visits'){
    let base=site.base+dy;
    for(const ring of site.rings)for(let i=1;i<ring.length;i++){
      const [a,b]=ring[i-1],[c,d]=ring[i],n=Math.ceil(Math.hypot(c-a,d-b));
      for(let j=0;j<n;j++){
        const y=ground.terrain(a+(c-a)*j/n,b+(d-b)*j/n);
        if(Number.isFinite(y))base=Math.min(base,y-.16);
      }
    }
    Object.assign(site,{base,top:site.top+dy,eave:site.eave+dy,doorTop:site.doorTop+dy});
  }
  site.door[1]=y+dy;
}
const scene=new T.Scene();
const counts={buildings:buildings.length,added:buildings.filter(s=>s.layer==='visits').length,
  registry:createHash('sha256').update(registry).digest('hex')};
assert.equal(counts.added,1955);
assert.equal(counts.buildings,19367);
for(const added of [true,false]){
  const group=skinTile6(buildings.filter(s=>(s.layer==='visits')===added),ground,{compact:true,lod:1});
  group.name=added?'Estimated volumes • doors and windows':'Additional doors • existing buildings';
  group.userData={...counts,layer:added?'new':'existing'};
  for(const mesh of group.children){
    // The compact export uses vertex colours. No texture references.
    const g=mesh.geometry;
    g.deleteAttribute('uv');
    const c=g.getAttribute('color');
    g.setAttribute('color',new T.Uint8BufferAttribute(Uint8Array.from(c.array,x=>Math.round(255*x)),3,true));
  }
  scene.add(group);
}
for(const pad of JSON.parse(read('reports/trim6.json')).landings||[]){
  const g=new T.BufferGeometry();
  g.setAttribute('position',new T.Float32BufferAttribute(pad.position,3));
  g.setIndex(pad.index);
  g.computeVertexNormals();
  const m=new T.Mesh(g,new T.MeshStandardMaterial({name:'Concrete sill',color:0xb2ab9e,roughness:.86}));
  m.name='Entry deck '+pad.id;
  scene.children[0].add(m);
}
const data=Buffer.from(await new GLTFExporter().parseAsync(scene,{binary:true}));
const path=masterMode?'derived/Portals8.glb':'realtime/Portals.glb';
if(process.argv.includes('--check'))assert(data.equals(read(path)));
else write(path,data);
assert(data.length<100000000);
const result=await decode(data);
let faces=0,meshes=0;
assert.equal(result.children.length,2);
result.traverse(m=>{
  if(!m.isMesh)return;
  const g=m.geometry;
  assert(g.attributes.position.array.every(Number.isFinite));
  assert(g.index.array.every(i=>i<g.attributes.position.count));
  assert((g.attributes.color||m.material.name==='Concrete sill') && g.attributes.normal);
  faces+=g.index.count/3; meshes++;
});
assert(faces>counts.buildings*2 && meshes>4);
console.log('PORTAL MODEL PASS',JSON.stringify({...counts,faces,meshes,bytes:data.length}));
