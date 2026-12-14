// Collision positions are eye points in Three's local metric map frame.
// The world is static. Use Rapier's continuous shape casts (the whole swept
// volume, independent of browser frame rate), not discrete overlap frames.
// 32 m tiles retain every crossing triangle, including overhanging roofs.
// Keep only nearby BVHs in WASM. Tile-local coordinates preserve precision.
import * as T from 'three';
import R from '@dimforge/rapier3d-compat';
import { treePrototype } from './forest.js';
import { habitatModel, habitatJitter as jitter } from './habitat.js';

const size=32, bin=x=>Math.floor(x/size), key=(x,z)=>x*65536+z;
const zero={x:0,y:0,z:0}, identity={...zero,w:1};
const width=2**20;
let initialized;

function category(group,material){
  if (group==='water' || material==='Pool water tone') return null;
  if (group==='terrain'||group==='west_ground') return /cut earth/i.test(material)?'edge':'terrain';
  if (/Bridge|Trail girder|Iron rail/i.test(material)) return 'bridge';
  if (/Fence|court screen|Tennis net/i.test(material)) return 'fence';
  if (/Vehicle | enamel|Tire rubber|Wheel hub/.test(material) && group!=='furniture') return 'car';
  if (group==='trees'||/^Bark$| green$/i.test(material) && group==='bcc_site') return 'tree';
  if (group==='rocks'||/Stone cover/.test(material)) return 'rock';
  if (['buildings','landmarks','infill','bcc_shell','clarendon','west'].includes(group)) return 'building';
  if (group==='furniture'||group==='streetscape'||/milepost/.test(material)) return 'pole';
  if (['paving','clarendon_roads','corridors'].includes(group) || /^Crossing|Plaza concrete|Parking surface|Tennis (blue|green)|Court blue/.test(material)) return 'pavement';
  if (group==='grove') return null;
  return 'structure';
}

// Solid envelope shared by all LODs at a tree site. Each vertical band
// encloses the radial span of every triangle crossing that band. The rings
// circumscribe (rather than inscribe) each radius. This preserves the
// narrowing at the foot and prevents the trunk disappearing on LOD swaps.
function canopy(source,type){
  const y=[-.09,.055,.11,.15,.19,.23,.27,.32,.38,.45,.55,.7,.8,.9,1.002];
  const r=y.map(t=>t<.45?.073:0);
  for(const geo of [source,treePrototype(T,type,false),treePrototype(T,type,true)]){
    const p=geo.attributes.position, faces=geo.index.array;
    for(let n=0;n<faces.length;n+=3){
      const a=faces[n],b=faces[n+1],c=faces[n+2];
      const lo=Math.min(p.getY(a),p.getY(b),p.getY(c)),hi=Math.max(p.getY(a),p.getY(b),p.getY(c));
      const radius=Math.max(...[a,b,c].map(j=>Math.hypot(p.getX(j),p.getZ(j))));
      for(let k=1;k<y.length;k++){
        if(hi<y[k-1]||lo>y[k])continue;
        r[k]=Math.max(r[k],radius);
        r[k-1]=Math.max(r[k-1],radius);
      }
    }
    if(geo!==source)geo.dispose();
  }
  const points=[],faces=[],n=10;
  for(let j=0;j<y.length;j++)for(let k=0;k<n;k++){
    const a=2*Math.PI*k/n, radius=r[j]/Math.cos(Math.PI/n);
    points.push(Math.sin(a)*radius,y[j],Math.cos(a)*radius);
    const i=j*n+k,next=j*n+(k+1)%n;
    if(j)faces.push(i-n,next-n,i,next-n,next,i);
    if(j===0 && k>0 && k<n-1)faces.push(0,next,i);
    if(j===y.length-1 && k>0 && k<n-1)faces.push(j*n,i,next);
  }
  return {points,faces};
}

