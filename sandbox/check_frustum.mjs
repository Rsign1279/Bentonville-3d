import {instancePass} from './frustum.js';
import * as T from 'three';
import assert from 'node:assert/strict';

const root=new T.Group(),camera=new T.PerspectiveCamera(61,1.6,.04,100);
const box=new T.BoxGeometry(.85,1.9,2.34);
const mesh=new T.InstancedMesh(box,new T.MeshBasicMaterial(),401);
mesh.frustumCulled=false;
root.add(mesh);
root.position.set(3.1,-.9,4.5);
const mat=new T.Matrix4();
for(let i=0;i<mesh.count;i++){
  mat.makeRotationY(i).scale(new T.Vector3(1+i%5,1+i%3,1)).setPosition((i%23-11)*3,i%12-6,(i%19-9)*5);
  mesh.setMatrixAt(i,mat);
  mesh.setColorAt(i,new T.Color(i,0,1));
}
const render=instancePass(root),raw=mesh.instanceMatrix.array,color=mesh.instanceColor.array;
const f=new T.Frustum(),m=new T.Matrix4(),p=new T.Vector3(),attr=box.attributes.position;
let poses=0,checked=0,omitted=0;
for(let k=0;k<40;k++){
  camera.rotation.set(Math.sin(k),k,.1,'YXZ');
  camera.updateMatrixWorld(true);
  f.setFromProjectionMatrix(m.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse));
  render(camera,false,()=>{
    poses++;
    let kept=0;
    for(let i=0;i<401;i++){
      if(kept<mesh.count&&mesh.instanceColor.array[kept*3]===i){
        assert.deepEqual(mesh.instanceMatrix.array.subarray(kept*16,kept*16+16),raw.subarray(i*16,i*16+16));
        kept++;continue;
      }
      omitted++;
      mat.fromArray(raw,16*i).premultiply(mesh.matrixWorld);
      const corners=[];
      for(let j=0;j<attr.count;j++){corners.push(p.fromBufferAttribute(attr,j).applyMatrix4(mat).clone());checked++;}
      assert(f.planes.some(plane=>corners.every(v=>plane.distanceToPoint(v)<0)));
    }
    assert.equal(mesh.count,kept);
  });
  assert.equal(mesh.count,401);
  assert.equal(mesh.instanceMatrix.array,raw);
  assert.equal(mesh.instanceColor.array,color);
  render(camera,true,()=>assert.equal(mesh.count,401));
}
assert(omitted>10000);
assert.throws(()=>render(camera,false,()=>{throw Error('Abort draw');}),/Abort draw/);
assert.equal(mesh.count,401);assert.equal(mesh.instanceMatrix.array,raw);
console.log('FRUSTUM PASS',poses,'cameras,',omitted,'omitted instances,',checked,'verified vertices');
