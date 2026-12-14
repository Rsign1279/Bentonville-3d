// Hydrology uses exactly the upward triangles rendered in the GLB and the
// mapped stream ribbons. Depth and the habitat are display assumptions.
import {bedContacts} from './bed_contact.js';
import * as T from 'three';
import { waterArt, ecosystem } from './limnology.js';

const STEP=24, key=(i,j)=>i*65536+j;
const clamp=(x,a,b)=>Math.min(b,Math.max(a,x));
function cells(x0,z0,x1,z1,run){
 for(let i=Math.floor(x0/STEP);i<=Math.floor(x1/STEP);i++)
 for(let j=Math.floor(z0/STEP);j<=Math.floor(z1/STEP);j++)run(key(i,j));
}
function put(list,k,value){
 if(!list.has(k))list.set(k,[]);
 list.get(k).push(value);
}
function d2(x,z,{a,b}){
 const dx=b.x-a.x,dz=b.z-a.z,u=x-a.x,v=z-a.z;
 const t=clamp((dx*u+dz*v)/(dx*dx+dz*dz),0,1);
 return (u-dx*t)**2+(v-dz*t)**2;
}
function riverIndex(root,ground) {
 const map=new Map(),banks=new Map(),edges=new Map(),triangles=[];
 const stats={lake:0,seasonal:0,creek:0,pool:0,squareMetres:0};
 root.traverse(mesh=>{
   if(!mesh.isMesh||mesh.isInstancedMesh)return;
   const mat=mesh.material,name=mat.name;
   if(name==='Water bank'){mat.visible=false;return;}
   const seasonal=name==='Intermittent basin',pool=name==='Pool water tone';
   if(!seasonal&&!pool&&!name.startsWith('Water tone'))return;
   const kind=pool?'pool':seasonal?'seasonal':/creek/i.test(name)?'creek':'lake';
   mat.visible=false;
   const g=mesh.geometry,p=g.attributes.position,verts=new Map();
   function v(i){
     const id=g.index?g.index.getX(i):i;
     if(!verts.has(id)){
       const a=new T.Vector3().fromBufferAttribute(p,id).applyMatrix4(mesh.matrixWorld);
       a.id=a.x+','+a.z;verts.set(id,a);
     }
     return verts.get(id);
   }
   function edge(a,b){
     const id=a.id<b.id?a.id+'#'+b.id:b.id+'#'+a.id;
     if(edges.has(id))edges.delete(id);else edges.set(id,{a,b,kind});
   }
   for(let i=0;i<(g.index?.count??p.count);i+=3){
     const a=v(i),b=v(i+1),c=v(i+2);
     const bx=b.x-a.x,bz=b.z-a.z,cx=c.x-a.x,cz=c.z-a.z;
     const det=bz*cx-bx*cz;
     if(det<=0)continue;
     edge(a,b);edge(b,c);edge(c,a);
     const tri={a,b,c,bx,bz,cx,cz,det,kind};
     triangles.push(tri);
     stats[kind]++;
     stats.squareMetres+=det/2;
     cells(Math.min(a.x,b.x,c.x),Math.min(a.z,b.z,c.z),
       Math.max(a.x,b.x,c.x),Math.max(a.z,b.z,c.z),k=>put(map,k,tri));
   }
 });
 for(const e of edges.values()){
   const {a,b}=e;
   cells(Math.min(a.x,b.x)-12,Math.min(a.z,b.z)-12,
     Math.max(a.x,b.x)+12,Math.max(a.z,b.z)+12,k=>put(banks,k,e));
 }
 function depthAt(x,z,kind){
   if(kind==='pool')return 1.92;
   const nearby=banks.get(key(Math.floor(x/STEP),Math.floor(z/STEP)));
   let dist=144;
   if(nearby)for(const edge of nearby)dist=Math.min(dist,d2(x,z,edge));
   const h=Math.sqrt(dist);
   const max=kind==='creek'?1.87:kind==='seasonal'?1.36:3.84;
   const variation=.07*Math.cos(z*.82)+.115*Math.sin(x*.66+z*.15)+.09*Math.sin(z*.3-x*.71);
   return .90+Math.min(h*.426,max-.9)+Math.min(1,h*.37)*variation;
 }
 // A separate search for each point tolerates short segments along a
 // concave bank. Polygon holes remain dry. A deck has priority by default.
 function sample(x,z,underDeck=false){
   const list=map.get(key(Math.floor(x/STEP),Math.floor(z/STEP)));
   if(!list||(!underDeck&&ground.dry?.(x,z)!=null))return null;
   for(const {a,b,c,bx,bz,cx,cz,det,kind} of list){
     const dx=x-a.x,dz=z-a.z,u=dz*cx-dx*cz,v=dx*bz-dz*bx;
     if(u<0||v<0||u+v>det)continue;
     const y=a.y+((b.y-a.y)*u+(c.y-a.y)*v)/det;
     const depth=depthAt(x,z,kind);
     return {surface:y,y,depth,bed:y-depth,kind,pool:kind==='pool',seasonal:kind==='seasonal'};
   }
   return null;
 }
 function near(x,z,r){
   const result=new Set();
   cells(x-r,z-r,x+r,z+r,k=>{const t=map.get(k);if(t)for(const f of t)result.add(f);});
   return result;
 }
 function visible(x,z,r){
   let any=false;
   cells(x-r,z-r,x+r,z+r,k=>{if(map.has(k))any=true;});
   return any;
 }
 const destinations=[];
 function destination(x,z,name){
   const s=sample(x,z);
   if(s)destinations.push({x,z,name,heading:s.pool?Math.atan2(2,49.74):0,...s});
 }
 destination(-312,1421,'Lake Bentonville');
 destination(-2088,-819,'Jackson Lake');
 destination(3003,1331,'East pond');
 // Midway between the fourth and fifth separators of the mapped
 // Memorial Park pool. The largest face centroid intersects a lane float.
 // The GLB lanes run 2 m east for 49.74 m north (see scripts/places.py).
 destination(2557.90,-1060.60,'Memorial Park pool');
 {
   const kind='creek';
   let best=null;
   for(const {a,b,c,det,kind:k} of triangles){
     if(k!==kind)continue;
     const x=(a.x+b.x+c.x)/3,z=(a.z+b.z+c.z)/3,s=sample(x,z);
     if(s?.kind!==k)continue;
     const score=s.depth+Math.min(.2,det*.001);
     if(!best||score>best.score)best={x,z,score};
   }
   if(best)destination(best.x,best.z,'Creek');
 }
 return {sample,destinations,near,visible,edges,depthAt,triangles,stats};
}