// The companion offsets match habitat.js. Include both versions of the
// primary stone because the detail budget may choose either at an LOD seam.
function stones(cfg,ground,put){
  if(!cfg.habitat)return;
  const raw=atob(cfg.habitat);
  const shapes=[6,7].map(type=>{
    const geo=habitatModel(type);
    return {points:geo.attributes.position.array,faces:geo.index.array};
  });
  const base=ground.terrain||ground;
  function height(x,z){
    const y=base(x,z);
    if(!Number.isFinite(y)||ground.blocked?.(x,z)||ground(x,z)>y+.018)return null;
    return y;
  }
  const i16=p=>(raw.charCodeAt(p)|raw.charCodeAt(p+1)<<8)<<16>>16;
  for(let p=0;p<raw.length;p+=6){
    if(raw.charCodeAt(p+4)!==3)continue;
    const px=i16(p)/2,pz=-i16(p+2)/2,py=height(px,pz);
    if(py===null)continue;
    const id=p/6,extent=raw.charCodeAt(p+5)/10;
    for(let k=0;k<3;k++){
      const part=id*8+k,angle=jitter(id)*2*Math.PI+k*2.39996;
      const delta=k?extent*(.48+.22*jitter(part+107)):0;
      const x=px+delta*Math.cos(angle),z=pz+delta*Math.sin(angle),y=k?height(x,z):py;
      if(y===null||Math.abs(y-py)>.42*delta)continue;
      const scale=extent*(k?.24+.14*jitter(part+5721):1);
      const h=jitter(part+1941);
      const m=new T.Matrix4().makeRotationY(angle)
        .scale(new T.Vector3(scale,scale*(.82+h*.36),scale*(.81+.17*h))).setPosition(x,y,z);
      put('rock',shapes[1],m,x,z,scale*1.3);
      if(!k)put('rock',shapes[0],m,x,z,scale*1.3);
    }
  }
}

function indexGeometry(root,ground,cfg,stats){
  const tiles=new Map(),sources=[];
  function area(x0,z0,x1,z1,face,instance){
    const highX=bin(x1),highZ=bin(z1);
    for(let x=bin(x0);x<=highX;x++)for(let z=bin(z0);z<=highZ;z++){
      const k=key(x,z);
      let list=tiles.get(k);
      if(!list)tiles.set(k,list=[]);
      if(instance)(list.instances??=[]).push(instance);
      else list.push(face);
    }
  }
  function put(kind,geo,m,x,z,radius){
    if(kind==='rock')stats.rockShapes++;
    else stats.trees++;
    area(x-radius,z-radius,x+radius,z+radius,null,{kind,geo,m:m.elements});
  }
  root.updateMatrixWorld(true);
  const unit=new T.Matrix4();
  // The street layer shares reflector paint with car bodies, sign faces
  // with taillights, and dark enamel with poles. Identify triangles next
  // to the separate parked-car glazing groups in that layer.
  const parking=new Map();
  root.traverse(obj=>{
    if(!obj.isMesh||obj.material?.name!=='Vehicle glazing')return;
    if((obj.userData?.group||obj.parent?.userData?.group)!=='streetscape')return;
    const geo=obj.geometry,v=geo.attributes.position,f=geo.index?.array;
    if(!f)return;
    for(let i=0;i+47<f.length;i+=48){
      const pt=new T.Vector3(),vtx=new T.Vector3();
      for(let j=0;j<48;j++)pt.add(vtx.fromBufferAttribute(v,f[i+j]));
      pt.divideScalar(48).applyMatrix4(obj.matrixWorld);
      for(let x=bin(pt.x-2.7);x<=bin(pt.x+2.7);x++)for(let z=bin(pt.z-2.7);z<=bin(pt.z+2.7);z++){
        const k=key(x,z);
        if(!parking.has(k))parking.set(k,[]);
        parking.get(k).push(pt);
      }
    }
  });
  function parked(x,z){
    return parking.get(key(bin(x),bin(z)))?.some(p=>(p.x-x)**2+(p.z-z)**2<2.7**2);
  }
  root.traverse(obj=>{
    if(!obj.isMesh)return;
    let group;
    for(let m=obj;m&&!group;m=m.parent)group=m.userData?.group;
    const mat=obj.material?.name||'';
    if(group==='grove'&&cfg.habitat)return;
    const shared=group==='streetscape' && ['Reflector white','Sign red','Black enamel'].includes(mat);
    const kind=shared?'pole':category(group,mat);
    if(!kind)return;
    const geo=obj.geometry,p=geo.attributes.position;
    if(obj.isInstancedMesh){
      const type=['Broadleaf 1','Broadleaf 2','Broadleaf 3','Needleleaf'].indexOf(mat);
      if(type<0&&mat==='Bark')return;
      const proto=type>=0?canopy(geo,type):{points:p.array,faces:geo.index.array};
      for(let i=0;i<obj.count;i++){
        const m=new T.Matrix4();
        obj.getMatrixAt(i,m);
        m.premultiply(obj.matrixWorld);
        const e=m.elements;
        put(kind,proto,m,e[12],e[14],1.3*Math.max(Math.hypot(e[0],e[2]),Math.hypot(e[8],e[10])));
      }
      return;
    }
    const v=obj.matrixWorld.equals(unit)?p.array:p.clone().applyMatrix4(obj.matrixWorld).array;
    const f=geo.index?.array||Uint32Array.from({length:p.count},(_,i)=>i);
    if(f.length>3*width||sources.length>=4096)throw Error('Collider index capacity exceeded');
    const head=sources.length*width;
    sources.push({v,f,kind});
    if(shared)sources.push({v,f,kind:'car'});
    for(let i=0;i<f.length;i+=3){
      const a=f[i]*3,b=f[i+1]*3,c=f[i+2]*3;
      const x0=Math.min(v[a],v[b],v[c]),x1=Math.max(v[a],v[b],v[c]);
      const z0=Math.min(v[a+2],v[b+2],v[c+2]),z1=Math.max(v[a+2],v[b+2],v[c+2]);
      if(kind==='edge'){
        // Keep vertical skirt triangles for edge guards. The bottom cap is
        // deep below all reachable points and spans thousands of cells.
        const cross=(v[b]-v[a])*(v[c+2]-v[a+2])-(v[b+2]-v[a+2])*(v[c]-v[a]);
        if(cross!==0)continue;
      }
      const car=shared&&parked((x0+x1)/2,(z0+z1)/2);
      area(x0,z0,x1,z1,head+i/3+(car?width:0));
      const label=car?'car':kind;
      stats.triangles[label]=(stats.triangles[label]||0)+1;
    }
  });
  stones(cfg,ground,put);
  stats.tiles=tiles.size;
  return {tiles,sources};
}

