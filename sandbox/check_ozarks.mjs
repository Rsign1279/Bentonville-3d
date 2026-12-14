// Load the production layer, linked world, or self-contained download entirely
// from disk. Usage: node sandbox/check_ozarks.mjs [--layer | --packed].
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {crc32,inflateSync} from 'node:zlib';
import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {treeStudy,woodlandAtlas} from './woodland.js';
import {vergeKinds} from './verges.js';
import {ridge} from './ridge.js';

const read=key=>readFileSync(new URL('../'+key,import.meta.url));
const json=key=>JSON.parse(read(key));
const packed=process.argv.includes('--packed'),layer=process.argv.includes('--layer');
assert(!(packed&&layer));
const first=layer?0:330;
const campuses=json('reports/campuses.json').sites;
const prior=json('realtime/BentonvilleCampuses.gltf');
const expected=['BentonvilleWater.glb',...Object.keys(campuses).map(k=>'campuses/'+k+'.glb'),'Ozarks.glb','Finishes.bin'];

function glb(bytes){
  assert.equal(bytes.toString('ascii',0,4),'glTF');
  assert.equal(bytes.readUInt32LE(4),2);
  assert.equal(bytes.readUInt32LE(8),bytes.length);
  const size=bytes.readUInt32LE(12);
  assert.equal(bytes.toString('ascii',16,20),'JSON');
  assert.equal(bytes.toString('ascii',24+size,28+size),'BIN\0');
  const doc=JSON.parse(bytes.subarray(20,20+size)),bin=bytes.subarray(28+size);
  assert.equal(bin.length,bytes.readUInt32LE(20+size));
  assert.deepEqual(doc.buffers,[{byteLength:bin.length}]);
  return {doc,bin};
}
const ozarks=read('realtime/Ozarks.glb'),source=glb(ozarks);
const bytes=layer?ozarks:packed?read('packages/BentonvilleWorld.glb'):read('realtime/BentonvilleWorld.gltf');
const single=packed||layer;
const {doc,bin}=single?glb(bytes):{doc:JSON.parse(bytes)};
const buffers=single?[bin]:doc.buffers.map(({uri,byteLength},i)=>{
  assert.equal(uri,expected[i]);
  const b=read('realtime/'+uri);
  assert.equal(b.length,byteLength);
  return b;
});
if(packed){
  // Compare every byte of each logical source buffer after the outer GLB
  // headers are removed. Then compare the document after applying offsets.
  const linked=json('realtime/BentonvilleWorld.gltf');
  assert.deepEqual(linked.buffers.map(o=>o.uri),expected);
  let base=0;
  const offsets=linked.buffers.map(({uri,byteLength})=>{
    const b=read('realtime/'+uri);
    assert.equal(b.length,byteLength);
    const data=uri.endsWith('.glb')?glb(b).bin:b;
    assert(data.equals(bin.subarray(base,base+data.length)),uri);
    const shift=base-(b.length-data.length);
    base+=data.length;
    return shift;
  });
  assert.equal(base,bin.length);
  for(const v of linked.bufferViews){
    v.byteOffset=(v.byteOffset||0)+offsets[v.buffer];
    v.buffer=0;
  }
  linked.buffers=[{byteLength:base}];
  assert.deepEqual(linked,doc);
}
assert.deepEqual(doc.scenes[doc.scene].nodes,doc.nodes.map((_,i)=>i));
assert.equal(doc.nodes.length,first+source.doc.nodes.length);
assert.equal(doc.nodes.length,doc.meshes.length);
assert(doc.extensionsRequired.includes('EXT_mesh_gpu_instancing'));
if(!layer){
  const old=prior.nodes.filter(n=>n.extras.group!=='trees');
  assert.equal(old.length,first);
  assert.deepEqual(doc.nodes.slice(0,first),old.map((o,i)=>({...o,mesh:i})));
  assert.equal(doc.images.length,prior.images.length+source.doc.images.length+12);
}
function view(i){
  const v=doc.bufferViews[i],b=buffers[v.buffer],offset=v.byteOffset||0;
  assert(offset>=0&&v.byteLength>0&&offset+v.byteLength<=b.length);
  return b.subarray(offset,offset+v.byteLength);
}
doc.bufferViews.forEach((_,i)=>view(i));
function vector(i){
  const a=doc.accessors[i],v=doc.bufferViews[a.bufferView];
  assert(a.componentType===5126&&!v.byteStride&&['VEC3','VEC4'].includes(a.type));
  const bytes=view(a.bufferView);
  return new Float32Array(bytes.buffer,bytes.byteOffset+(a.byteOffset||0),a.count*Number(a.type[3]));
}