// The survey terrain is retained for queries. One moving 8-bit shoreline
// mask cuts the visible terrain away locally, including slopes and islands.
// Its pixel is 6.25 cm, with the survey edge itself used for the side walls.
function shoreMask(root) {
 const size=1536,span={value:96},pixels=new Uint8Array(size*size);
 const texture=new T.DataTexture(pixels,size,size,T.RedFormat);
 texture.needsUpdate=true;
 const shift=new T.Vector2(1e7,1e7);
 const checked=new Set();
 root.traverse(m=>{
   if(!m.isMesh || checked.has(m.material))return;
   if(!m.material.name.startsWith('Ortho '))return;
   const mat=m.material;checked.add(mat);
   const old=mat.onBeforeCompile,program=mat.customProgramCacheKey();
   mat.customProgramCacheKey=()=>program+'-shore';
   mat.onBeforeCompile=(shader,renderer)=>{
     old.call(mat,shader,renderer);
     shader.uniforms.shoreMask={value:texture};
     shader.uniforms.shoreOrigin={value:shift};
     shader.uniforms.shoreSpan=span;
     shader.vertexShader='varying vec2 shoreXZ;\n'+shader.vertexShader.replace('#include <project_vertex>',
       'shoreXZ=(modelMatrix*vec4(transformed,1.)).xz;\n#include <project_vertex>');
     shader.fragmentShader='varying vec2 shoreXZ; uniform vec2 shoreOrigin; uniform float shoreSpan; uniform sampler2D shoreMask;\n'+
       shader.fragmentShader.replace('#include <clipping_planes_fragment>',`
         #include <clipping_planes_fragment>
         vec2 atShore=(shoreXZ-shoreOrigin)/shoreSpan;
         if (all(greaterThanEqual(atShore,vec2(0.))) && all(lessThan(atShore,vec2(1.))) &&
             texture2D(shoreMask,atShore).r>.5) discard;`);
   };
 });
 function raster(x,z,faces,width=96){
   span.value=width;
   const density=size/width;
   shift.set(x-width/2,z-width/2);
   pixels.fill(0);
   // Scan-convert with horizontal spans. Inflate by one pixel to cover the
   // water-side rim of the terrain on oblique shoreline views.
   for(const {a,b,c} of faces){
     let [t,m,h]=[a,b,c].sort((a,b)=>a.z-b.z);
     const at=q=>(q.z-shift.y)*density;
     const lo=Math.max(0,Math.ceil(at(t)-.5)),hi=Math.min(size-1,Math.floor(at(h)-.5));
     for(let row=lo;row<=hi;row++){
       const w=shift.y+(row+.5)/density;
       const [f,g]=w<m.z?[t,m]:[m,h];
       const line=(a,b)=>(a.x-shift.x+(w-a.z)*(b.x-a.x)/(b.z-a.z||1))*density;
       const a1=line(t,h),a2=line(f,g),k=size*row;
       const i0=clamp(Math.floor(Math.min(a1,a2)),0,size);
       const i1=clamp(Math.ceil(Math.max(a1,a2)),0,size);
       if(i1>i0)pixels.fill(255,k+i0,k+i1);
     }
   }
   texture.needsUpdate=true;
 }
 return {raster,reset:()=>shift.set(1e7,1e7)};
}

