// Run with node sandbox/studio/check_solids.mjs. No renderer, GIS caches
// or network are required. Existing model and browser tests remain separate.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import R from '@dimforge/rapier3d-compat';
import {study,showcases} from './plan.js';
import {types} from './catalog.js';
import {roomSolids,safeEntry} from './solids.js';
import {buildBasin,swimmingArea,surface,depth,X,Z} from './basin.js';

await R.init();
const read=name=>JSON.parse(readFileSync(new URL('../../reports/'+name+'.json',import.meta.url)));
const layouts=read('interior_layouts'), uses=read('interior_uses');
const {bcc,west}=uses.heroes;
let rooms=0,moves=0,colliders=0;
const variants=new Set();

function checkRoom(kind,id) {
  const s=study(kind,id,id===west,uses.names[id]);
  const key=JSON.stringify([kind,s.camera,s.blocks]);
  if(variants.has(key))return;
  variants.add(key);
  if(kind==='pool')buildBasin(s);
  const solids=roomSolids(s);
  try {
    assert.equal(solids.count,s.items.length);
    const [x,z]=safeEntry(s,solids);
    assert(solids.walk(x,z));
    let directions=0;
    for(let j=0;j<8;j++) {
      const dx=Math.sin(Math.PI*j/4)*.30,dz=Math.cos(Math.PI*j/4)*.30;
      if(solids.walk(x+dx,z+dz,[x,z])) {directions++;moves++;}
    }
    assert(directions>=2,kind+' entry blocked');
    for(const sign of [-1,1]) {
      // A cast going farther than the whole room must hit a wall even
      // where its final position is already in free space on the far side.
      assert(!solids.swim(sign*(s.w+1),s.camera[4],z,[x,s.camera[4],z]));
      assert(!solids.swim(x,s.camera[4],sign*(s.d+1),[x,s.camera[4],z]));
    }
    assert(!solids.swim(x,s.h+2,z,[x,s.camera[4],z]));
    assert(!solids.swim(x,-3,z,[x,s.camera[4],z]));
    if(kind==='pool')checkPool(s,solids);
    rooms++;colliders+=solids.count;
  } finally {
    solids.dispose();
  }
}

function checkPool(s,solids){
  const [,cx,cz,r,scale]=layouts.layout[bcc-1].find(([i])=>types[i]==='pool');
  const co=Math.cos(r),sn=Math.sin(r),floor=21.32;
  const global=(x,z)=>[cx+scale*(x*co+z*sn),cz+scale*(z*co-x*sn)];
  const local=(x,z)=>[((x-cx)*co-(z-cz)*sn)/scale,((x-cx)*sn+(z-cz)*co)/scale];
  const pos={};
  const pool=swimmingArea({local,global,solids,floor,pos,r});
  assert.equal(s.items.filter(o=>o.mat==='floor').length,4);
  assert.equal(s.items.filter(o=>o.mat==='basin').length,5);
  const top=floor+surface;
  assert.equal(pool.sample(pool.start.x,pool.start.z).depth,depth);
  assert.equal(pool.sample(pool.exit.x,pool.exit.z),null);
  const set=(x,z,y)=>{[pos.x,pos.z]=global(x,z);pos.y=y;};
  for(let lane=0;lane<8;lane++){
    const x=(lane-3.5)*2.10;
    set(x,10,top+.18);
    assert(pool.allows(...global(x,-11),pos.y));
    assert(!pool.allows(...global(x,-Z-.02),pos.y));
    assert(pool.allows(...global(x,10),top-depth+.33));
    assert(!pool.allows(...global(x,10),top-depth-.50));
    if(lane<7)assert(!pool.allows(...global(x+2.10,10),pos.y));
    set(x,10,top-.77);
    assert(pool.allows(...global(7.35,10),pos.y));
    assert(pool.allows(...global(-7.35,10),pos.y));
    assert(!pool.allows(...global(X-.06,10),pos.y));
    assert(!pool.allows(...global(-X+.06,10),pos.y));
  }
  for(const sign of [-1,1]){
    const x=sign*5.25;
    const step=pool.enters(...global(x,11.8));
    assert(step&&pool.sample(step.x,step.z));
    const final=pool.landing(step.x,step.z);
    assert(pool.atEdge(step.x,step.z));
    assert(solids.walk(...local(final.x,final.z)));
    assert(!pool.sample(final.x,final.z));
    set(x,10,top-.66);
    assert(!pool.allows(...global(x+.36,11.17),pos.y));
    assert(pool.enters(...global(sign*(X+.36),1)));
    for(let i=0;i<20;i++){
      const deck=pool.landing(...global(sign*(X-.25),i-9.5));
      assert(solids.walk(...local(deck.x,deck.z)));
    }
  }
}

for(const kind of types) {
  const id=showcases[kind]||1+layouts.layout.findIndex(group=>group.some(([i])=>types[i]===kind));
  checkRoom(kind,id);
}
for(const kind of types.slice(0,7))checkRoom(kind,west);
// Include mirror options and desk placements in compact homes.
for(const kind of ['living','bedroom','loft','micro','kitchen']){
  let n=0;
  for(const [index,group] of layouts.layout.entries()){
    if(!group.some(([i])=>types[i]===kind))continue;
    checkRoom(kind,index+1);
    if(++n===40)break;
  }
}
assert.equal(rooms,read('interior_walk').distinctNavigationLayouts);
console.log('ROOM PHYSICS PASS',rooms,'layouts,',colliders,'colliders,',moves,'clear entrance sweeps, 8 lanes, 2 ladders');