// Check the three RGBA PNGs produced by the offline exporter, including
// DEFLATE payload, checksums and decoded pixels of the procedural leaf atlas.
function png(raw,w,h){
  assert.equal(raw.subarray(0,8).toString('hex'),'89504e470d0a1a0a');
  assert.equal(raw.readUInt32BE(16),w);assert.equal(raw.readUInt32BE(20),h);
  assert(raw[24]===8&&raw[25]===6);
  const data=[];
  let end=false;
  for(let i=8;i<raw.length;){
    const n=raw.readUInt32BE(i),kind=raw.toString('ascii',i+4,i+8);
    assert.equal(crc32(raw.subarray(i+4,i+8+n)),raw.readUInt32BE(i+8+n));
    if(kind==='IDAT')data.push(raw.subarray(i+8,i+8+n));
    i+=12+n;
    if(kind==='IEND'){
      // GLTFExporter includes up to three alignment bytes in the view.
      end=true;assert(raw.length-i<4&&raw.subarray(i).every(v=>v===0));
      break;
    }
  }
  assert(end);
  const scan=inflateSync(Buffer.concat(data),{maxOutputLength:h*(w*4+1)});
  assert.equal(scan.length,h*(w*4+1));
  const pixels=Buffer.alloc(w*h*4);
  for(let y=0;y<h;y++){
    const p=y*(4*w+1);
    assert.equal(scan[p],0);
    scan.copy(pixels,y*4*w,p+1,p+1+w*4);
  }
  return pixels;
}
for(const [i,img] of doc.images.entries()){
  assert(!img.uri);
  const b=view(img.bufferView),k=i-(layer?0:prior.images.length);
  if(k>=0&&k<3){
    assert.equal(img.mimeType,'image/png');
    const src=png(b,k?64:1024,k?64:512);
    if(!k)assert(src.equals(woodlandAtlas().image.data));
  }else if(k>=3){
    assert.equal(img.mimeType,'image/jpeg');
    assert(/^(asphalt|walk|metal|stucco)-(orm|normal|color)\.jpg$/.test(img.name));
    assert(b.equals(read('realtime/finishes/'+img.name)));
  }else if(img.mimeType==='image/jpeg')assert.equal(b.readUInt16BE(0),0xffd8);
  else assert.equal(b.readUInt32BE(0),0x89504e47);
}
function validateMesh(mesh,newLayer){
  const g=mesh.geometry,m=mesh.material;
  const {position:p,normal:n,color:c,uv}=g.attributes;
  assert(m.isMeshStandardMaterial&&p.itemSize===3&&p.count>0);
  for(const a of Object.values(g.attributes)){
    assert.equal(a.count,p.count);
    assert(a.array.every(Number.isFinite));
  }
  if(m.map||m.normalMap||m.roughnessMap||m.metalnessMap||m.aoMap)assert.equal(uv.itemSize,2);
  const f=g.index.array;
  assert(f.length&&f.length%3===0);
  for(const i of f)assert(i<p.count);
  if(newLayer){
    assert(n.itemSize===3&&c.itemSize===3);
    const v=new T.Vector3(),u=v.clone(),w=v.clone();
    for(let i=0;i<n.count;i++)assert(Math.abs(v.fromBufferAttribute(n,i).length()-1)<1e-5);
    let volume=0;
    for(let i=0;i<f.length;i+=3){
      u.fromBufferAttribute(p,f[i]);
      v.fromBufferAttribute(p,f[i+1]).sub(u);
      w.fromBufferAttribute(p,f[i+2]).sub(u);
      v.cross(w);
      assert(v.lengthSq()>1e-18,mesh.name+' degenerate face '+i/3);
      volume+=u.dot(v)/6;
    }
    assert(volume>0,mesh.name+' nonpositive oriented volume');
    if(mesh.isInstancedMesh){
      const matrix=new T.Matrix4();
      assert(mesh.count>0&&mesh.instanceMatrix.array.every(Number.isFinite));
      for(let i=0;i<mesh.count;i++){
        mesh.getMatrixAt(i,matrix);
        assert(matrix.determinant()>0);
      }
    }
  }
  return f.length/3;
}