// Fixed terrain and pavement are also tested by swimmers, except that the
// original thin DEM top under a water polygon is replaced by the swim bed.
const solids=0x20004, floor=0x10004, allGroups=0x40003, withoutFloor=0x40002;
// A trimesh defines a surface. A spawn point deep inside a closed body
// may miss every face even with an overlap query. Index upward ray tests
// by 4 m subcell and count oriented crossings to reject these starts.
// Count all materials together, since e.g. car roofs and tires use
// different materials, and building courtyards need signed winding.
function enclosure(){
  const bins=Array.from({length:64},()=>[]);
  function index(v,f,kind){
    if(kind==='edge'||kind==='terrain')return;
    for(let i=0;i<f.length;i+=3){
      const a=f[i]*3,b=f[i+1]*3,c=f[i+2]*3;
      const x=v[a],z=v[a+2],ux=v[b]-x,uz=v[b+2]-z,vx=v[c]-x,vz=v[c+2]-z;
      const cross=uz*vx-ux*vz;
      if(Math.abs(cross)<1e-10)continue;
      const x0=Math.max(0,Math.floor(Math.min(x,v[b],v[c])/4));
      const z0=Math.max(0,Math.floor(Math.min(z,v[b+2],v[c+2])/4));
      const x1=Math.min(7,Math.floor(Math.max(x,v[b],v[c])/4));
      const z1=Math.min(7,Math.floor(Math.max(z,v[b+2],v[c+2])/4));
      if(x0>x1||z0>z1)continue;
      const y=v[a+1];
      const face={kind,x,y,z,ux,uz,vx,vz,cross,uy:v[b+1]-y,vy:v[c+1]-y};
      for(let i=x0;i<=x1;i++)for(let j=z0;j<=z1;j++)bins[i+8*j].push(face);
    }
  }
  function contains(p){
    if(p.x<0||p.x>=size||p.z<0||p.z>=size)return null;
    let winding=0,kind=null,height=Infinity;
    for(const f of bins[Math.floor(p.x/4)+8*Math.floor(p.z/4)]){
      // Micrometre perturbation avoids counting both triangles of a seam.
      const x=p.x-f.x+.00000187,z=p.z-f.z+.00000371;
      const u=(z*f.vx-x*f.vz)/f.cross,v=(f.uz*x-f.ux*z)/f.cross;
      if(u<0||v<0||u+v>1)continue;
      const y=f.y+u*f.uy+v*f.vy;
      if(y<=p.y)continue;
      winding+=Math.sign(f.cross);
      if(f.cross>0&&y<height){height=y;kind=f.kind;}
    }
    return winding>0?kind:null;
  }
  return {index,contains};
}

