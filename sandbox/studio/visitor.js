import * as T from 'three';
import {makeRoom} from '../rooms.js';
import {study} from './plan.js';
import {walkable} from './design.js';
import {craft} from './craft.js';
import {types} from './catalog.js';

// World-space motion and collision. Draw in local metres to keep fine trim
// precise, to avoid ghosting through the exterior and to cull the whole city.
export function furnished(s,ground,pos,cfg,num,mobile) {
 const shell=makeRoom(s,ground);
 const [kind,x,z,r,scale]=cfg.interiors.layout[s.id-1][num];
 const type=types[kind];
 const record=study(type,s.id,s.type==='west',cfg.use.names[s.id]||s.name);
 const [u,v,yaw,pitch,eye]=record.camera;
 const c=Math.cos(r),q=Math.sin(r);
 const local=(a,b)=>[((a-x)*c-(b-z)*q)/scale,((a-x)*q+(b-z)*c)/scale];
 const start=[x+scale*(u*c+v*q),z+scale*(v*c-u*q)];
 const allows=(a,b)=>walkable(record,...local(a,b));
 if(!allows(...start)||!shell.inside(...start))throw Error('Invalid room entry '+s.id);
 const scene=new T.Scene(),lens=new T.PerspectiveCamera(58,1.6,.038,105);
 const asset=craft(record,{detail:!mobile});
 scene.add(asset.root);
 const motion=matchMedia('(prefers-reduced-motion: reduce)');
 let last=-1;
 function draw(renderer,camera,heading,t,night){
   const [a,b]=local(pos.x,pos.z);
   lens.position.set(a,eye,b);
   const fov=camera.aspect<1?81:record.w<4?74:58;
   if(lens.aspect!==camera.aspect||lens.fov!==fov){
     lens.fov=fov;lens.aspect=camera.aspect;lens.updateProjectionMatrix();
   }
   lens.rotation.set(camera.rotation.x,-heading-r,0,'YXZ');
   asset.illumination(night);
   if(!motion.matches)asset.animate(t);
   renderer.render(scene,lens);last=t;
 }
 return {...shell,start,eye,allows,margin:.152*scale,draw,dispose:asset.dispose,
   refresh:t=>!motion.matches&&!document.hidden&&t-last>(mobile?65:33),
   furnished:true,num,type,scale,heading:-yaw-r,pitch,record};
}
