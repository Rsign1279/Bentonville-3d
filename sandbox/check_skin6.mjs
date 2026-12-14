// Geometry pressure sweep against the shipping GLB, not substitute primitives.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {buildGround} from './ground.js';
import {clipRoads6} from './pressure6.js';
import {collision6,roof6,skin6,skinTile6,doorOffset} from './skin6.js';

globalThis.self=globalThis;
globalThis.createImageBitmap=async()=>({width:1,height:1});
const read=name=>readFileSync(new URL('../'+name,import.meta.url));
const report=name=>JSON.parse(read('reports/'+name+'.json'));
async function glb(file) {
  const b=read('realtime/'+file+'.glb');
  return (await new GLTFLoader().parseAsync(b.buffer.slice(b.byteOffset,b.byteOffset+b.length),'')).scene;
}
const registry=report('volume6'), sites=registry.buildings;
assert.equal(sites.length,19367);
const root=await glb('Bentonville');
clipRoads6(root,{volume6:registry,trim6:report('trim6')});
const ground=buildGround(root);
for (const key of Object.keys(report('campuses').sites)) {
  const art=await glb('campuses/'+key);
  art.traverse(o=>o.userData.group='campus');
  root.add(art);
}
root.updateMatrixWorld(true);

function doorDepths() {
  // Intersect frontal sight lines with the real shell and permanent applied
  // detail independently of the generated skin. Check centre and both stiles.
  const grid=new Map(), unit=3, key=(x,z)=>x*65536+z;
  const probes=sites.map(s=>{
    const [x,y,z]=s.door, [nx,nz]=s.normal, u=Math.floor(x/unit),v=Math.floor(z/unit);
    const p={id:s.id,x,y,z,rays:[],depth:0};
    for (const t of [0,.39,-.39]) for (const ht of [.33,1,1.68]) {
      const a=t*s.width;
      const start=new T.Vector3(x+nx*1.27+nz*a,y+Math.min(ht,s.doorTop-y-.18),z+nz*1.27-nx*a);
      p.rays.push(new T.Ray(start,new T.Vector3(-nx,0,-nz)));
    }
    for (let i=u-1;i<=u+1;i++) for (let j=v-1;j<=v+1;j++) {
      const k=key(i,j);
      if (!grid.has(k)) grid.set(k,[]);
      grid.get(k).push(p);
    }
    return p;
  });
  const a=new T.Vector3(),b=new T.Vector3(),c=new T.Vector3(),hit=new T.Vector3();
  root.traverse(o=>{
    if (!o.isMesh || o.isInstancedMesh) return;
    const layer=o.userData.group||o.parent.userData.group;
    if (!['buildings','infill','landmarks','clarendon','west','bcc_shell',
       'campus','bcc','facade_depth','clarendon_trim','west_details','places'].includes(layer)) return;
    const g=o.geometry,idx=g.index.array,p=g.attributes.position;
    for (let i=0;i<idx.length;i+=3) {
      a.fromBufferAttribute(p,idx[i]).applyMatrix4(o.matrixWorld);
      b.fromBufferAttribute(p,idx[i+1]).applyMatrix4(o.matrixWorld);
      c.fromBufferAttribute(p,idx[i+2]).applyMatrix4(o.matrixWorld);
      const x0=Math.floor(Math.min(a.x,b.x,c.x)/unit),x1=Math.floor(Math.max(a.x,b.x,c.x)/unit);
      const z0=Math.floor(Math.min(a.z,b.z,c.z)/unit),z1=Math.floor(Math.max(a.z,b.z,c.z)/unit);
      const y0=Math.min(a.y,b.y,c.y), y1=Math.max(a.y,b.y,c.y);
      for (let x=x0;x<=x1;x++) for (let z=z0;z<=z1;z++) {
        const bucket=grid.get(key(x,z));
        if (!bucket) continue;
        for (const r of bucket) {
          const y=r.y;
          if (y+1.7<y0 || y>y1) continue;
          for (const ray of r.rays) {
            if (!ray.intersectTriangle(a,b,c,false,hit)) continue;
            const d=1.27-ray.origin.distanceTo(hit);
            if (d>r.depth) {r.depth=d;r.layer=layer;r.mat=o.material.name;}
          }
        }
      }
    }
  });
  return probes;
}
const depths=doorDepths();
console.log('Front obstruction',JSON.stringify(depths.filter(p=>p.depth>doorOffset(sites[p.id-1])+.058)
  .map(p=>[p.id,+p.depth.toFixed(4),p.layer,p.mat])));

const added=sites.filter(s=>s.layer==='visits');
assert.equal(added.length,1955);
const windows=new Map(),openings=new Map();
const stats={doors:0,hoods:0,windows:0,storefronts:0,windowSites:0,forms:{},
  newWalls:0,minCover:Infinity,maxRelativeArea:0,normalError:0,triangles:0};
