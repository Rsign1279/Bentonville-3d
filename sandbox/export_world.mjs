// Offline static snapshots of the same procedural meshes as in the explorer.
import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {GLTFExporter} from 'three/addons/exporters/GLTFExporter.js';
import {crc32,deflateSync} from 'node:zlib';
import {readFileSync as read,writeFileSync} from 'node:fs';
import {buildGround} from './ground.js';
import {driver} from './driving.js';
import {createCar,laneGuide,parkedDetails,poseCar} from './motoring.js';
import {createTraffic} from './traffic.js';
import {treeStands} from './woodland.js';
import {verges} from './verges.js';
import {ridge} from './ridge.js';
import assert from 'node:assert/strict';

// Three's browser exporter needs only RGBA DataTexture -> PNG and Blob reads.
function u32(n){const b=Buffer.alloc(4);b.writeUInt32BE(n);return b;}
function chunk(name,data=Buffer.alloc(0)){
  const body=Buffer.concat([Buffer.from(name),data]);
  return Buffer.concat([u32(data.length),body,u32(crc32(body))]);
}
globalThis.ImageData=class {constructor(data){this.data=data;}};
globalThis.OffscreenCanvas=class{
  getContext(){return {putImageData:i=>{this.data=i.data;}};}
  async convertToBlob(){
    const w=this.width,h=this.height,rows=Buffer.alloc((4*w+1)*h);
    assert.equal(this.data.length,4*w*h);
    for(let j=0;j<h;j++)rows.set(this.data.subarray(j*4*w,(j+1)*4*w),j*(4*w+1)+1);
    const head=Buffer.concat([u32(w),u32(h),Buffer.from([8,6,0,0,0])]);
    return new Blob([Buffer.from('89504e470d0a1a0a','hex'),chunk('IHDR',head),chunk('IDAT',deflateSync(rows)),chunk('IEND')],{type:'image/png'});
  }
};
globalThis.FileReader=class{async readAsArrayBuffer(b){this.result=await b.arrayBuffer();this.onloadend();}};
globalThis.self=globalThis;
globalThis.createImageBitmap=async()=>({width:1,height:1});
globalThis.ProgressEvent??=class extends Event{constructor(k,o){super(k);Object.assign(this,o);}};

const doc=name=>JSON.parse(read('reports/'+name+'.json'));
const cfg={traffic:doc('traffic'),drive:doc('drive'),parked:doc('streetscape').vehicles_local_e_n_deg_paint};
for(const k of ['verges','ridge'])cfg[k]=read('reports/'+k+'.bin').toString('base64');
const bytes=read('realtime/Bentonville.glb');
const {scene:base}=await new GLTFLoader().parseAsync(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.length),'');
const web=buildGround(base);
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
async function write(path,ground){
  const scene=new T.Scene();
  function layer(group,obj){
    obj.updateMatrixWorld(true);
    obj.traverseVisible(o=>{
      if(!o.isMesh||o.count===0)return;
      const m=o.material;
      // G/B hold roughness/metallic in the same packed fittings texture.
      if(m.roughnessMap&&!m.metalnessMap)m.metalnessMap=m.roughnessMap;
      const dst=o.isInstancedMesh?new T.InstancedMesh(o.geometry,m,o.count):new T.Mesh(o.geometry,m);
      dst.name=(o.name||m.name||group);
      dst.userData={group};
      if(o.isInstancedMesh){
        const a=new T.Matrix4();
        for(let i=0;i<o.count;i++){
          o.getMatrixAt(i,a);a.premultiply(o.matrixWorld);
          if(group==='woodland'&&ground!==web){
            const e=a.elements;
            e[13]+=ground.terrain(e[12],e[14])-web.terrain(e[12],e[14]);
          }
          assert(a.elements.every(Number.isFinite)&&a.determinant()>0,dst.name);
          dst.setMatrixAt(i,a);
        }
      }else{dst.matrixAutoUpdate=false;dst.matrix.copy(o.matrixWorld);}
      scene.add(dst);
    });
  }
  layer('woodland',treeStands(base));
  layer('verges',verges(cfg,ground).full());
  layer('parked',parkedDetails(cfg,ground));
  layer('relief',ridge(cfg));
  const road=driver(laneGuide(cfg),ground);
  for(const [x,z,yaw] of [[-1046,5455,0],[1130,-866,-Math.PI/2],[3257.23,-2192.51,2.321]]){
    const p=road.start(x,z,yaw);
    const car=poseCar(createCar(),ground,p);
    console.log('coupe',car.position.toArray(),p.yaw);
    layer('tour',car);
    const fleet=createTraffic(new T.Scene(),cfg,ground,null);
    fleet.update(p,0,p,0,3,false);
    layer('street life',fleet.root);
  }
  const blob=await new GLTFExporter().parseAsync(scene,{binary:true});
  assert(blob.byteLength<100000000);
  writeFileSync(path,Buffer.from(blob));
  console.log(path,scene.children.length,blob.byteLength);
}
if(!process.argv.includes('--web'))await write('derived/Ozarks8.glb',master());
if(!process.argv.includes('--master'))await write('realtime/Ozarks.glb',web);
