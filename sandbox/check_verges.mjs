// node sandbox/check_verges.mjs  —  no DOM, network, or live GPU required.
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {buildGround} from './ground.js';
import {verges,vergeKinds} from './verges.js';

const file=name=>readFileSync(new URL('../'+name,import.meta.url));
const report=JSON.parse(file('reports/verges.json'));
const raw=file('reports/verges.bin');
assert.equal(report.sha256,createHash('sha256').update(raw).digest('hex'));
assert.deepEqual(report.kinds,vergeKinds.slice(0,-1));
assert.equal(report.stride,16);
assert.equal(raw.length,report.bytes);
assert.equal(raw.length,16*Object.values(report.counts).reduce((a,b)=>a+b));
assert(raw.length<1_500_000);
const counts=Object.fromEntries(report.kinds.map(k=>[k,0]));
const supports=[];
const spans=[];
for(let i=0;i<raw.length;i+=16){
  const k=report.kinds[raw[i]];
  assert(k && raw.readUInt16LE(i+11)>0 && raw.readUInt16LE(i+13)>0);
  counts[k]++;
  const x=raw.readInt32LE(i+1)/100,z=-raw.readInt32LE(i+5)/100;
  if(k==='pole'||k==='tower')supports.push({x,z,tower:k==='tower'});
  if(k==='wire'){
    const a=raw.readInt16LE(i+9)*Math.PI/32767, w=raw.readUInt16LE(i+11)*.01;
    assert(w>3.98&&w<=500);
    spans.push([{x,z,tower:!!(raw[i+15]&1)},
      {x:x+w*Math.cos(a),z:z-w*Math.sin(a),tower:!!(raw[i+15]&2)}]);
  }
}
assert.deepEqual(counts,report.counts);
assert(counts.wire>400&&counts.hydrant>1500&&counts.mail>6000&&counts.porch>5000);
for(const pair of spans)for(const pt of pair){
  assert(supports.some(s=>pt.tower===s.tower&&Math.hypot(pt.x-s.x,pt.z-s.z)<.05));
}

const glb=file('realtime/Bentonville.glb');
globalThis.self=globalThis;
globalThis.createImageBitmap=async()=>({width:1,height:1});
const {scene}=await new GLTFLoader().parseAsync(
  glb.buffer.slice(glb.byteOffset,glb.byteOffset+glb.length),'');
const ground=buildGround(scene);
const kit=verges({verges:raw.toString('base64')},ground);
const full=kit.full(), contacts=kit.contacts;
assert.equal(full.children.length,vergeKinds.length);
const basis=new T.Matrix4(), copy=new T.Matrix4(), p=new T.Vector3(), q=new T.Quaternion(), s=new T.Vector3();
const a=p.clone(),b=p.clone(),c=p.clone();
function checkGeometry(geom){
  const v=geom.attributes.position,f=geom.index.array;
  assert(v.count && f.length && f.length%3===0);
  for(const attr of Object.values(geom.attributes))assert(attr.array.every(Number.isFinite));
  for(let j=0;j<f.length;j+=3){
    a.fromBufferAttribute(v,f[j]);b.fromBufferAttribute(v,f[j+1]);c.fromBufferAttribute(v,f[j+2]);
    const face=b.sub(a).cross(c.sub(a));
    assert(face.length()>1e-9);
    if(geom.attributes.normal)assert(face.dot(a.fromBufferAttribute(geom.attributes.normal,f[j]))>0);
  }
}

let total=0;
const byName={};
for(const [k,obj] of full.children.entries()){
  assert(obj.isInstancedMesh&&obj.count>0);
  assert(obj.material.isMeshStandardMaterial&&obj.material.normalMap?.isDataTexture&&obj.material.roughnessMap?.isDataTexture);
  checkGeometry(obj.geometry);
  const kind=vergeKinds[k],requested=counts[kind==='glow'?'lamp':kind];
  assert(obj.count===kit.stats.sites[k]);
  assert(obj.count<=requested&&obj.count>=requested*.85);
  total+=obj.count;
  byName[kind]=obj.count;
  for(let i=0;i<obj.count;i++){
    obj.getMatrixAt(i,basis);
    assert(basis.elements.every(Number.isFinite));
    basis.decompose(p,q,s);
    assert(Math.min(...s.toArray())>0&&Math.abs(q.length()-1)<1e-5);
    copy.compose(p,q,s);
    assert(basis.elements.every((x,j)=>Math.abs(x-copy.elements[j])<1e-4));
    if(kind==='lamp'){
      full.children[16].getMatrixAt(i,copy);
      assert(basis.equals(copy));
    }
  }
}
assert.equal(contacts,kit.contacts);
assert.equal(contacts.children.length,11);
let contactFaces=0;
for(const obj of contacts.children){
  assert(obj.userData.group==='streetscape'||obj.userData.group==='structure');
  checkGeometry(obj.geometry);
  const faces=obj.geometry.index.count/3;
  assert(faces%12===0&&faces<2**20);
  contactFaces+=faces;
}

const samples=[[-1046,5455],[1142,-864]];
for(const obj of full.children){
  obj.getMatrixAt(0,basis);
  samples.push([basis.elements[12],basis.elements[14]]);
}
const seen=new Set(), limits=[11500,28000,55000,94000],peak=limits.map(()=>({triangles:0,calls:0}));
for(const [x,z] of samples){
  const pos={x,y:ground(x,z)+1.62,z};
  for(const [i,quality] of ['Low','Medium','High','Ultra'].entries()){
    assert(kit.update(pos,quality,0));
    assert.equal(kit.stats.level,i);
    const objects=kit.group.children.filter(m=>m.visible);
    assert(objects.length&&objects.length<=17);
    const triangles=objects.reduce((a,m)=>a+m.count*m.geometry.index.count/3,0);
    assert.equal(kit.stats.calls,objects.length);
    assert.equal(kit.stats.triangles,triangles);
    assert(triangles>0&&triangles<=limits[i]);
    peak[i].triangles=Math.max(peak[i].triangles,triangles);
    peak[i].calls=Math.max(peak[i].calls,objects.length);
    const lamp=kit.group.children.at(-1);
    assert(lamp.material.emissiveIntensity<.1);
    assert.equal(kit.update(pos,i,1),false);
    assert(lamp.material.emissiveIntensity>2);
    for(const obj of objects){
      assert(obj.count>0&&obj.count<=obj.instanceMatrix.count);
      assert(Number.isFinite(obj.boundingSphere.radius));
      if(!seen.has(obj.geometry)){checkGeometry(obj.geometry);seen.add(obj.geometry);}
    }
  }
}
assert.equal(seen.size,2*vergeKinds.length);
console.log('VERGES PASS',JSON.stringify({total,byName,contactFaces,views:samples.length*4,peak}));