const issues=[];
function checkOpening(s,w) {
  const ring=s.rings[0], [x,z]=ring[w.edge], [a,b]=ring[w.edge+1];
  const dx=a-x,dz=b-z,len=Math.hypot(dx,dz);
  const dot=(w.x-x)*w.nx+(w.z-z)*w.nz;
  const along=((w.x-x)*dx+(w.z-z)*dz)/len;
  const top=t=>s.edgeY[w.edge]+t/len*(s.edgeY[w.edge+1]-s.edgeY[w.edge]);
  const cap=Math.min(top(along-w.w/2),top(along+w.w/2));
  assert(Math.abs(dot)<.001 && along>=w.w*.5+.1 && len-along>=w.w*.5+.1);
  assert(w.h>=(w.small?.23:.69999) && w.w>=(w.small?.45:.6) && w.y+w.h*.5<=cap-.19 && w.y-w.h*.5>=w.floor+.34);
  assert(Math.hypot(w.x-s.door[0],w.z-s.door[2])>=w.w*.5+s.width*.5+.4 ||
    w.y-w.h*.5>=s.door[1]+2.68);
  assert(Math.abs(w.nx-dz/len)+Math.abs(w.nz+dx/len)<1e-6);
  windows.set(s.id,(windows.get(s.id)||0)+1);
  stats.windows++;
  if (w.store) stats.storefronts++;
}
const compact=skinTile6(added,ground,{lod:1,compact:true,inspect:checkOpening});
const missed=added.filter(s=>!windows.has(s.id)).map(s=>s.id);
console.log('Compact new windows',stats.windows,windows.size,'missing',missed);
assert(!missed.length && !depths.some(p=>p.depth>doorOffset(sites[p.id-1])+.058));
const compactWindows=stats.windows;
windows.clear();
stats.windows=stats.storefronts=0;

function checkRoof(s,collect) {
  const shape=roof6(s);
  let area=0,peak=-Infinity;
  for (let i=0;i<shape.roof.length;i++) {
    const p=shape.roof[i], [a,y,b,c,h,d,e,j,f]=p, base=shape.base[i];
    const cross=(d-b)*(e-a)-(c-a)*(f-b);
    assert(cross>0,'Inverted roof '+s.id);
    assert.deepEqual(base,[a,Math.fround(s.base),b,e,Math.fround(s.base),f,c,Math.fround(s.base),d]);
    assert(Math.min(h,j,y)>=shape.eave-.0001);
    area+=cross*.5;
    peak=Math.max(peak,y,h,j);
  }
  assert(Math.abs(peak-s.top)<.0002 && s.top>=shape.eave);
  const relative=Math.abs(area-s.area)/s.area;
  stats.maxRelativeArea=Math.max(relative,stats.maxRelativeArea);
  assert(relative<.002,'Footprint drift '+s.id);
  if (!collect) return;
  stats.forms[s.roof]=(stats.forms[s.roof]||0)+1;
  for (const [x,y,z,a,h,b] of shape.walls) {
    stats.newWalls++;
    const n=Math.ceil(Math.hypot(a-x,b-z));
    for (let j=0;j<=n;j++) {
      const g=ground.terrain(x+(a-x)*j/n,z+(b-z)*j/n);
      assert(g!==null && y>s.base && h>s.base);
      stats.minCover=Math.min(stats.minCover,g-s.base);
      if(g-s.base<-.001) issues.push(['floating',s.id,g-s.base]);
    }
  }
}
function manifold(list) {
  const g=collision6(list), count=g.attributes.position.count;
  const f=g.index.array, pending=new Set(), used=new Set();
  for (let i=0;i<f.length;i++) {
    const a=f[i], b=f[i%3===2?i-2:i+1],key=a*count+b;
    assert(a!==b && a<count && !used.has(key));
    used.add(key);
    if (!pending.delete(b*count+a)) pending.add(key);
  }
  assert.equal(pending.size,0);
  return f.length/3;
}
stats.collisionTriangles=manifold(sites);
for (const s of added) checkRoof(s,true);
for (const roof of ['flat','gable','hip','shed']) {
  const list=added.map(s=>({...s,roof,eave:roof==='flat'?s.top:s.top-1}));
  for (const s of list) checkRoof(s,false);
  manifold(list);
}