const urls=new Map(),manager=new T.LoadingManager();
globalThis.self=globalThis;
// Three requests decoded bitmaps at material creation. Check the actual
// buffer contents above without requiring a browser bitmap implementation.
globalThis.createImageBitmap=async()=>({width:1,height:1});
globalThis.ProgressEvent??=class extends Event{constructor(type,opt){super(type);Object.assign(this,opt);}};
manager.setURLModifier(path=>{
  if(path.startsWith('blob:'))return path;
  assert(!single&&expected.includes(path),path);
  if(!urls.has(path))urls.set(path,URL.createObjectURL(new Blob([buffers[expected.indexOf(path)]])));
  return urls.get(path);
});
const stats={nodes:0,images:doc.images.length,trees:0,fittings:0,parked:0,drivers:0,cars:0,people:0,instances:0,faces:0};
try{
  const model=single?bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.length):bytes.toString('utf8');
  const {scene}=await new GLTFLoader(manager).parseAsync(model,'');
  scene.updateMatrixWorld(true);
  assert.deepEqual([...urls.keys()].sort(),single?[]:expected.sort());
  assert.equal(scene.children.length,doc.nodes.length);
  const groups=new Map();
  for(const [i,o] of scene.children.entries()){
    const n=doc.nodes[i],key=n.extras.group;
    assert.equal(o.userData.group,key);
    assert(o.matrixWorld.elements.every(Number.isFinite)&&o.matrixWorld.determinant()>0);
    let faces=0;
    o.traverse(m=>{if(m.isMesh)faces+=validateMesh(m,i>=first);});
    if(i<first){
      if(key==='campus'){
        const site=campuses[n.extras.site];
        assert.equal(faces,site.triangles);assert.equal(n.extras.building,site.building);
      }
      continue;
    }
    assert(o.isMesh);
    assert.equal(n.name,source.doc.nodes[i-first].name);
    if(!groups.has(key))groups.set(key,[]);
    groups.get(key).push({o,n,faces});
    stats.nodes++;stats.faces+=faces;
    if(o.isInstancedMesh)stats.instances+=o.count;
  }
  assert.deepEqual([...groups.keys()],['woodland','verges','parked','relief','tour','street life']);
  const trees=groups.get('woodland');
  assert.equal(trees.length,4);
  for(const [i,{o,n,faces}] of trees.entries()){
    const prototype=treeStudy(i,'mid');
    assert.equal(n.name,'Forest '+prototype.name);
    assert.equal(faces,prototype.geometry.index.count/3);
    assert.equal(o.material.alphaTest,.28);
    assert(o.material.map&&o.isInstancedMesh);
    assert.equal(o.count,[38250,38358,38386,6][i]);
    stats.trees+=o.count;
    if(!layer){
      const old=prior.nodes.find(a=>a.name==='Canopy '+(i+1));
      const before=old.extensions.EXT_mesh_gpu_instancing.attributes;
      const after=n.extensions.EXT_mesh_gpu_instancing.attributes;
      assert.deepEqual(vector(before.TRANSLATION),vector(after.TRANSLATION));
      const a=vector(before.SCALE),b=vector(after.SCALE);
      assert.equal(a.length,b.length);
      for(let j=0;j<a.length;j++)assert(Math.abs(a[j]-b[j])<1e-5);
    }
  }
  assert.equal(stats.trees,115000);
  const fittings=groups.get('verges');
  assert.deepEqual(fittings.map(r=>r.n.name),vergeKinds.map(k=>'Verge • '+k));
  for(const {o} of fittings){
    assert(o.isInstancedMesh&&o.material.normalMap&&o.material.roughnessMap&&o.material.metalnessMap);
    stats.fittings+=o.count;
  }
  assert(stats.fittings>60000);
  assert.equal(fittings.at(-1).o.count,fittings[vergeKinds.indexOf('lamp')].o.count);
  assert.equal(groups.get('parked').length,1);
  stats.parked=groups.get('parked')[0].o.count;
  assert.equal(stats.parked,182);
  assert.equal(groups.get('relief').length,1);
  const reference=ridge({ridge:read('reports/ridge.bin').toString('base64')});
  const terrain=groups.get('relief')[0].o.geometry;
  assert.deepEqual(terrain.attributes.position.array,reference.geometry.attributes.position.array);
  assert.deepEqual(terrain.index.array,reference.geometry.index.array);
  for(const group of ['tour','street life']){
    const records=groups.get(group);
    const bodies=records.filter(r=>r.n.name==='Finish paint'),axles=records.filter(r=>r.n.name==='Axles');
    assert.equal(bodies.length,axles.length);
    for(const {o} of axles)assert(o.isInstancedMesh&&o.count===4);
    if(group==='tour'){
      stats.drivers=bodies.length;
      assert.equal(stats.drivers,3);assert.equal(records.length,30);
      for(const name of ['head','tail','left','right','reverse','glass'])
        assert.equal(records.filter(r=>r.n.name==='Finish '+name).length,3);
    }else{
      stats.cars=bodies.length;
      stats.people=records.filter(r=>r.n.name.startsWith('Pedestrian ')).length;
      assert(stats.cars>=3&&stats.people>0);
    }
  }
  console.log('OZARKS PASS',layer?'layer':packed?'packed':'linked',JSON.stringify(stats));
}finally{for(const address of urls.values())URL.revokeObjectURL(address);}