function makeTile(cell,src,ox,oz){
  const world=new R.World(zero),buffers=new Map();
  function buffer(kind){
    let buf=buffers.get(kind);
    if(!buf)buffers.set(kind,buf={v:[],f:[]});
    return buf;
  }
  for(const id of cell){
    const {kind,v,f}=src[id>>>20],i=(id%width)*3;
    const {v:out,f:index}=buffer(kind);
    const at=out.length/3;
    if(kind==='edge'){
      // Map the actual outer skirt, including detached campus and any
      // holes, into full-height guards. No rectangular city approximation.
      const a=f[i]*3,b=f[i+1]*3,c=f[i+2]*3;
      const j=v[a]===v[b]&&v[a+2]===v[b+2]?c:b;
      if(v[a]===v[j]&&v[a+2]===v[j+2])continue;
      // Each quad is represented by two triangles. Emit the wall once.
      const low=Math.min(v[a+1],v[b+1],v[c+1]);
      if((v[a+1]===low)+(v[b+1]===low)+(v[c+1]===low)>1)continue;
      for(const h of [-150,4000])out.push(v[a]-ox,h,v[a+2]-oz,v[j]-ox,h,v[j+2]-oz);
      index.push(at,at+1,at+2,at+2,at+1,at+3);
    }else{
      for(let k=i;k<i+3;k++){
        const a=f[k]*3;
        out.push(v[a]-ox,v[a+1],v[a+2]-oz);
      }
      index.push(at,at+1,at+2);
    }
  }
  for(const {kind,geo:{points,faces},m} of cell.instances||[]){
    const {v,f}=buffer(kind),at=v.length/3;
    for(let i=0;i<points.length;i+=3){
      const x=points[i],y=points[i+1],z=points[i+2];
      v.push(m[0]*x+m[4]*y+m[8]*z+m[12]-ox,
        m[1]*x+m[5]*y+m[9]*z+m[13],
        m[2]*x+m[6]*y+m[10]*z+m[14]-oz);
    }
    for(const i of faces)f.push(at+i);
  }
  const kinds=new Map(),shell=enclosure();
  for(const [kind,{v,f}] of buffers){
    if(!f.length)continue;
    shell.index(v,f,kind);
    const desc=R.ColliderDesc.trimesh(Float32Array.from(v),Uint32Array.from(f))
      .setCollisionGroups(kind==='terrain'?floor:solids);
    const collider=world.createCollider(desc);
    kinds.set(collider.handle,kind);
  }
  world.step();
  return {world,kinds,ox,oz,contains:shell.contains};
}

function body(mode,p,yaw,ground,margin,next){
  switch(mode){
    case 'car':{
      // Fit pitch and roll to four suspension samples. The driver looks
      // along local -Z. Roll is about the fore-aft axis after pitching.
      const c=Math.cos(yaw),s=Math.sin(yaw);
      function slope(x,z){
        const a=ground(p.x+x,p.z+z),b=ground(p.x-x,p.z-z);
        return Number.isFinite(a)&&Number.isFinite(b)?
          Math.min(.35,Math.max(-.35,(a-b)/(2*Math.hypot(x,z)))):0;
      }
      const forward=new T.Vector3(s,slope(1.8*s,-1.8*c),-c).normalize();
      const right=new T.Vector3(c,slope(.8*c,.8*s),s);
      const up=new T.Vector3().crossVectors(right,forward).normalize();
      right.crossVectors(forward,up).normalize();
      // Raised road paint and seams in the triangulated terrain stand
      // above the center plane at some wheels. Let the suspension take up
      // a bounded amount of compression while preserving full body height.
      // Limit travel to avoid following a cliff or abrupt embankment.
      let lift=0;
      for(const at of [p,next]){
        for(const wheel of [-1,0,1])for(const axle of [-1,1]){
          const x=wheel*.87*right.x+axle*2.18*forward.x;
          const z=wheel*.87*right.z+axle*2.18*forward.z;
          const h=ground(at.x+x,at.z+z);
          const plane=at.y-1.32+wheel*.87*right.y+axle*2.18*forward.y;
          if(Number.isFinite(h))lift=Math.max(lift,h-plane-.045);
        }
      }
      const q=new T.Quaternion().setFromRotationMatrix(new T.Matrix4().makeBasis(right,up,forward.negate()));
      return {shape:new R.RoundCuboid(.8,.58,2.08,.12+margin),q,dy:-.47+Math.min(lift,.22),r:2.65};
    }
    case 'walk':return {shape:new R.Capsule(.555,.30),q:identity,dy:-.675,r:.31};
    case 'fly':return {shape:new R.Ball(.34),q:identity,dy:0,r:.35};
    case 'swim':return {shape:new R.Ball(.3),q:identity,dy:0,r:.31};
    default:throw Error('Unknown movement mode '+mode);
  }
}

