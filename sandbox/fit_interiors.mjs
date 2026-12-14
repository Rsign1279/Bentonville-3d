// Fit full-size, non-overlapping studies inside the projected shell. This
// reserves room-sized patches, without assuming surveyed door locations.
import { readFileSync,writeFileSync } from 'node:fs';
import assert from 'node:assert/strict';
import { sizes,types,profile } from './studio/catalog.js';
const root=f=>new URL('../'+f,import.meta.url);
const uses=JSON.parse(readFileSync(root('reports/interior_uses.json')));
const shells=JSON.parse(readFileSync(root('.tmp/p2/shells.json')));
assert.equal(shells.length,17412);
const round=x=>Math.round(x*1000)/1000;
const counts={};
let small=0;
function fit(s){
 const use=uses.kinds[s.id-1],plan=profile(s.id,use,s.area);
 const [x,z]=s.start;
 const edge=s.boundary.reduce((a,b)=>Math.hypot(b[2]-b[0],b[3]-b[1])>Math.hypot(a[2]-a[0],a[3]-a[1])?b:a);
 const base=Math.round((Math.atan2(edge[1]-edge[3],edge[2]-edge[0])%(Math.PI/2))*1e6)/1e6;
 const c=Math.cos(base),t=Math.sin(base);
 const toLocal=(a,b)=>[(a-x)*c-(b-z)*t,(b-z)*c+(a-x)*t];
 const lines=s.boundary.map(([a,b,u,v])=>[...toLocal(a,b),...toLocal(u,v)]);
 const xs=lines.map(r=>r[0]),zs=lines.map(r=>r[1]);
 const lo=Math.min(...xs),hi=Math.max(...xs),far=Math.min(...zs),near=Math.max(...zs);
 // Separating axes for each projected segment, including courtyard edges.
 const rooms=[],result=[];
 function inside(a,b,w,d){
   if(a-w<lo||a+w>hi||b-d<far||b+d>near)return false;
   for(const [u,v,r,q] of rooms)if(Math.abs(a-u)<w+r&&Math.abs(b-v)<d+q)return false;
   let contained=false;
   for(const [u,v,r,q] of lines){
     if((v>b)!=(q>b) && a<u+(r-u)*(b-v)/(q-v))contained=!contained;
     if(Math.max(u,r)<a-w||Math.min(u,r)>a+w||Math.max(v,q)<b-d||Math.min(v,q)>b+d)continue;
     if(Math.abs((q-v)*(a-u)-(r-u)*(b-v))<=Math.abs(q-v)*w+Math.abs(r-u)*d)return false;
   }
   return contained;
 }
 const primary=['bcc','bhs','west'].includes(use);
 const preferred=plan.slice().sort((a,b)=>sizes[b][0]*sizes[b][1]-sizes[a][0]*sizes[a][1]);
 const seq=primary?preferred:plan;
 const tries=[];
 function grid(){
   if(tries.length)return;
   const nx=primary?42:s.area<400?8:14;
   for(let i=0;i<nx;i++)for(let j=0;j<nx;j++){
     const a=lo+(i+.5)*(hi-lo)/nx,b=far+(j+.5)*(near-far)/nx;
     tries.push([a,b]);
   }
   tries.sort(([a,b],[u,v])=>a*a+b*b-u*u-v*v);
 }
 function place(k,scale=1){
   const [width,depth]=sizes[k];
   if((width*scale+.08)*(depth*scale+.08)>s.area)return false;
   for(let swap=0;swap<2;swap++){
     const w=(swap?depth:width)*.5*scale+.045,d=(swap?width:depth)*.5*scale+.045;
     if(2*w>hi-lo||2*d>near-far)continue;
     const accept=(a,b)=>{
       if(!inside(a,b,w,d))return false;
       rooms.push([a,b,w,d]);
       result.push([types.indexOf(k),round(x+c*a+t*b),round(z+c*b-t*a),+(base+swap*Math.PI/2).toFixed(6),scale]);
       counts[k]=(counts[k]||0)+1;
       return true;
     };
     if(!rooms.length&&accept(0,0))return true;
     for(const [u,v,r,q] of rooms){
       for(const side of [-1,1]){
         for(const back of [0,1,-1])
           if(accept(u+side*(w+r+.055),v+back*(q-d))||accept(u+back*(r-w),v+side*(q+d+.055)))return true;
       }
     }
     grid();
     for(const [a,b] of tries)if(accept(a,b))return true;
   }
   return false;
 }
 for(const k of seq){
   if(!place(k) && !result.length){
     if(primary)throw Error('Unplaced main program '+s.id+' '+k);
     if(use!=='home'&&use!=='generic'&&place(k,.92))continue;
     const smaller={hangar:['workshop','garage','shed'],garage:['shed'],school:['office','work','nook'],cafe:['shop','kitchen'],shop:['work','shed'],workshop:['garage','shed']};
     for(const fallback of [...(smaller[use]||[]),'loft','nook','shed','micro']){
       if(place(fallback))break;
     }
     if(!result.length){
       small++;
       for(let m=95;!result.length&&m>=45;m-=5)place('micro',m/100);
     }
     break;
   }
 }
 if(primary)assert.equal(result.length,plan.length);
 if(!result.length)throw Error('No fit '+s.id);
 result.sort((a,b)=>plan.indexOf(types[a[0]])-plan.indexOf(types[b[0]]));
 return result;
}
const layout=shells.map(fit);
const total=layout.reduce((sum,row)=>sum+row.length,0);
const out={types,sizes,counts,small,total,layout};
const target=root('reports/interior_layouts.json');
const json=JSON.stringify(out)+'\n';
if(process.argv.includes('--check'))assert.equal(readFileSync(target,'utf8'),json);
else writeFileSync(target,json);
console.log(counts,total,small);
for(const [hero,id] of Object.entries(uses.heroes))console.log(hero,id,layout[id-1].map(row=>types[row[0]]).join(','));
