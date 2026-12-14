// Compact intermediate description shared by the visitor, GLB and Blender.
import {sizes} from './catalog.js';
const colors=['#20625e','#855234','#385977','#ac5133','#3d7566','#67527c','#8d453e','#3f6e86'];
export function design(kind,seed=1,west=false,name='Bentonville'){
 const [w,d,h,title]=sizes[kind];
 const items=[],blocks=[],actors=[];
 let n=seed*2654435761>>>0, origin=[0,0,0,0], actor=-1;
 function point(x,y,z){
   const [a,b,c,r]=origin,co=Math.cos(r),sn=Math.sin(r);
   return [a+x*co+z*sn,b+y,c+z*co-x*sn];
 }
 function shape(type,x,y,z,w,h,d,color,r,mat,text,fg){
   const p=point(x,y,z);
   if(![...p,w,h,d,r].every(Number.isFinite)||Math.min(w,h,d)<=0||!/^#[a-f\d]{6}$/i.test(color))
     throw Error(JSON.stringify({kind,type,p,w,h,d,color,r,mat}));
   items.push({type,p,w,h,d,color,r:r+origin[3],mat,text,fg,actor});
 }
 const s={items,blocks,actors,w,d,h,kind,west,seed,name,title,wall:'#eeeae2',floor:'wood',
   accent:colors[seed%colors.length],
   rand(){n=(Math.imul(n,1664525)+1013904223)>>>0;return n/4294967296;},
   view(x,z,yaw=0,pitch=-.10,eye=1.57){s.camera=[x,z,yaw,pitch,eye];},
   box(x,y,z,w,h,d,c,r=0,m='plain'){shape('box',x,y,z,w,h,d,c,r,m);},
   ball(x,y,z,w,h,d,c,r=0,m='plain'){shape('ball',x,y,z,w,h,d,c,r,m);},
   cyl(x,y,z,r,h,c,m='plain'){shape('cyl',x,y,z,r*2,h,r*2,c,0,m);},
   rod(x,y,z,a,b,c,r,col,m='plain'){
     shape('rod',(a+x)/2,(y+b)/2,(z+c)/2,r*2,Math.hypot(x-a,y-b,z-c),r*2,col,0,m);
     items[items.length-1].ends=[point(x,y,z),point(a,b,c)];
   },
   sign(x,y,z,w,h,text,bg,fg='#ffffff',r=0){shape('sign',x,y,z,w,h,.022,bg,r,'plain',text,fg);},
   block(x,z,w,d,r=0){
     const [a,,b]=point(x,0,z);
     if(![a,b,w,d,r].every(Number.isFinite)||Math.min(w,d)<=0)throw Error('Invalid collision box');
     blocks.push([a,b,w,d,r+origin[3]]);
   },
   group(x,y,z,r,fn){const prev=origin;origin=[...point(x,y,z),r+origin[3]];fn();origin=prev;},
   pivot(key,x,y,z){
     return {key,p:point(x,y,z),yaw:origin[3],start:items.length};
   },
   rig(joint){for(let i=joint.start;i<items.length;i++)items[i].joint=joint;},
   actor(action,fn){const prev=actor;actor=actors.length;actors.push({action,p:origin.slice(0,3)});fn();actor=prev;}
 };
 s.view(0,d*.36,0,-.11,Math.min(1.68,h-.35));
 return s;
}
export function walkable(s,x,z,r=.16){
 if(Math.abs(x)>s.w/2-r||Math.abs(z)>s.d/2-r)return false;
 for(const [a,b,w,d,yaw] of s.blocks){
   const u=x-a,v=z-b,c=Math.cos(yaw),t=Math.sin(yaw);
   if(Math.abs(u*c-v*t)<w/2+r && Math.abs(v*c+u*t)<d/2+r)return false;
 }
 return true;
}