export async function createPhysics(root,ground,cfg={}){
  await (initialized??=R.init());
  const stats={engine:'Rapier '+R.version(),triangles:{},tiles:0,trees:0,rockShapes:0,
    loaded:0,resident:0,casts:0,overlaps:0,contacts:0};
  const {tiles,sources}=indexGeometry(root,ground,cfg,stats);
  const active=new Map();
  function tile(x,z){
    const k=key(x,z);
    let t=active.get(k);
    if(!t){
      const cell=tiles.get(k);
      if(!cell)return null;
      if(active.size>=16){
        const first=active.keys().next().value;
        active.get(first).world.free();
        active.delete(first);
      }
      t=makeTile(cell,sources,x*size,z*size);
      stats.loaded++;
    }else active.delete(k);
    active.set(k,t);
    stats.resident=active.size;
    return t;
  }
  function cast(a,b,mode,yaw,margin){
    const velocity={x:b.x-a.x,y:b.y-a.y,z:b.z-a.z};
    const moving=!!(velocity.x||velocity.y||velocity.z);
    const {shape,q,dy,r}=body(mode,a,yaw,ground,margin,b);
    const groups=mode==='swim'?withoutFloor:allGroups;
    const base=(ground.terrain||ground)(a.x,a.z);
    if(Number.isFinite(base)&&mode!=='swim'&&a.y<base)return {kind:'terrain',toi:0,normal:zero};
    const x1=bin(Math.max(a.x,b.x)+r),z1=bin(Math.max(a.z,b.z)+r);
    let best=null;
    for(let x=bin(Math.min(a.x,b.x)-r);x<=x1;x++)
      for(let z=bin(Math.min(a.z,b.z)-r);z<=z1;z++){
        const t=tile(x,z);
        if(!t)continue;
        const pos={x:a.x-t.ox,y:a.y+dy,z:a.z-t.oz};
        // A tangential sweep beginning exactly in the face plane can
        // return no time of impact. Always guard an overlapping origin.
        stats.overlaps++;
        const coll=t.world.intersectionWithShape(pos,q,shape,undefined,groups);
        if(coll)return {kind:t.kinds.get(coll.handle),toi:0,normal:zero};
        const inside=t.contains(pos);
        if(inside)return {kind:inside,toi:0,normal:zero};
        if(moving){
          stats.casts++;
          const hit=t.world.castShape(pos,q,velocity,shape,.002,best?.toi??1,true,undefined,groups);
          if(hit && (!best||hit.time_of_impact<best.toi))
            best={kind:t.kinds.get(hit.collider.handle),toi:hit.time_of_impact,normal:hit.normal1};
        }
      }
    return best;
  }
  function sweep(a,b,mode,yaw=0,toYaw=yaw){
    const dx=b.x-a.x,dy=b.y-a.y,dz=b.z-a.z;
    if(!Number.isFinite(dx+dy+dz+yaw+toYaw))throw Error('Invalid collision motion');
    const turn=mode==='car'?Math.atan2(Math.sin(toYaw-yaw),Math.cos(toYaw-yaw)):0;
    // Rapier sweeps a fixed orientation. Bound rotation by subdividing the
    // shortest yaw arc and adding the maximum chord deviation to each cast.
    const steps=Math.max(1,Math.ceil(Math.abs(turn)/.035),Math.ceil(Math.hypot(dx,dz)/12));
    const margin=2.5*Math.abs(turn)/(2*steps);
    let start=a;
    for(let i=0;i<steps;i++){
      const u=(i+1)/steps;
      const end=i+1===steps?b:{x:a.x+u*dx,y:a.y+u*dy,z:a.z+u*dz};
      let hit=cast(start,end,mode,yaw+turn*(i+.5)/steps,margin);
      // A single snapped step must never select the far side of a cliff.
      // Deck heights may legitimately differ from underlying topography.
      if(!hit && (mode==='walk'||mode==='car')){
        const rise=Math.abs(end.y-start.y);
        const limit=mode==='car'?.4:.78;
        if(rise>limit*Math.hypot(end.x-start.x,end.z-start.z)+.12)
          hit={kind:'terrain',toi:0,normal:{x:0,y:1,z:0}};
      }
      if(!hit && !Number.isFinite(ground(end.x,end.z)))hit={kind:'edge',toi:0,normal:zero};
      if(hit){
        stats.contacts++;
        hit.toi=(i+hit.toi)/steps;
        return hit;
      }
      start=end;
    }
    return null;
  }
  function clear(p,mode,yaw=0){
    return !sweep(p,p,mode,yaw);
  }
  function dispose(){
    for(const t of active.values())t.world.free();
    active.clear();tiles.clear();sources.length=stats.resident=0;
  }
  return {sweep,clear,stats,dispose};
}
