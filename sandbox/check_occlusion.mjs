// Independent line-of-sight oracle for conservative instance rejection.
import * as T from 'three';
import assert from 'node:assert/strict';
import {instancePass} from './frustum.js';

const scene=new T.Scene(),campus=new T.Group();
scene.add(campus);
const camera=new T.PerspectiveCamera(72,1.5,.1,150);
const geometry=new T.BufferGeometry();
// A deliberately sloping roof, with separate vertices on the UV seam.
geometry.setAttribute('position',new T.Float32BufferAttribute([
 -3,-2,-6, 3,-2,-6, 3,3,-6, -3,-2,-6, 3,3,-6, -3,1,-6
],3));
geometry.setIndex([0,1,2,3,4,5]);
const wall=new T.Mesh(geometry,new T.MeshStandardMaterial());
wall.material.name='Facade and footing';
campus.add(wall);
const mesh=new T.InstancedMesh(new T.BoxGeometry(.9,1.2,.5),new T.MeshStandardMaterial(),8);
mesh.frustumCulled=false;
scene.add(mesh);
const centers=[[0,0,-14],[3,0,-18],[-5.9,0,-12],[0,3.9,-12],[0,0,-4],
  [0,0,-6.11],[-7,-.4,-20],[0,-3.8,-12]];
centers.forEach(([x,y,z],i)=>{
  mesh.setColorAt(i,new T.Color(i,0,0));
  mesh.setMatrixAt(i,new T.Matrix4().makeRotationY(i*.31).setPosition(x,y,z));
});
const draw=instancePass(scene,campus);
assert.equal(draw.stats.walls,1);
const raw=mesh.instanceMatrix.array,color=mesh.instanceColor.array;
function ids(shadow=false){
  const visible=draw(camera,shadow,()=>Array.from({length:mesh.count},(_,i)=>mesh.instanceColor.getX(i)));
  assert.equal(mesh.count,8);
  assert.equal(mesh.instanceMatrix.array,raw);
  assert.equal(mesh.instanceColor.array,color);
  assert.equal(draw.stats.occluded,8-visible.length);
  return visible;
}
assert.deepEqual(ids(),[2,3,4,5,7]);
assert.equal(ids(true).length,8);
// A live LOD swap keeps the InstancedMesh and replaces its geometry. The
// wider shape protrudes past the wall, so reusing the original box is unsafe.
const narrow=mesh.geometry;
mesh.geometry=new T.BoxGeometry(26,1.2,.5);
mesh.geometry.computeBoundingSphere();
mesh.computeBoundingSphere();
assert.equal(mesh.geometry.boundingBox,null);
assert.equal(ids(true).length,8);
assert.equal(ids().length,8);
assert.equal(mesh.geometry.boundingBox.max.x,13);
mesh.geometry.dispose();
mesh.geometry=narrow;
mesh.computeBoundingSphere();
assert.deepEqual(ids(),[2,3,4,5,7]);
for(const change of [{transparent:true},{opacity:.4},{alphaTest:.2},{visible:false},
  {depthWrite:false},{side:T.BackSide},{wireframe:true}]){
  const key=Object.keys(change)[0],original=wall.material[key];
  Object.assign(wall.material,change);
  assert.equal(ids().length,8,key);
  wall.material[key]=original;
}
campus.visible=false;
assert.equal(ids().length,8);
campus.visible=true;
wall.layers.set(1);
assert.equal(ids().length,8);
wall.userData.drawnFace=i=>i===0;
assert.equal(ids().length,8);
wall.userData.drawnFace=()=>true;
assert.equal(ids().length,5);
wall.layers.set(0);
delete wall.userData.drawnFace;
assert.throws(()=>draw(camera,false,()=>{throw Error('abort');}),/abort/);
assert.equal(mesh.instanceMatrix.array,raw);
assert.equal(mesh.instanceColor.array,color);
assert.equal(mesh.count,8);

const ray=new T.Raycaster(),matrix=new T.Matrix4(),p=new T.Vector3();
let tested=0;
for(let i=0;i<70;i++){
  camera.position.set(1.9*Math.sin(i),.65*Math.cos(.3*i),.1*Math.sin(i*.7));
  camera.lookAt(0,0,-13);
  const retained=ids();
  for(let j=0;j<centers.length;j++)if(!retained.includes(j)){
    mesh.getMatrixAt(j,matrix);
    for(let k=0;k<mesh.geometry.attributes.position.count;k++){
      p.fromBufferAttribute(mesh.geometry.attributes.position,k).applyMatrix4(matrix);
      const d=p.distanceTo(camera.position);
      ray.set(camera.position,p.sub(camera.position).normalize());
      const hits=ray.intersectObject(wall);
      assert(hits.length&&hits[0].distance<d);
      tested++;
    }
  }
}
assert(tested>3000);
console.log('OCCLUSION PASS',tested,'independently ray-tested hidden vertices and all reveal cases');
