// World metres. One index for the outdoor portal trigger and another for
// the additional roofs. Never let a trigger turn into a car or flight bypass.
import {roof6} from './skin6.js';
import {envelope} from './rooms.js';
const cell=x=>Math.floor(x/16), key=(x,z)=>x*65536+z;
function add(grid, x0,z0,x1,z1, site) {
  for(let i=cell(x0);i<=cell(x1);i++)for(let j=cell(z0);j<=cell(z1);j++){
    const k=key(i,j);
    if(!grid.has(k))grid.set(k,[]);
    grid.get(k).push(site);
  }
}
export function portals6(registry){
  const doors=new Map(), hulls=new Map(), extra=[];
  for(const site of registry.buildings){
    const [x,,z]=site.door;
    add(doors,x-4,z-4,x+4,z+4,site);
    if(site.layer!=='visits')continue;
    const roof=roof6(site).roof.flat();
    const s={id:site.id,source:site.key,type:'visits',name:site.id===19367?'Crystal Bridges · North wing':
        'Building '+site.id.toLocaleString('en-US'),roof,low:site.base,
        x0:Infinity,x1:-Infinity,z0:Infinity,z1:-Infinity};
    for(let i=0;i<roof.length;i+=3){
      s.x0=Math.min(s.x0,roof[i]);s.x1=Math.max(s.x1,roof[i]);
      s.z0=Math.min(s.z0,roof[i+2]);s.z1=Math.max(s.z1,roof[i+2]);
    }
    if(!roof.length||!(envelope(s).area>0))throw Error('Missing roof '+s.id);
    add(hulls,s.x0-1,s.z0-1,s.x1+1,s.z1+1,s);
    extra.push(s);
  }
  function addShells(entryIndex){
    for(const s of extra){
      if(entryIndex.list.length+1!==s.id)throw Error('Shifted building inventory '+s.id);
      entryIndex.list.push(s);
    }
    if(entryIndex.list.length!==registry.buildings.length)throw Error('Incomplete building inventory');
  }
  const at=(x,z,r=0)=>hulls.get(key(cell(x),cell(z)))?.find(s=>
    s.shape.inside(x,z) || (r>0&&s.shape.distance(x,z)<r));
  function outside(site,d=1.25){
    return {x:site.door[0]+site.normal[0]*d,z:site.door[2]+site.normal[1]*d};
  }
  function near(x,z,reach=3.5) {
    let best,dist=reach;
    for(const s of doors.get(key(cell(x),cell(z)))||[]){
      const dx=x-s.door[0], dz=z-s.door[2], d=Math.hypot(dx,dz);
      if(d<dist && dx*s.normal[0]+dz*s.normal[1]>0){best=s;dist=d;}
    }
    return best;
  }
  // Signed crossing, checked along the segment including a frame that
  // skips the entire reveal. Keep the visual door width and headroom.
  function crossing(pos,next,mode='walk'){
    if(mode!=='walk')return null;
    const vx=next.x-pos.x,vz=next.z-pos.z;
    let hit=null,tMin=2;
    const n=Math.max(1,Math.ceil(Math.hypot(vx,vz)/2));
    for(let j=0;j<n;j++){
      const k=key(cell(pos.x+vx*j/n),cell(pos.z+vz*j/n));
      for(const s of doors.get(k)||[]){
        const [x,h,z]=s.door,[a,b]=s.normal,dx=pos.x-x,dz=pos.z-z;
        const approach=-(vx*a+vz*b);
        if(approach<1e-8)continue;
        const u=(dx*a+dz*b-(s.trigger??.8))/approach;
        if(u<0||u>1||u>=tMin)continue;
        if(Math.abs((dx+vx*u)*b-(dz+vz*u)*a)>Math.max(.14,s.width*.5-.095))continue;
        const height=pos.y+((next.y??pos.y)-pos.y)*u-h;
        if(!Number.isFinite(height)||height<.45||height>2.92)continue;
        hit=s;tMin=u;
      }
    }
    return hit;
  }
  return {addShells,extra,at,blocked:(x,z,r)=>!!at(x,z,r),outside,crossing,near};
}

// A straight swept capsule can clear a corner that the separately resolved
// walk axes graze. Leave half a substep on both sides of the longer starts.
// The short landing itself has a separate full Rapier sweep in the caller.
export function approachClear6(site,d,free,ground){
  if(d<=1.25)return true;
  const [a,b]=site.normal,[x,,z]=site.door;
  for(let t=d;t>(site.trigger??.8);t-=.1)for(const offset of [0,-.11,.11]){
    const px=x+a*t-b*offset,pz=z+b*t+a*offset;
    if(!free(px,pz))return false;
    // A high curb can lie below the straight sweep between endpoints.
    // Compare successive walk positions including the split-axis offset.
    if(ground && Math.abs(ground(px,pz)-ground(px-a*.18,pz-b*.18))>.12)return false;
  }
  return true;
}
