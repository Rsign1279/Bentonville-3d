// Rebuild this small local Rapier world only when the instanced bed changes.
// Keep plants flexible and leave schooling animals free to swim clear.
import R from '@dimforge/rapier3d-compat';
import {Matrix4,Vector3} from 'three';

export function bedContacts(){
  let world,ox,oz;
  const q={x:0,y:0,z:0,w:1},probe=new R.Ball(.26);
  function reset(){world?.free();world=null;}
  function plant(group,x,z){
    reset();
    ox=x;oz=z;
    const m=new Matrix4(),p=new Vector3(),v=[],f=[];
    for(const obj of group.children){
      if(!['wood','ochre','stone'].includes(obj.name))continue;
      const g=obj.geometry,a=g.attributes.position;
      for(let i=0;i<obj.count;i++){
        const offset=v.length/3;
        obj.getMatrixAt(i,m);
        for(let k=0;k<a.count;k++){
          p.fromBufferAttribute(a,k).applyMatrix4(m);
          v.push(p.x-ox,p.y,p.z-oz);
        }
        for(const idx of g.index.array)f.push(idx+offset);
      }
    }
    if(!v.length)return;
    world=new R.World({x:0,y:0,z:0});
    world.createCollider(R.ColliderDesc.trimesh(Float32Array.from(v),Uint32Array.from(f)));
    world.step();
  }
  function hit(a,b){
    if(!world)return false;
    const at={x:a.x-ox,y:a.y,z:a.z-oz},vel={x:b.x-a.x,y:b.y-a.y,z:b.z-a.z};
    if(!vel.x&&!vel.y&&!vel.z)return !!world.intersectionWithShape(at,q,probe);
    return !!world.castShape(at,q,vel,probe,.002,1,true);
  }
  return {plant,reset,hit};
}
