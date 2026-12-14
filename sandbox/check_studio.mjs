// Exercise the same metric designs used by the viewer, one room at a time.
// The test needs only committed files. Regenerate its evidence using --report.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
import { programs, sizes, types } from './studio/catalog.js';
import { walkable } from './studio/design.js';
import { showcases, study } from './studio/plan.js';

const file = name => new URL('../reports/' + name + '.json', import.meta.url);
function read(name) {
  const data = readFileSync(file(name));
  return [JSON.parse(data), createHash('sha256').update(data).digest('hex')];
}
const [layouts, layoutHash] = read('interior_layouts');
const [uses, useHash] = read('interior_uses');
const [inventory] = read('rooms');
const [models] = read('interior_models');
const { bhs, west, bcc } = uses.heroes;
assert.deepEqual([bhs,west,bcc], [10,17412,17339]);
assert.deepEqual(layouts.types, types);
assert.deepEqual(layouts.sizes, sizes);
assert.equal(types.length, 30);
assert.equal(inventory.buildings, 17412);
assert.equal(layouts.layout.length, inventory.buildings);
assert.equal(uses.kinds.length, inventory.buildings);
for (const key of ['bhs','west','bcc']) {
  const id = uses.heroes[key];
  assert.equal(uses.kinds[id-1],key);
  assert.deepEqual(layouts.layout[id-1].map(r=>types[r[0]]),programs[key].split(' '));
}

const colors = /^#[0-9a-f]{6}$/i;
const shapes = new Set(['box','ball','cyl','rod','sign']);
const finishes = new Set(['plain','wood','cloth','metal','glass','glow','tile','water',
  'leaf','floor','ceiling','wall']);
const floors = new Set(['wood','tile','carpet','court','concrete']);
const activities = new Set(['stand','talk','reach','walk','wave','carry','read','type','sit']);
const spacing = .1, radius = .16;
const count = { rooms:0, parts:0, props:0, actors:0, signs:0, lights:0, blocks:0,
  moves:0, boundaryRejections:0, byKind:{}, byAction:{} };
const increment = (obj,key) => {obj[key]=(obj[key]||0)+1;};
const roomFor = (kind,id) => study(kind,id,id===west,uses.names[id] || 'Building '+id);
let smallestSet = Infinity, largestSet = 0, largestInset = 0;

// The coordinate interval below is the room's inside face. Allow mounting
// hardware to bite into it by at most 2 cm, including splayed leg ends.
// The gym has four oblique 110 mm hangers per design. Their centerlines
// terminate at the underside of the 140 mm ceiling slab. The sloping cap's
// highest point therefore lies inside that slab, up to one radius deep.
function auditPart(s,o) {
  const [x,y,z] = o.p;
  if (!Number.isFinite(x+y+z+o.r+o.w+o.h+o.d) || Math.min(o.w,o.h,o.d)<=0 ||
      !shapes.has(o.type) || !finishes.has(o.mat) || !colors.test(o.color))
    throw Error('Invalid primitive '+JSON.stringify(o));
  let rx=o.w/2, ry=o.h/2, rz=o.d/2;
  if (o.type==='rod') {
    const [a,b] = o.ends, dx=b[0]-a[0],dy=b[1]-a[1],dz=b[2]-a[2];
    if (!Number.isFinite(dx+dy+dz) ||
        Math.abs(dx*dx+dy*dy+dz*dz-o.h*o.h)>1e-7 ||
        Math.abs(x-(a[0]+b[0])/2)+Math.abs(y-(a[1]+b[1])/2)+Math.abs(z-(a[2]+b[2])/2)>1e-7)
      throw Error('Invalid rod endpoints');
    const extent = dv=>Math.abs(dv)/2+o.w/2*Math.sqrt(Math.max(0,1-(dv/o.h)**2));
    rx=extent(dx); ry=extent(dy); rz=extent(dz);
  } else if (o.r && o.type!=='cyl') {
    const c=Math.abs(Math.cos(o.r)),t=Math.abs(Math.sin(o.r));
    if (o.type==='ball') {
      rx=.5*Math.sqrt((c*o.w)**2+(t*o.d)**2);
      rz=.5*Math.sqrt((t*o.w)**2+(c*o.d)**2);
    } else {
      rx=(c*o.w+t*o.d)/2; rz=(t*o.w+c*o.d)/2;
    }
  }
  const extra=Math.max(Math.abs(x)+rx-s.w/2,Math.abs(z)+rz-s.d/2,ry-y,y+ry-s.h);
  if (o.mat==='wall') {
    if (extra>.120001 || o.type!=='box' || Math.abs(o.h-s.h)>1e-6)
      throw Error('Wall outside nominal assembly');
  } else if (o.mat==='floor' || o.mat==='ceiling') {
    const plane=o.mat==='floor'?y+ry:y-ry-s.h;
    if (extra>.150001||Math.abs(plane)>1e-6||o.w!==s.w||o.d!==s.d)
      throw Error('Floor or ceiling mismatch');
  } else {
    const hanger = s.kind==='gym' && o.type==='rod' && o.mat==='metal' &&
      o.w===.11 && o.ends[1][1]===s.h && o.ends[0][1]<s.h;
    if (hanger) {
      // Do not exempt projections through walls or through the top of the slab.
      assert(Math.abs(x)+rx<=s.w/2 && Math.abs(z)+rz<=s.d/2 && y>=ry);
      assert(y+ry<=s.h+o.w/2 && y+ry<s.h+.14);
    } else if (extra>.020001) throw Error('Outside room by '+extra+' m '+JSON.stringify(o));
    largestInset = Math.max(largestInset,extra);
  }
}

