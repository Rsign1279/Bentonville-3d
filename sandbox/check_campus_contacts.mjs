// Independent GLTFLoader readback, per-face Rapier rays and tiled motion sweeps.
// Run from any directory with node sandbox/check_campus_contacts.mjs.
import assert from 'node:assert/strict';
import {mkdirSync, mkdtempSync, readFileSync, rmSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {gunzipSync} from 'node:zlib';
import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import R from '@dimforge/rapier3d-compat';
import {buildCampuses} from './campus_build.mjs';
import {contactLayer} from './campuses.js';
import {createPhysics} from './physics.js';

const read=path=>readFileSync(new URL('../'+path,import.meta.url));
globalThis.self=globalThis;
// GLTFLoader still decodes the full geometry, no raster hardware needed.
globalThis.createImageBitmap=async()=>({width:1,height:1});

async function check(output){
  const {campuses,bundles}=buildCampuses(read,output);
  const contacts=await contactLayer({campuses});
  const sites=Object.keys(campuses.art);
  assert.deepEqual(sites.slice().sort(),['bcc','bhs','crystal','west']);
  assert.equal(contacts.children.length,sites.length);
  assert.equal(campuses.hulls,null);
  // Isolate the contacts from the original city GLB. A hit on a base wall
  // must never mask the absence of the corresponding new contact mesh.
  const physics=await createPhysics(contacts,()=>-1000);
  try{
    let count=0;
    for(const [i,key] of sites.entries()){
      const site=campuses.art[key];
      const data=read('realtime/campuses/'+key+'.glb');
      const wire=readFileSync(output+'/'+site.file);
      assert(wire.equals(Buffer.from(bundles[key],'base64')),key+' offline bundle differs');
      assert(gunzipSync(wire).equals(data),key+' streamed file differs');
      const {scene}=await new GLTFLoader().parseAsync(
        data.buffer.slice(data.byteOffset,data.byteOffset+data.byteLength),'');
      scene.updateMatrixWorld(true);
      const contact=contacts.children[i];
      const geometry=contact.geometry;
      const actual=geometry.attributes.position,index=geometry.index.array;
      assert.equal(index.length,site.triangles*3);
      let cursor=0;
      const artPoint=new T.Vector3(),hitPoint=new T.Vector3();
      scene.traverse(node=>{
        if(!node.isMesh)return;
        const pos=node.geometry.attributes.position;
        for(const src of node.geometry.index.array){
          artPoint.fromBufferAttribute(pos,src).applyMatrix4(node.matrixWorld);
          hitPoint.fromBufferAttribute(actual,index[cursor]).applyMatrix4(contact.matrixWorld);
          assert(artPoint.equals(hitPoint),key+' mismatched corner '+cursor);
          cursor++;
        }
      });
      assert.equal(cursor,index.length,key+' missing rendered corners');
      const hits=exercise(key,geometry,physics);
      count+=site.triangles;
      console.log(key,site.triangles,'triangles,',cursor,'matching corners,',hits);
    }
    assert.deepEqual(physics.stats.triangles,{structure:count});
    assert(physics.stats.loaded>16 && physics.stats.resident<=16);
    console.log(physics.stats.engine,count,'campus faces checked,',physics.stats.loaded,
                'tiles visited,',physics.stats.resident,'resident');
  }finally{
    physics.dispose();
  }
}

function exercise(key,geometry,physics){
  const vertices=geometry.attributes.position.array,index=geometry.index.array;
  // Recenter in site coordinates for millimeter-scale ray precision.
  geometry.computeBoundingBox();
  const o=geometry.boundingBox.getCenter(new T.Vector3()).floor();
  const points=vertices.slice();
  for(let i=0;i<points.length;i+=3){
    points[i]-=o.x;points[i+1]-=o.y;points[i+2]-=o.z;
  }
  const world=new R.World({x:0,y:0,z:0});
  try{
    const shape=world.createCollider(R.ColliderDesc.trimesh(points,index));
    world.step();
    // Read the baked WASM collider back, including winding and vertex order.
    assert.deepEqual(shape.indices(),index,key+' Rapier indices changed');
    assert.deepEqual(shape.vertices(),points,key+' Rapier vertices changed');
    const a=new T.Vector3(),b=new T.Vector3(),c=new T.Vector3();
    const center=new T.Vector3(),normal=new T.Vector3(),start=new T.Vector3();
    const direction=new T.Vector3(),ray=new R.Ray(start,direction);
    let rays=0,nearest=0;
    const modes={fly:0,walk:0,car:0,swim:0};
    const moving={...modes};
    const stride=Math.ceil((index.length/3)/32)*3;
    for(let i=0;i<index.length;i+=3){
      a.fromArray(points,index[i]*3);
      b.fromArray(points,index[i+1]*3);
      c.fromArray(points,index[i+2]*3);
      T.Triangle.getNormal(a,b,c,normal);
      assert(normal.lengthSq()>.999,key+' degenerate contact at '+i/3);
      center.copy(a).add(b).add(c).multiplyScalar(1/3);
      // A neighboring component can legitimately sit closer than the
      // intended surface. The first hit may never lie past the target.
      start.copy(center).addScaledVector(normal,.025);
      direction.copy(normal).negate();
      const hit=world.castRay(ray,.026,false);
      assert(hit && hit.collider.handle===shape.handle &&
             hit.timeOfImpact>=0 && hit.timeOfImpact<=.026,key+' ray missed '+i/3);
      rays++;
      if(Math.abs(hit.timeOfImpact-.025)<=.001)nearest++;
      if(i%stride)continue;
      center.add(o);
      for(const [mode,dy] of [['fly',0],['walk',.675],['car',.47],['swim',0]]){
        const from=center.clone().addScaledVector(normal,5);
        const to=center.clone().addScaledVector(normal,-5);
        from.y+=dy;to.y+=dy;
        const cast=physics.sweep(from,to,mode);
        assert(cast?.kind==='structure' && cast.toi>=0 && cast.toi<=.5,
          key+' '+mode+' swept through face '+i/3+' '+JSON.stringify(cast));
        if(cast.toi>0)moving[mode]++;
        modes[mode]++;
      }
    }
    assert.equal(rays,index.length/3);
    assert(nearest>0,key+' no unoccluded contacts');
    for(const mode of Object.keys(modes)){
      assert.equal(modes[mode],32);
      assert(moving[mode]>0,key+' never swept from clear space for '+mode);
    }
    return {rays,atTarget:nearest,sweeps:modes,nonOverlappingStarts:moving};
  }finally{
    world.free();
  }
}

const tmp=fileURLToPath(new URL('../.tmp/',import.meta.url));
mkdirSync(tmp,{recursive:true});
const output=mkdtempSync(tmp+'campus-contacts-');
try{
  await check(output);
}finally{
  rmSync(output,{recursive:true});
}