function checkDoor(s,{w,h,hood,depth}) {
  stats.doors++;
  if (hood) stats.hoods++;
  const [x,y,z]=s.door, [nx,nz]=s.normal, ring=s.rings[0];
  const [a,b]=ring[s.edge],[c,d]=ring[s.edge+1];
  const len=Math.hypot(c-a,d-b);
  assert(Math.abs((x-a)*nx+(z-b)*nz)<.001);
  assert(Math.abs(nx-(d-b)/len)+Math.abs(nz+(c-a)/len)<.001);
  assert(Math.hypot(x-a,z-b)>w/2 && Math.hypot(x-c,z-d)>w/2);
  assert(h>=1.2 && h<=2.3 && w>=.9 && w<=1.8);
  assert(hood ? s.source.startsWith('microsoft') : h+y+.13<s.doorTop);
  assert(depth+.061>depths[s.id-1].depth);
  openings.set(s.id,h);
}
function inspectGeometry(g) {
  g.traverse(o=>{
    if (!o.isMesh) return;
    const {position:p,normal:n,color:c,uv}=o.geometry.attributes, f=o.geometry.index.array;
    assert(p.count===n.count && p.count===c.count);
    if (o.material.map) assert(uv.count===p.count && o.material.normalMap);
    stats.triangles+=f.length/3;
    for(let i=0;i<p.count;i++) {
      const len=n.getX(i)**2+n.getY(i)**2+n.getZ(i)**2;
      stats.normalError=Math.max(stats.normalError,Math.abs(1-len));
      if (!(Math.abs(1-len)<.00001)) throw Error('Invalid normal '+o.name+' '+i);
    }
    const pos=p.array;
    for (let i=0;i<f.length;i+=3) {
      const a=f[i]*3,b=f[i+1]*3,d=f[i+2]*3;
      const dx=pos[b]-pos[a],dy=pos[b+1]-pos[a+1],dz=pos[b+2]-pos[a+2];
      const ex=pos[d]-pos[a],ey=pos[d+1]-pos[a+1],ez=pos[d+2]-pos[a+2];
      const dot=(dy*ez-dz*ey)*n.array[a]+(dz*ex-dx*ez)*n.array[a+1]+(dx*ey-dy*ex)*n.array[a+2];
      if (!(dot>0)) throw Error('Inverted or collapsed '+o.name+' '+i);
    }
  });
}
inspectGeometry(compact);
for(let i=0;i<sites.length;i+=128){
  const tile=skinTile6(sites.slice(i,i+128),ground,{lod:2,inspect:checkOpening,inspectDoor:checkDoor});
  inspectGeometry(tile);
}
stats.windowSites=windows.size;
stats.compactWindows=compactWindows;
stats.minOpening=Math.min(...openings.values());
stats.lowDoors=[...openings.values()].filter(h=>h<1.9).length;
console.log('Skin sweep',stats,'issues',issues.slice(0,20));
console.log('Window gaps',sites.filter(s=>s.roof!=='custom' && s.id!==8574 && !windows.has(s.id)).map(s=>s.id).slice(0,80));
assert.equal(stats.doors,sites.length);
assert.equal(issues.length,0);
const ordinary=sites.filter(s=>s.roof!=='custom' && s.id!==8574);
assert.equal(ordinary.length,19276);
assert(ordinary.every(s=>windows.has(s.id)));
assert.equal(stats.minCover>0,true);
assert.equal(stats.collisionTriangles,88200);
assert.equal(stats.compactWindows,63161);
assert.equal(stats.hoods,102);
assert.equal(stats.lowDoors,5);

// Exercise streaming transitions, world-space hinges, visible apertures and
// the on-foot movement interval at the actual grades on varied streets.
const world=new T.Scene(), skin=skin6(world,registry,ground);
const testIds=[1,10,16,307,8574,16086,17339,17397,17412,17424,17449,17971,19367];
let animationChecks=0,maxVisible=0;
for (const id of testIds) {
  const s=sites[id-1], [x,y,z]=s.door,[nx,nz]=s.normal;
  for (const q of [0,1,2,3]) {
    let initial;
    for (const d of [3.4,2.08,1.25,3.4]) {
      const u=x+d*nx,v=z+d*nz, pos={x:u,y:y+1.6,z:v};
      skin.update(pos,q);
      assert(!skin.update(pos,q),'Rest should not stream');
      world.updateMatrixWorld(true);
      let hinge,visible=0;
      world.traverseVisible(o=>{
        if(o.name==='Entrance leaf' && o.userData.id===id) hinge=o;
        if (o.isMesh) visible++;
      });
      maxVisible=Math.max(maxVisible,visible);
      assert(hinge,'Missing hinge '+id);
      const angle=hinge.rotation.y;
      initial??=angle;
      if (d===3.4) assert.equal(angle,initial);
      if (d===2.08) assert(initial-angle>.69 && initial-angle<.9);
      if (d===1.25) {
        assert(Math.abs(initial-angle-1.57)<.0001);
        const ray=new T.Raycaster(new T.Vector3(u,y+openings.get(id)*.5,v),new T.Vector3(-nx,0,-nz),0,1.35);
        const hit=ray.intersectObject(skin.root).find(h=>h.object.visible);
        assert.equal(hit?.object.name,'Entrance recess','Blocked reveal '+id);
        assert(Math.abs(hit.distance-(d-doorOffset(s)-.061))<.002);
        animationChecks++;
      }
    }
  }
}
skin.dispose();
assert.equal(world.children.length,0);
console.log('SKIN PASS',{animationChecks,maxVisible});