// Sample short trajectories from the entrance using 5 cm steps. Two different
// directions must each succeed for 30 cm, including all intermediate points.
function motion(s) {
  const [x,z,yaw,,eye] = s.camera;
  assert(s.camera.length===5 && s.camera.every(Number.isFinite) && eye>1 && eye<s.h-.1);
  assert(walkable(s,x,z,radius));
  assert(!walkable(s,-s.w/2,z,radius) && !walkable(s,s.w/2,z,radius));
  assert(!walkable(s,x,-s.d/2,radius) && !walkable(s,x,s.d/2,radius));
  count.boundaryRejections+=4;
  let complete=0;
  for (const angle of [0,1,-1,2,.5,-.5,1.5,-1.5]) {
    const a=yaw+angle*Math.PI/2,dx=-.05*Math.sin(a),dz=-.05*Math.cos(a);
    let step=1;
    for (;step<=6;step++) if (!walkable(s,x+step*dx,z+step*dz,radius)) break;
    if (step===7 && ++complete===2) {
      count.moves+=12;
      return;
    }
  }
  throw Error('Insufficient room for two entrance paths');
}

function audit(s) {
  const [width,depth,height] = sizes[s.kind];
  assert(s.w===width && s.d===depth && s.h===height && floors.has(s.floor) && colors.test(s.wall));
  assert(s.blocks.length && s.actors.length && s.actors.length<=6);
  for(const b of s.blocks) {
    assert(b.length===5 && b.every(Number.isFinite) && b[2]>0 && b[3]>0);
    assert(!walkable(s,b[0],b[1],radius));
  }
  const parts = new Uint32Array(s.actors.length);
  let props=0, signs=0, lights=0, walls=0, floor=0, ceiling=0;
  for (const o of s.items) {
    auditPart(s,o);
    if (!Number.isInteger(o.actor)||o.actor < -1||o.actor>=parts.length)
      throw Error('Invalid character assignment');
    if (o.actor>=0) parts[o.actor]++;
    if (o.mat==='floor') floor++;
    if (o.mat==='ceiling') ceiling++;
    if (o.mat==='wall') walls++;
    if (o.mat==='glow' && o.p[1]>s.h-.15 && o.h<.08) lights++;
    if (o.type==='sign') {
      assert(o.text.trim().length>0 && colors.test(o.fg) && o.fg!==o.color);
      signs++;
    }
    // study appends floor and walls after furnishing. Count independent
    // furniture and prop pieces, excluding people, envelope and room labels.
    if (!floor && o.actor===-1 && o.type!=='sign') props++;
  }
  assert(floor===1 && ceiling===1 && walls===4);
  assert(lights>0 && signs>0 && props>=24);
  for(const [i,actor] of s.actors.entries()) {
    assert(activities.has(actor.action) && parts[i]>=20);
    assert(actor.p.length===3 && actor.p.every(Number.isFinite));
    increment(count.byAction,actor.action);
  }
  motion(s);
  // walkable() depends exclusively on w, d, block geometry and local x,z.
  // Cache by exact values so mirrored and alternate layouts are also tested.
  const key=JSON.stringify([s.kind,s.w,s.d,s.camera,s.blocks]);
  if (!variants.has(key)) {
    const test=flood(s,s.seed);
    assert(test.free>0 && test.free===test.reachable,JSON.stringify(test));
    variants.set(key,test);
  }
  smallestSet=Math.min(smallestSet,props);
  largestSet=Math.max(largestSet,props);
  count.rooms++;
  count.parts+=s.items.length;
  count.props+=props;
  count.signs+=signs;
  count.actors+=parts.length;
  count.lights+=lights;
  count.blocks+=s.blocks.length;
  increment(count.byKind,s.kind);
}

