// Exercise the production actor meshes and cached-shadow exclusions.
import assert from 'node:assert/strict';
import * as T from 'three';
import {liveShadows} from './contacts.js';
import {chaseRig,createCar,poseCar} from './motoring.js';
import {pedestrian} from './pedestrians.js';

const scene=new T.Scene(),root=new T.Group(),agents=[];
scene.add(root);
const surface=(x,z)=>.072*x-.036*z;
function noCast(o){o.traverse(m=>{if(m.isMesh)assert(!m.castShadow);});}
function spawn(index,walk){
  const asset=walk?pedestrian(index,new T.MeshStandardMaterial()):{mesh:createCar({detail:'traffic'})};
  const o=asset.mesh;
  root.add(o);
  if(walk)o.position.set(index,0,2);
  else poseCar(o,surface,{x:index*7,z:17,yaw:index*.9});
  agents.push({walk,asset});
  return o;
}
const update=liveShadows(scene,{root,agents});
const batch=scene.getObjectByName('Moving street contacts');
assert(batch.isInstancedMesh&&batch.material.transparent&&!batch.material.depthWrite);
assert.equal(batch.geometry.index.count,6);
update();
assert(!batch.visible&&batch.count===0);
for(let i=0;i<21;i++)spawn(i,i>=10);
update(.73);
assert.equal(batch.count,21);
assert(batch.visible&&batch.boundingSphere.radius>5);
assert.equal(batch.material.uniforms.dark.value,.73);
const m=new T.Matrix4(),up=new T.Vector3(0,1,0);
function validate(){
  for(const [i,a] of agents.entries()){
    const o=a.asset.mesh;
    noCast(o);
    batch.getMatrixAt(i,m);
    const point=new T.Vector3().setFromMatrixPosition(m);
    const offset=new T.Vector3(0,a.walk?.031:.043,0).applyMatrix4(o.matrixWorld);
    assert(point.distanceTo(offset)<1e-4);
    const n=up.clone().transformDirection(m);
    assert(n.dot(up.clone().applyQuaternion(o.quaternion))>.99999);
    const span=new T.Vector3().setFromMatrixScale(m).x;
    assert(a.walk?span<1.6:span>3);
  }
}
validate();
const old=batch.instanceMatrix.array.slice();
poseCar(agents[0].asset.mesh,surface,{x:-14,z:36,yaw:1.4});
agents[10].asset.mesh.position.z+=3;
update(1);validate();
assert.notDeepEqual(old,batch.instanceMatrix.array);
root.visible=false;update();assert(!batch.visible);
root.visible=true;
agents.length=0;
spawn(3,false);
update();assert.equal(batch.count,1);validate();
agents.length=0;update();
assert.equal(batch.count,0);
assert(!batch.visible);
const chase=chaseRig(scene,surface);
chase.show(true);
for(const q of [0,2]){
  chase.quality(q);
  chase.update({x:1,z:2,yaw:.1,speed:5},0);
  noCast(scene.getObjectByName('Player vehicle'));
  assert(scene.getObjectByName('Chassis contact').visible);
}
assert(createCar().getObjectByName('Finish paint').castShadow);
console.log('CONTACTS PASS 21 moving actors, one draw, 42 triangles, grade, motion, retirement and player LODs');