function meshData(v,depth,pool){
 const g=new T.BufferGeometry();
 g.setAttribute('position',new T.Float32BufferAttribute(v,3));
 g.setAttribute('waterDepth',new T.Float32BufferAttribute(depth,1));
 g.setAttribute('chlorine',new T.Float32BufferAttribute(pool,1));
 return g;
}
function makeBed(index,faces,x,z){
 const v=[],depth=[],pool=[];
 function write(p,kind,d){
   v.push(p.x,p.y-d,p.z);depth.push(d);pool.push(kind==='pool'?1:0);
 }
 function len(a,b){return (a.x-b.x)**2+(a.z-b.z)**2;}
 function tri(a,b,c,kind){
   const q=len(a,b),r=len(b,c),s=len(c,a);
   if(Math.min(a.x,b.x,c.x)>x+49||Math.max(a.x,b.x,c.x)<x-49||
      Math.min(a.z,b.z,c.z)>z+49||Math.max(a.z,b.z,c.z)<z-49)return;
   if(Math.max(q,r,s)>5.76){
     if(r>q&&r>=s)[a,b,c]=[b,c,a];
     else if(s>q&&s>=r)[a,b,c]=[c,a,b];
     const mid={x:(a.x+b.x)*.5,z:(a.z+b.z)*.5,y:(a.y+b.y)*.5};
     tri(a,mid,c,kind);tri(mid,b,c,kind);return;
   }
   for(const p of [a,b,c])write(p,kind,index.depthAt(p.x,p.z,kind));
 }
 for(const {a,b,c,kind} of faces)tri(a,b,c,kind);
 for(const {a,b,kind} of index.edges.values()){
   if(Math.max(a.x,b.x)<x-50||Math.min(a.x,b.x)>x+50||
      Math.max(a.z,b.z)<z-50||Math.min(a.z,b.z)>z+50)continue;
   const d=kind==='pool'?1.92:.9;
   write(a,kind,0);write(a,kind,d);write(b,kind,d);
   write(a,kind,0);write(b,kind,d);write(b,kind,0);
 }
 return meshData(v,depth,pool);
}
export function aquatic(root,scene,ground){
 const props=bedContacts();
 const index=riverIndex(root,ground);
 const {sample,depthAt,destinations,stats}=index;
 const shore=shoreMask(root);
 const v=[],depth=[],pool=[];
 for(const {a,b,c,kind} of index.triangles)for(const p of [a,b,c]){
   v.push(p.x,p.y,p.z);depth.push(depthAt(p.x,p.z,kind));pool.push(kind==='pool'?1:0);
 }
 const art=waterArt(scene,meshData(v,depth,pool));
 const life=ecosystem(scene,sample,art.uniforms);
 let lx=Infinity,lz=Infinity,last=0,was=false,aerial=false;
 function active(p){
   return p.y-ground(p.x,p.z)<27 && index.visible(p.x,p.z,38);
 }
 function update(pos,t,night,hdr=false){
   art.uniforms.hdr.value=hdr;
   const near=active(pos);
   // At a distance the 32 m terrain grid can protrude above the narrow
   // museum ponds. Reuse the same mask, at 25 cm per pixel, for the ravine.
   const aboveMuseum=!near&&(pos.x-1048)**2+(pos.z+2088)**2<640**2;
   if(aboveMuseum!==aerial){
     aerial=aboveMuseum;
     if(aerial)shore.raster(1048,-2088,index.near(1048,-2088,193),384);
     else shore.reset();
   }
   if(near){
     if((pos.x-lx)**2+(pos.z-lz)**2>10**2){
       lx=Math.round(pos.x);lz=Math.round(pos.z);
       const faces=index.near(lx,lz,49);
       shore.raster(lx,lz,faces);
       art.bed.geometry.dispose();
       art.bed.geometry=makeBed(index,faces,lx,lz);
       life.plant(lx,lz);
       props.plant(scene.getObjectByName('Underwater habitat'),lx,lz);
     }
   }else if(was){
     if(!aerial)shore.reset();
     props.reset();lx=lz=Infinity;
   }
   const at=near?sample(pos.x,pos.z,true):null;
   art.update(near,t,night,at?at.surface-pos.y:-5);
   life.update(near,t);
   last=t;was=near;
 }
 function refresh(pos,t){
   return was && t-last>=50 && !globalThis.document?.hidden &&
     !globalThis.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
 }
 return {sample,destinations,stats,update,refresh,obstructed:props.hit};
}