// Four-neighbor flood from the exact starting position. Grid spacing is
// smaller than the character's radius. A point across a corner requires a
// cardinal path. This is a sampled accessibility check on each room alone.
function flood(s,id) {
 const step=spacing, [x,z]=s.camera;
 const left=Math.floor((s.w/2+x)/step), back=Math.floor((s.d/2+z)/step);
 const width=left+1+Math.floor((s.w/2-x)/step),depth=back+1+Math.floor((s.d/2-z)/step);
 const cells=new Uint8Array(width*depth);
 let free=0;
 for(let j=0;j<depth;j++)for(let i=0;i<width;i++){
   if(walkable(s,x+(i-left)*step,z+(j-back)*step,radius)){
     cells[j*width+i]=1;free++;
   }
 }
 const queue=new Uint32Array(cells.length);
 let begin=0,end=0;
 function add(i){if(cells[i]===1){cells[i]=2;queue[end++]=i;}}
 add(back*width+left);
 while(begin<end){
   const p=queue[begin++];
   if(p%width)add(p-1);
   if(p%width!==width-1)add(p+1);
   add(p-width);add(p+width);
 }
 return {id,kind:s.kind,free,reachable:end,proportion:+(end/free).toFixed(6)};
}

const samples = {}, variants = new Map();
for (const [index,rooms] of layouts.layout.entries()) {
  const id=index+1;
  assert(rooms.length>0 && programs[uses.kinds[index]]);
  const seen = new Set();
  for (const row of rooms) {
    const [type,,,,scale]=row, kind=types[type];
    assert(row.length===5 && row.every(Number.isFinite) && Number.isInteger(type) && kind);
    assert(!seen.has(type) && scale>0 && scale<=1);
    seen.add(type);
    try {
      audit(roomFor(kind,id));
    } catch(error) {
      console.error('Room validation failed',id,kind);
      throw error;
    }
    if(scale===1)samples[kind]??=id;
  }
}
assert.equal(count.rooms,layouts.total);
assert.deepEqual(count.byKind,layouts.counts);
const connectivity=[];
assert.equal(Object.keys(models).length,37);
function showcase(kind,id) {
  const s=roomFor(kind,id), slug=(id===west?'west-':'')+kind;
  const m=models[slug];
  assert(m && m.id===id && m.kind===kind && m.title===s.title && m.w===s.w && m.d===s.d && m.h===s.h);
  assert.deepEqual(m.camera,s.camera);
  assert.deepEqual(m.collision,s.blocks);
  assert.equal(m.solids,s.items.length);
  assert.equal(m.actors,s.actors.length);
  assert.equal(m.signs,s.items.filter(o=>o.type==='sign').length);
  connectivity.push(flood(s,id));
}
for(const kind of types) {
  const id=showcases[kind]??samples[kind];
  assert(layouts.layout[id-1].some(r=>types[r[0]]===kind));
  showcase(kind,id);
}
for(const kind of programs.bhs.split(' ')) showcase(kind,west);
assert.equal(connectivity.length,37);
const disconnected=connectivity.filter(r=>r.reachable!==r.free || r.free===0);
assert.deepEqual(disconnected,[], 'An occupied study has disconnected walkable grid points');
const result={
  inputs:{layoutHash,useHash,glbHash:inventory.sha256},
  buildings:layouts.layout.length, ...count,
  minimumPropParts:smallestSet, maximumPropParts:largestSet, maxMountDepthM:+largestInset.toFixed(6),
  localRadiusM:radius, localStepM:.05, stepsPerRoute:6, routesPerRoom:2,
  distinctNavigationLayouts:variants.size,
  allLayoutCells:[...variants.values()].reduce((n,v)=>n+v.free,0),
  allReachableCells:[...variants.values()].reduce((n,v)=>n+v.reachable,0),
  showcaseGridM:spacing, showcaseCells:connectivity.reduce((n,v)=>n+v.free,0), connectivity,
};
if (process.argv.includes('--report')) writeFileSync(file('interior_walk'), JSON.stringify(result,null,2)+'\n');
else assert.deepEqual(result,read('interior_walk')[0]);
console.log('Verified',result.buildings,'furnished buildings,',count.rooms,'rooms,',count.moves,
  'movement steps and',result.showcaseCells,'reachable samples in',connectivity.length,'showcases');
