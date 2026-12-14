// The interactive variation recesses the water and cuts out the entire slab
// inside the coping. Units are local metres, including vertical dimensions.
import {MathUtils as TM} from 'three';
export const X=8.4,Z=11.43,surface=.062,depth=2.15,bed=surface-depth;
const ladders=[-5.25,5.25], chrome='#aac7ce', navy='#124965';

export function buildBasin(record) {
  // Mutate only this independently constructed visitor instance, never the
  // shared studies, exported GLB or thumbnails.
  const {items,w,d}=record;
  for(let i=items.length-1;i>=0;i--) {
    const o=items[i];
    if(o.mat==='floor'||o.mat==='water'||(o.p[1]===.066&&o.color==='#157b95'))items.splice(i,1);
  }
  for(const side of [-1,1]){
    record.box(side*(w/2+X)/2,-.075,0,w/2-X,.15,2*Z,'#ffffff',0,'floor');
    record.box(0,-.075,side*(d/2+Z)/2,w,.15,d/2-Z,'#ffffff',0,'floor');
    record.box(side*(X+.06),(bed-.15)/2,0,.12,-bed-.15,2*Z,'#ffffff',0,'basin');
    record.box(0,(bed-.15)/2,side*(Z+.06),2*X+.24,-bed-.15,.12,'#ffffff',0,'basin');
  }
  record.box(0,bed-.06,0,2*X,.12,2*Z,'#ffffff',0,'basin');
  for(const x of ladders) {
    for(const side of [-1,1]) {
      const u=x+side*.36;
      record.cyl(u,-.54,11.17,.035,2.46,chrome,'ladder');
      record.cyl(u,.345,11.83,.035,.69,chrome,'ladder');
      record.cyl(u,.027,11.83,.081,.054,navy,'metal');
      for(let i=0;i<12;i++){
        const a=Math.PI*i/12, b=Math.PI*(i+1)/12;
        record.rod(u,.69+.33*Math.sin(a),11.50-.33*Math.cos(a),
                   u,.69+.33*Math.sin(b),11.50-.33*Math.cos(b),.035,chrome,'ladder');
      }
      for(let k=0;k<2;k++)record.rod(u,-.26-k*1.34,11.17,u,-.26-k*1.34,Z,.026,chrome,'ladder');
    }
    for(let i=0;i<6;i++){
      record.box(x,-.16-i*.3,11.17,.70,.045,.16,chrome,0,'metal');
      record.box(x,-.132-i*.3,11.17,.61,.015,.119,navy,0,'tile');
    }
    // Props carry the same dimensions in collision and in visual batches.
    record.sign(x,1.15,14.396,1.72,.38,'SWIM  ·  LADDER',navy,'#ffffff',Math.PI);
  }
}

export function swimmingArea({local,global,solids,floor,pos,r}){
  const wet=(a,b)=>Math.abs(a)<=X && Math.abs(b)<=Z;
  const world=(a,b)=>{const [x,z]=global(a,b);return {x,z};};
  const start=world(ladders[0],9.65),exit=world(ladders[0],12.28);
  const sample=(x,z)=>wet(...local(x,z))
    ?{surface:floor+surface,y:floor+surface,depth,bed:floor+bed,kind:'pool',pool:true}:null;
  const atEdge=(x,z)=>{
    const [a,b]=local(x,z);
    return Math.min(X-Math.abs(a),Z-Math.abs(b))<.63 ||
      (b>Z-1&&ladders.some(u=>Math.abs(a-u)<.64));
  };
  const allows=(x,z,y=pos.y)=>{
    const [a,b]=local(x,z),[ox,oz]=local(pos.x,pos.z);
    // A short surface probe also catches lane floats when the eyes are
    // above the water. Swimmers can cross below dividers after submerging.
    const body=h=>Math.min(surface+.05,h-floor);
    return wet(a,b) && solids.swim(a,body(y),b,[ox,body(pos.y),oz]);
  };
  function enters(x,z) {
    const [a,b]=local(x,z);
    if(Math.abs(a)>X+.42||Math.abs(b)>Z+.42)return null;
    const u=TM.clamp(a,-X+.29,X-.29);
    const v=TM.clamp(b,-Z+.29,Z-.29);
    const rung=b>Z-1&&ladders.find(l=>Math.abs(a-l)<.22);
    if(rung)return world(rung,Z-.75);
    if(!solids.swim(u,surface+.05,v))return null;
    // Avoid stepping through starting blocks and the outside ladder rails.
    if(!solids.walk(TM.clamp(a,-X-.38,X+.38),b<-Z?-Z-.38:b>Z?Z+.38:b)
      && !wet(a,b))return null;
    return world(u,v);
  }
  function landing(x,z){
    const [a,b]=local(x,z);
    // At the surface only the outer two lanes can reach the long sides.
    // Stay within the current lane on the way to the deck. In the far end
    // leave space for the projecting starting block on the centre line.
    const center=(Math.min(7,Math.max(0,Math.floor((a+X)/2.10)))-3.5)*2.10;
    const ladder=ladders.includes(center);
    const offset=a<center?-.63:.63;
    const sides=[[center,ladder?12.28:Z+.59],
      [center+offset,-Z-.46],[center-offset,-Z-.46]];
    if(Math.abs(center)>7)sides.push([Math.sign(center)*(X+.59),b]);
    sides.sort((p,q)=>Math.hypot(p[0]-a,p[1]-b)-Math.hypot(q[0]-a,q[1]-b));
    for(const [u,v] of sides) {
      const end=Math.abs(v)>Z;
      for(const delta of [0,.18,-.18,.36,-.36,.54,-.54,.72,-.72]){
        const dx=end?u+delta:u,dz=end?v:v+delta;
        if(solids.walk(dx,dz))return world(dx,dz);
      }
    }
    return exit;
  }
  return {sample,allows,start,exit,enters,landing,atEdge,heading:-r};
}
