// Headless coverage of actual viewer geometry and contact queries.
import assert from 'node:assert/strict';
import {mkdirSync,readFileSync,writeFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {buildGround} from './ground.js';
import {createPhysics} from './physics.js';
import {verges} from './verges.js';
import {entrances,envelope} from './rooms.js';
import {portals6,approachClear6} from './portals6.js';
import {collision6} from './skin6.js';
import {clipRoads6} from './pressure6.js';
import {installRooms6,visit6} from './rooms6.js';
import R from '@dimforge/rapier3d-compat';
import {aquatic} from './aquatic.js';

const base=f=>new URL('../'+f,import.meta.url), read=f=>readFileSync(base(f));
mkdirSync(base('.tmp/'),{recursive:true});
const report=id=>JSON.parse(read('reports/'+id+'.json'));
globalThis.self=globalThis;
globalThis.createImageBitmap=async()=>({width:1,height:1});
globalThis.ProgressEvent??=class extends Event { constructor(k,o){super(k);Object.assign(this,o);} };
async function glb(name){
  const b=read('realtime/'+name+'.glb');
  return (await new GLTFLoader().parseAsync(b.buffer.slice(b.byteOffset,b.byteOffset+b.length),'')).scene;
}
const registry=report('volume6'), sites=registry.buildings;
const cfg={volume6:registry,treecuts6:report('treecuts6'),trim6:report('trim6'),use:report('interior_uses'),interiors:report('interior_layouts'),
  verges:read('reports/verges.bin').toString('base64'),habitat:read('reports/habitat.bin').toString('base64')};
const root=await glb('Bentonville'), creeks=await glb('Creeks');
creeks.traverse(o=>{if(o.isMesh){o.userData.group='water';o.material.name='Water tone • creek';}});
root.add(creeks);
const trim=clipRoads6(root,cfg),ground=buildGround(root);
const doors=portals6(registry),entry=entrances(root);
doors.addShells(entry);
const has=k=>process.argv.includes('--'+k), start=performance.now();
const speeds=[3.4,9.01,30,90];
const elapsed=()=>Math.round((performance.now()-start)/1000);
const hash=name=>createHash('sha256').update(read(name)).digest('hex');
const inputs={volume:hash('reports/volume6.json'),trim:hash('reports/trim6.json')};
assert.equal(sites.length,19367);
assert.equal(entry.list.length,sites.length);
assert.equal(sites.filter(s=>s.layer==='west').length,1);
assert.equal(sites.filter(s=>s.layer==='visits').length,1955);
assert.equal(new Set(sites.map(s=>s.key)).size,sites.length);
const write=(file,data)=>writeFileSync(base(file),JSON.stringify(data,null,2)+'\n');
const index=s=>s.id-1;
function accumulator(stage){
  const tally={},error={},sitesFailed={};
  function add(k,n=1){tally[k]=(tally[k]||0)+n;}
  function fail(s,k,info){
    if(!error[k])error[k]=[];
    if(!sitesFailed[s.id])sitesFailed[s.id]=[];
    if(!sitesFailed[s.id].includes(k)){
      sitesFailed[s.id].push(k);
      error[k].push([s.id,info]);
      if(error[k].length<=4)console.log(stage,k,s.id,info);
    }
  }
  function progress(n){
    if(n%2000&&n!==sites.length)return;
    console.log(stage,n,'sites after',elapsed(),'s',Object.keys(sitesFailed).length,'failures');
  }
  function output(extra={}){
    const data={inputs,stage,tally,error,...extra};
    write('.tmp/pressure6-'+stage+'.json',data);
    console.log(stage,tally);
    for(const [k,v] of Object.entries(error))console.log(k,v.length,JSON.stringify(v.slice(0,8)));
    return data;
  }
  return {add,fail,progress,output};
}
// Test each assigned room with its own production collision world. Indoor
// car-speed values are capsule displacement stress tests, not car controls.
async function indoor(){
  await R.init();
  installRooms6(cfg,entry.list,registry);
  const a=accumulator('inside');
  const {add,fail}=a,counts={};
  function test(s,num){
    const pos={x:0,z:0};
    const room=visit6(entry.list[index(s)],ground,pos,cfg,num);
    const {solids,record,entryPose,global,local,scale,scaleY}=room;
    const {w,d,h}=record;
    const stair=room.type==='stairs';
    const meta=[num,room.type];
    const issue=(what,detail)=>fail(s,what,[...meta,detail]);
    counts[room.type]=(counts[room.type]||0)+1;
    function place(u,v){
      [pos.x,pos.z]=global(u,v);
      pos.y=room.eyeAt(pos.x,pos.z);
    }
    function allowed(u,v){return room.allows(...global(u,v));}
    // Match the viewer substep bound and its X-before-Z wall sliding.
    function advance(speed,sign=1){
      const f=speed*.05,step=f/Math.ceil(f/(room.margin*.7))/scale;
      const [u,v]=local(pos.x,pos.z);
      const [x,z]=global(u,v+step*sign);
      const dx=x-pos.x,dz=z-pos.z;
      for(let i=0;i<=Math.ceil(d/step)+5;i++){
        let moved=false;
        for(const axis of ['x','z']){
          const x=pos.x+(axis==='x'?dx:0),z=pos.z+(axis==='z'?dz:0);
          if(x===pos.x&&z===pos.z)continue;
          if(room.exitAt(x,z))return 'exit';
          const next=room.adjacentAt(x,z);
          if(next!==undefined)return next;
          if(!room.allows(x,z))continue;
          const y=room.eyeAt(x,z);
          if(!Number.isFinite(y)||y<room.floor||y>=room.floor+h*scaleY)issue('eye',[speed,x,y,z]);
          if(stair&&(Math.abs(pos.y-y)>.171*scaleY||sign*(y-pos.y)>.0001))issue('stair rise',speed);
          pos.x=x;pos.z=z;pos.y=y;moved=true;
          add('steps');
        }
        if(!moved)return 'stuck';
      }
      return 'missed';
    }
    try{
      add('rooms');
      add('colliders',room.colliderCount);
      place(...local(entryPose.x,entryPose.z));
      const [u,v]=local(pos.x,pos.z);
      if(!allowed(u,v)||!room.inside(pos.x,pos.z)||!(scaleY>0))issue('entry',[u,v,scaleY]);
      if(!room.inside(...room.start))issue('start',room.start);
      const item=record.items.find(o=>o.type==='box'&&o.actor===-1&&o.h>.08&&o.p[1]>.2&&o.p[1]<1.55&&
        Math.abs(o.p[0])<w*.5-.2&&Math.abs(o.p[2])<d*.5-.2&&Math.min(o.w,o.d)>.13) ||
        record.items.find(o=>o.type==='box'&&o.actor===-1&&o.p[1]>.13&&o.p[1]<1.65&&
          Math.abs(o.p[0])<w*.5-.11&&Math.abs(o.p[2])<d*.5-.11&&o.mat!=='water'&&o.mat!=='wall');
      const glass=record.items.find(o=>o.mat==='daylight'&&o.p[1]>.3&&o.p[1]<2.3);
      if(stair)add('stairs');
      else{
        if(item)add('roomsWithSolidProp');else issue('missing furniture probe',room.type);
        if(!record.blocks.some(([x,z])=>!solids.walk(x,z)))issue('furniture bounds');
        else add('occupiedBounds');
        if(glass)add('roomsWithPane');
      }
      // Rapier ball cast through the actual item centre. Each segment is
      // a 50 ms displacement. Other obstacles can intercept the cast first.
      function strike(target,label,speed){
        const from=[u,record.camera[4],v],delta=target.map((x,i)=>x-from[i]);
        const length=Math.hypot(...delta),n=Math.max(1,Math.ceil(length*scale/(speed*.05)));
        let prev=from;
        for(let i=1;i<=n;i++){
          const next=from.map((x,k)=>x+delta[k]*i/n);
          add('ballCasts');
          if(!solids.swim(...next,prev)){add(label);return;}
          prev=next;
        }
        issue('penetrated '+label,speed);
      }
      for(const speed of speeds){
        place(u,v);
        const state=advance(speed);
        if(state!=='exit')issue('door exit',[speed,state]);else add('exits');
        place(u,v);
        if(stair){
          if(allowed(.69,0)||allowed(-.69,0)||allowed(0,-v))issue('stair pass-through',speed);
          const link=advance(speed,-1);
          if(link!==num+1||Math.abs((pos.y-room.floor-room.eye)/scaleY-3.06)>.001)
            issue('stair ascent',[speed,link]);
          else add('ascent');
          place(u,-v);
          if(advance(speed)!=='exit'||Math.abs(pos.y-room.floor-room.eye)>.001)issue('stair descent',speed);
          else add('descent');
        }else{
          strike([u,h+.4,v],'ceilingStops',speed);
          strike([w/2+.4,record.camera[4],v],'wallStops',speed);
          strike([0,1.27,d/2+.4],'leafStops',speed);
          if(item)strike(item.p,'propStops',speed);
          if(glass)strike(glass.p,'paneStops',speed);
        }
      }
      if(room.next&&!stair){
        // Test the short path across the landing to the internal door.
        const [x]=room.next;
        place(u,v);
        const n=Math.max(1,Math.ceil(Math.abs(x-u)/.071));
        let clear=true;
        for(let i=1;i<=n;i++){
          const a=u+(x-u)*i/n;
          if(!allowed(a,v)){clear=false;break;}
          place(a,v);
        }
        const link=clear?advance(3.4):'obstructed landing';
        const want=room.level?num-1:(num+1)%cfg.interiors.layout[index(s)].length;
        if(link!==want)issue('room route',[link,want]);else add('links');
      }
    }finally{room.dispose();}
  }
  for(const site of sites){
    const rows=cfg.interiors.layout[index(site)];
    if(!rows?.length)fail(site,'empty');
    for(let num=0;num<rows.length;num++){
      try{test(site,num);}
      catch(e){fail(site,'room exception',[num,e.message]);}
    }
    add('sites');a.progress(site.id);
  }
  return a.output({counts});
}
function endStage(result){
  if(Object.keys(result.error).length||result.nominalWallMisses?.length)process.exitCode=1;
  process.exit();
}
if(has('inside'))endStage(await indoor());

function heights(){
  const a=accumulator('support');
  const {add,fail}=a, partial=[], low=[];
  let minStanding=Infinity,deepest=Infinity,leastGround=-Infinity,datumError=0;
  const shifts=new Map();
  for(const {node,prim,id} of cfg.trim6.heights){
    // The custom museum has independent wall and roof vertex streams
    // and its original planar footing remains at the GLB minimum.
    if(entry.list[id-1].type==='landmarks'||shifts.has(id))continue;
    const map=new Map();
    const p=root.children[node].children[prim].geometry.attributes.position;
    for(let i=0;i<p.count;i++){
      const key=p.getX(i)+','+p.getZ(i);
      map.set(key,Math.min(map.get(key)??Infinity,p.getY(i)));
    }
    shifts.set(id,map);
  }
  for(const s of sites){
    const b=entry.list[index(s)],e=envelope(b);
    let gap=-Infinity,sink=Infinity,high=-Infinity,samples=0,missing=0,buried=0;
    // A few repaired caps have a variable bottom. Interpolate the actual
    // rim endpoints. Otherwise the constant minimum is the footing plane.
    const lifted=shifts.get(s.id);
    const base=(x,z)=>{
      if(!lifted)return b.low;
      const y=lifted.get(x+','+z);
      assert(Number.isFinite(y)&&y<e.bottom);
      return y;
    };
    for(const [x,z,u,v,h,j] of e.boundary){
      const n=Math.max(1,Math.ceil(Math.hypot(x-u,z-v)));
      const lo=base(x,z),hi=base(u,v);
      for(let i=0;i<=n;i++){
        const f=i/n,y=ground.terrain(x+(u-x)*f,z+(v-z)*f);
        samples++;
        if(y===null){missing++;continue;}
        const head=h+(j-h)*f-y;
        gap=Math.max(gap,lo+(hi-lo)*f-y);
        sink=Math.min(sink,head);high=Math.max(high,head);
        if(head<=0)buried++;
      }
    }
    add('sites');add('wallSamples',samples);
    leastGround=Math.max(leastGround,gap);deepest=Math.min(deepest,sink);
    const doorHeight=s.doorTop-s.door[1];
    minStanding=Math.min(minStanding,doorHeight);
    if(doorHeight<1.90)low.push([s.id,doorHeight]);
    const datum=ground(s.door[0],s.door[2])-s.door[1];
    datumError=Math.max(datumError,Math.abs(datum));
    if(Math.abs(datum)>.20)fail(s,'threshold level',datum);
    if(missing)fail(s,'missing terrain',missing);
    if(gap>0)fail(s,'foundation gap',gap);
    if(sink<=0){
      if(high>0)partial.push([s.id,buried,samples,sink,high]);
      fail(s,high>0?'partially buried':'buried',sink);
    }
    a.progress(s.id);
  }
  return a.output({minStanding,deepest,leastGround,datumError,partial,low});
}
if(has('support'))endStage(heights());

async function outdoor(){
  const buildings=new T.Mesh(collision6(sites));
  buildings.userData.group='buildings';
  root.add(buildings,verges(cfg,ground).contacts);
  for(const key of Object.keys(report('campuses').sites)){
    const art=await glb('campuses/'+key);
    art.traverse(o=>o.userData.group='campus');
    root.add(art);
  }
  const physics=await createPhysics(root,ground,cfg);
  const water=aquatic(root,new T.Scene(),ground);
  function point(site,d,t=0,eye=1.68){
    const [a,,c]=site.door,[u,v]=site.normal;
    const x=a+u*d+v*t,z=c+v*d-u*t;
    return {x,y:ground(x,z)+eye,z};
  }
  const cell=s=>Math.floor(s.door[0]/32)*65536+Math.floor(s.door[2]/32);
  function obstruction(p){
    if(!Number.isFinite(ground(p.x,p.z)))return 'terrain';
    if(water.sample(p.x,p.z))return 'water';
    if(doors.blocked(p.x,p.z,.31))return 'new volume';
    for(const [x,z] of [[0,0],[.34,0],[-.34,0],[0,.34],[0,-.34]])
      if(ground.blocked(p.x+x,p.z+z))return 'plan';
    return physics.sweep(p,p,'walk')?.kind;
  }
  const a=accumulator('outside'),{add,fail}=a;
  const hits={},fallback=[],example16=[],nominalWallMisses=[],trials=speeds.map(speed=>({speed,entries:0,wall:0,roof:0,door:0}));
  function landing(s,requested){
    const d0=s.trigger??.8;
    for(const d of [requested,1.25,1.02,1.5,1.8,2.1,2.5,3]){
      if(d<=d0)continue;
      const p=point(s,d);
      if(obstruction(p)||!approachClear6(s,d,(x,z)=>!obstruction({x,y:ground(x,z)+1.68,z}),ground)||
         physics.sweep(p,point(s,d0),'walk'))continue;
      if(d!==requested)fallback.push([s.id,requested,d]);
      return p;
    }
  }
  function advance(s,p,speed){
    const [u,v]=s.normal,dist=speed*.05,step=dist/Math.ceil(dist/.21);
    let last;
    for(let i=0;i<=Math.ceil(3/step)+4;i++){
      const dest={x:p.x-u*step,y:p.y,z:p.z-v*step};
      const crossing=doors.crossing(p,dest);
      if(crossing)return crossing.id===s.id?null:'wrong site '+crossing.id;
      for(const d of [step,step+.36]){
        const x=p.x-u*d,z=p.z-v*d,w=water.sample(x,z);
        if(w){
          const q={x,y:w.surface+.18,z};
          if(!physics.sweep(p,q,'swim')&&physics.clear(q,'swim'))return 'entered water';
        }
      }
      let moved=false;
      for(const axis of ['x','z']){
        if(p[axis]===dest[axis])continue;
        const next={...p,[axis]:dest[axis]};
        next.y=ground(next.x,next.z)+1.68;
        const hit=obstruction(next)||physics.sweep(p,next,'walk')?.kind;
        if(hit){last=hit;continue;}
        p=next;moved=true;add('steps');
      }
      if(!moved)return last||'stuck';
    }
    return last||'missed door';
  }
  function contact(s,trial,what,p,q,mode,yaw){
    const hit=physics.sweep(p,q,mode,yaw);
    if(!hit||!Number.isFinite(hit.toi)||hit.toi<0||hit.toi>1){
      fail(s,'missed '+what+' '+trial.speed,[mode,p,q]);return;
    }
    if(s.id===16&&what==='wall')example16.push({speed:trial.speed,p,q,kind:hit.kind,toi:hit.toi});
    const key=what+'.'+hit.kind+(hit.toi===0?'.origin':'.swept');
    hits[key]=(hits[key]||0)+1;
    trial[what]++;
  }
  function probe(s){
    const shell=entry.list[index(s)],e=envelope(shell);
    const approach=landing(s,3),exit=landing(s,1.25);
    if(!exit||obstruction(exit)||e.inside(exit.x,exit.z))fail(s,'street exit',exit);
    else add('streetExits');
    if(!approach)fail(s,'no approach');
    // Select a non-opening midpoint on the longest other outer wall.
    const ring=s.rings[0];
    let wall,length=0,unfiltered,longest=0;
    for(let i=1;i<ring.length;i++){
      if(s.edge===i-1)continue;
      const [x,z]=ring[i-1],[u,v]=ring[i],d=Math.hypot(x-u,z-v);
      if(!(d>0))continue;
      const candidate={door:[(x+u)/2,0,(z+v)/2],normal:[(v-z)/d,(x-u)/d]};
      if(d>longest){unfiltered=candidate;longest=d;}
      // A buried eave cannot stop a chassis above it. Test the longest
      // wall separately from the longest standing-height exposed span.
      const exposed=(s.edgeY[i-1]+s.edgeY[i])/2-ground(candidate.door[0],candidate.door[2]);
      if(d>length&&exposed>=1.86){wall=candidate;length=d;}
    }
    // Downward cast centred on an actual GLB roof triangle, not the
    // rectangle centre, which could be in a courtyard or a neighbouring lot.
    wall??=unfiltered;
    const r=shell.roof;
    let roof,area=0;
    for(let i=0;i<r.length;i+=9){
      const size=(r[i+5]-r[i+2])*(r[i+6]-r[i])-(r[i+3]-r[i])*(r[i+8]-r[i+2]);
      if(size<=area)continue;
      area=size;
      const avg=k=>(r[i+k]+r[i+k+3]+r[i+k+6])/3;
      roof={x:avg(0),y:avg(1),z:avg(2)};
    }
    const closed=point(s,1.25),inside=point(s,.55);
    for(const mode of ['drive','fly','car']){
      if(doors.crossing(closed,inside,mode))fail(s,'non-walk portal',mode);
      else add('modeRefusals');
    }
    if(doors.crossing(inside,closed)?.id===s.id||
      doors.crossing({...closed,y:s.top+4},{...inside,y:s.top+4})?.id===s.id)fail(s,'bad direction or elevation');
    for(const sign of [1,-1]){
      const offset=sign*(s.width/2+.01);
      if(doors.crossing(point(s,1.25,offset),point(s,.55,offset))?.id===s.id)fail(s,'side entry',sign);
    }
    for(const trial of trials){
      const speed=trial.speed,ds=speed*.05;
      // 30 and 90 are synthetic walk stresses. Cars use a chassis cast
      // against the shutter and wall, never a walking portal.
      if(approach){
        const reason=advance(s,approach,speed);
        if(reason)fail(s,'approach '+speed,reason);else trial.entries++;
      }
      if(wall!==unfiltered){
        const car=speed>=30,rad=car?2.20:.30,eye=car?1.32:1.68;
        const p=point(unfiltered,rad+ds/2,0,eye),q=point(unfiltered,rad-ds/2,0,eye);
        const yaw=Math.atan2(-unfiltered.normal[0],unfiltered.normal[1]);
        const h=physics.sweep(p,q,car?'car':'walk',yaw);
        add('extraLongestSpanProbes');
        if(!h){
          const guard=obstruction(point(unfiltered,.215));
          nominalWallMisses.push({id:s.id,speed,mode:car?'car':'walk',p,q,guard});
          if(!guard)fail(s,'no plan guard',speed);
        }
      }
      for(const [what,site] of [['wall',wall],['door',s]]){
        const car=speed>=30,rad=car?2.20:.30,eye=car?1.32:1.68;
        const p=point(site,rad+ds/2,0,eye),q=point(site,rad-ds/2,0,eye);
        const yaw=Math.atan2(-site.normal[0],site.normal[1]);
        contact(s,trial,what,p,q,car?'car':'walk',yaw);
      }
      contact(s,trial,'roof',{...roof,y:roof.y+.34+ds/2},{...roof,y:roof.y+.34-ds/2},'fly',0);
    }
  }
  let n=0;
  for(const s of [...sites].sort((a,b)=>cell(a)-cell(b))){
    try{probe(s);}catch(e){fail(s,'exterior exception',e.message);}
    add('sites');a.progress(++n);
  }
  const stats={...physics.stats};
  physics.dispose();
  return a.output({stats,trials,hits,fallback,example16,nominalWallMisses,treeCutHash:hash('reports/treecuts6.json')});
}
if(has('outside'))endStage(await outdoor());

// --assemble consumes the three independent runs after checking input
// identity. The no-argument command always exercises the full city afresh.
function summarize(inside,outside,support){
  for(const r of [inside,outside,support]){
    assert.deepEqual(r.inputs,inputs);
    assert.equal(r.tally.sites,sites.length);
  }
  assert.equal(outside.treeCutHash,hash('reports/treecuts6.json'));
  const plans=JSON.parse(execFileSync(fileURLToPath(base('.venv/bin/python')),
    ['scripts/pressure6.py'],{cwd:fileURLToPath(base('')),maxBuffer:4*1024*1024}));
  const failures=r=>Object.values(r.error).flatMap(list=>list.map(([id])=>id));
  const contacts=new Set([...failures(inside),...failures(outside),...outside.nominalWallMisses.map(m=>m.id)]);
  const placement=new Set([...failures(support),...Object.keys(plans.roadArea).map(Number),
    ...Object.keys(plans.pathArea).map(Number),...plans.barkEnvelopes.map(([id])=>id),...plans.siteTreeHits]);
  const overlaps=new Set(plans.pairs.flatMap(([a,b])=>[a,b]));
  const low=new Set(support.low.map(([id])=>id));
  const crowns=new Set(plans.crownOverhangSites);
  function summary(label){
    const table={};
    for(const s of sites){
      const id=s.id,k=label?s[label]:'all';
      const row=table[k]??={sites:0,movementPass:0,supportAndClearancePass:0,combinedPass:0,
        lowAtDoor:0,crownProjection:0,sourceFootprintOverlap:0};
      row.sites++;
      if(!contacts.has(id))row.movementPass++;
      if(!placement.has(id))row.supportAndClearancePass++;
      if(!contacts.has(id)&&!placement.has(id))row.combinedPass++;
      if(low.has(id))row.lowAtDoor++;
      if(crowns.has(id))row.crownProjection++;
      if(overlaps.has(id))row.sourceFootprintOverlap++;
    }
    return Object.fromEntries(Object.entries(table).sort(([a],[b])=>a.localeCompare(b,'en')));
  }
  const summaryByKind=summary('kind'),total=summary().all;
  const result={
    schema:1,
    sha256:{...inputs,treecuts:outside.treeCutHash,city:hash('realtime/Bentonville.glb'),
      creeks:hash('realtime/Creeks.glb'),interiors:hash('reports/interior_layouts.json'),
      habitat:hash('reports/habitat.bin'),verges:hash('reports/verges.bin'),
      campuses:Object.fromEntries(Object.keys(report('campuses').sites).map(k=>[k,hash('realtime/campuses/'+k+'.glb')]))},
    scope:'Headless runs at static obstacles. Interior car speeds are probes, not vehicle controls. Traffic excluded.',
    units:'Metres in Three east/up/south. Speed in m/s, 50 ms pressure frames.',
    total,summaryByKind,byLayer:summary('layer'),byMappedType:summary('type'),
    exceptions:{movement:[...contacts],supportOrClearance:[...placement]},
    inside,outside,support,trim,plans
  };
  write('reports/pressure6.json',result);
  console.table(summaryByKind);
  console.log('All',total);
  // Retain diagnostics even when the strict terrain gate fails.
  assert.deepEqual(result.exceptions.movement,[]);
  assert.equal(inside.tally.rooms,cfg.interiors.layout.reduce((n,r)=>n+r.length,0));
  assert.equal(inside.tally.exits,speeds.length*inside.tally.rooms);
  assert.equal(inside.tally.occupiedBounds,inside.tally.rooms-inside.tally.stairs);
  assert.equal(inside.tally.links+inside.tally.stairs,
    cfg.interiors.layout.reduce((n,r)=>n+(r.length>1?r.length:0),0));
  assert.equal(outside.tally.streetExits,sites.length);
  assert.equal(outside.tally.modeRefusals,sites.length*3);
  assert.deepEqual(outside.trials.map(t=>t.speed),speeds);
  assert(outside.example16.every(t=>t.kind==='building'&&t.toi>0&&t.toi<1));
  for(const what of ['ascent','descent'])assert.equal(inside.tally[what],speeds.length*inside.tally.stairs);
  for(const what of ['wallStops','ceilingStops','propStops','paneStops','leafStops'])
    assert.equal(inside.tally[what],speeds.length*(inside.tally.rooms-inside.tally.stairs));
  for(const trial of outside.trials)for(const key of ['wall','door','roof','entries'])
    assert.equal(trial[key],sites.length);
  if(placement.size){
    console.warn('Unresolved placement issues on',result.exceptions.supportOrClearance,'see reports/pressure6.json');
    process.exitCode=1;
  }
}
installRooms6(cfg,entry.list,registry);
if(has('assemble')){
  const stage=k=>JSON.parse(read('.tmp/pressure6-'+k+'.json'));
  summarize(stage('inside'),stage('outside'),stage('support'));
}else{
  const support=heights(),outside=await outdoor(),inside=await indoor();
  summarize(inside,outside,support);
}
