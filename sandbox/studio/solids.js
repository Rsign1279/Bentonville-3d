// Each furnished room is a small, local Rapier world. Use the same dimensions,
// centres and rod endpoints as craft.js, without allocating bodies for the city.
import R from '@dimforge/rapier3d-compat';
import {Quaternion,Vector3} from 'three';
import {walkable} from './design.js';

export function roomSolids(record) {
  const world=new R.World({x:0,y:0,z:0});
  const up=new Vector3(0,1,0),axis=new Vector3(),q=new Quaternion();
  for(const o of record.items) {
    if(o.mat==='water')continue;
    const [x,y,z]=o.p;
    if(o.ends) {
      const [a,b]=o.ends;
      q.setFromUnitVectors(up,axis.set(b[0]-a[0],b[1]-a[1],b[2]-a[2]).normalize());
    }else q.setFromAxisAngle(up,o.r);
    // The rounded props are conservatively enclosed. Joint motion around
    // resting poses stays inside the additional actor envelopes in blocks.
    const shape=(o.type==='rod'||o.type==='cyl') ? R.ColliderDesc.cylinder(o.h*.5,o.w*.5) :
      o.type==='ball' && o.w===o.h && o.w===o.d ? R.ColliderDesc.ball(o.w*.5) :
      R.ColliderDesc.cuboid(o.w*.5,o.h*.5,o.d*.5);
    world.createCollider(shape.setTranslation(x,y,z).setRotation(q));
  }
  world.step();
  const eye=record.camera[4], radius=.155;
  // Leave a shallow step height above skirting, grout and pool coping.
  const foot=.13, head=eye+.14, center=(foot+head)*.5;
  const person=new R.Capsule((head-foot)*.5-radius,radius);
  const swimmer=new R.Ball(.175);
  const identity={x:0,y:0,z:0,w:1};
  function clear(shape,b,a) {
    if(world.intersectionWithShape(b,identity,shape))return false;
    if(!a)return true;
    const delta={x:b.x-a.x,y:b.y-a.y,z:b.z-a.z};
    if(delta.x*delta.x+delta.y*delta.y+delta.z*delta.z<1e-12)return true;
    return !world.castShape(a,identity,delta,shape,0,1,true);
  }
  function walk(x,z,from){
    return walkable(record,x,z) && clear(person,{x,y:center,z},from&&{x:from[0],y:center,z:from[1]});
  }
  function swim(x,y,z,from) {
    return clear(swimmer,{x,y,z},from&&{x:from[0],y:from[1],z:from[2]});
  }
  return {walk,swim,count:world.colliders.len(),dispose:()=>world.free()};
}

// In the most compact studies a standing capsule may intersect a transom
// or overhang at the previous point-camera position. Select nearby free space.
export function safeEntry(record,solids) {
  const [u,v]=record.camera;
  if(solids.walk(u,v))return [u,v];
  for(let i=1;i<=40;i++)for(let j=0;j<16;j++){
    const a=j*Math.PI/8;
    const x=u+Math.sin(a)*i*.045,z=v-Math.cos(a)*i*.045;
    if(solids.walk(x,z))return [x,z];
  }
  throw Error('Could not place a standing visitor in '+record.kind);
}
