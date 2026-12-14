// Bounded, local street simulation. Positions, velocities, signal distances
// and braking rates are all in Three's metre frame (east, up, south).
import * as T from 'three';
import R from '@dimforge/rapier3d-compat';
import {pedestrian,sculpt} from './pedestrians.js';
import {createCar,poseCar,animateCar} from './motoring.js';

const clamp=(v,l,h)=>Math.min(h,Math.max(l,v));
const turn=a=>Math.atan2(Math.sin(a),Math.cos(a));
const key=(x,z)=>x*2e6+z;
const rng=n=>Math.imul(n^(n>>>17),2246822519)>>>0;
const random=n=>rng(n)/4294967296;
const paint=[0xdadee0,0x334353,0xa7aaab,0x894741,0x425251,0x394162,0xece7d9,0x949d9e,0xa3a8b0];
const budgets=[
  // cars, pedestrians, lane search radius, footway radius, detailed cars, masts, tick rate
  [3,3,69,41,0,4,10],
  [5,5,92,55,1,8,18],
  [7,8,119,71,2,10,24],
  [10,11,147,90,3,14,30],
];
function point(e,s){
  return {x:e.x+e.dx*s,z:e.z+e.dz*s};
}
function define(e,x,z,toX,toZ){
  e.x=x;e.z=z;
  e.len=Math.hypot(toX-x,toZ-z);
  e.dx=(toX-x)/e.len;e.dz=(toZ-z)/e.len;
  e.yaw=Math.atan2(e.dx,-e.dz);
}
const planDistance=(a,b)=>Math.hypot(a.x-b.x,a.z-b.z);

// The cycle has a protected yellow and all-red interval on each axis.
// These are illustrative phases shared by the lenses and the approaching cars.
export function signal(time,dx,dz){
  const t=(time+(Math.abs(dx)>Math.abs(dz)?17:0))%34;
  return t<12?'green':t<15?'yellow':'red';
}

export function laneGraph({drive,traffic}){
  const nodes=new Map(),roads=[],walks=[],controls=new Map(),masts=[];
  function vertex(x,z){
    const k=key(x,z);
    if(!nodes.has(k))nodes.set(k,{x:x/100,z:z/100,k,out:[]});
    return nodes.get(k);
  }
  for(const [id,x,z,kind,vx,vz] of traffic.controls){
    const c={id,x:x/100,z:z/100,kind,dx:vx/10000,dz:vz/10000};
    controls.set(key(x,z),c);
    if(kind===2)masts.push(c);
  }
  for(const row of drive.ways){
    const [id,street,oneWay,limit]=row;
    const width=(traffic.widths[id]||0)*.01;
    if(width<(oneWay?3:5))continue;
    const offset=oneWay?0:Math.min(1.82,width*.25);
    function link(a,b){
      const e={a,b,id,street,limit:limit*.01,offset};
      define(e,a.x,a.z,b.x,b.z);
      if(e.len<.001)return;
      const c=controls.get(b.k);
      if(c&&((!c.dx&&!c.dz)||c.dx*e.dx+c.dz*e.dz>.47))e.control=c;
      a.out.push(e);
      roads.push(e);
    }
    let a=vertex(row[4],row[5]);
    for(let i=6;i<row.length;i+=2){
      const b=vertex(row[i],row[i+1]);
      link(a,b);
      if(!oneWay)link(b,a);
      a=b;
    }
  }
  // Match continuations by the exact mapped vertex, then heading and road
  // identity. Flyovers and roads passing close by never acquire new links.
  for(const e of roads){
    let best=.67;
    for(const n of e.b.out){
      if(n.b===e.a)continue;
      const score=e.dx*n.dx+e.dz*n.dz+(n.street===e.street ? .05 : 0);
      if(score>best){best=score;e.next=n;}
    }
    e.sx=e.x-e.dz*e.offset;e.sz=e.z+e.dx*e.offset;
  }
  // A single entry point per directed link keeps both ends of every
  // continuation coincident, including a width change on a street bend.
  for(const e of roads){
    const endX=e.next?.sx??e.b.x-e.dz*e.offset;
    const endZ=e.next?.sz??e.b.z+e.dx*e.offset;
    if(Math.hypot(endX-e.sx,endZ-e.sz)<.01){
      e.next=null;
      define(e,e.sx,e.sz,e.b.x-e.dz*e.offset,e.b.z+e.dx*e.offset);
    }else define(e,e.sx,e.sz,endX,endZ);
  }
  for(const row of traffic.paths){
    let last=null;
    for(let i=3;i<row.length;i+=2){
      const e={id:row[0],walk:true,limit:1.48};
      define(e,row[i-2]/100,row[i-1]/100,row[i]/100,row[i+1]/100);
      if(e.len<.01)continue;
      if(last){last.next=e;e.prev=last;}
      walks.push(e);last=e;
    }
  }
  const cells=new Map();
  const bin=x=>Math.floor(x/64);
  for(const [list,field] of [[roads,'roads'],[walks,'walks'],[masts,'masts']]){
    for(const e of list){
      const b=e.len?point(e,e.len):e;
      for(let x=bin(Math.min(e.x,b.x));x<=bin(Math.max(e.x,b.x));x++)
      for(let z=bin(Math.min(e.z,b.z));z<=bin(Math.max(e.z,b.z));z++){
        const k=key(x,z);
        if(!cells.has(k))cells.set(k,{roads:[],walks:[],masts:[]});
        cells.get(k)[field].push(e);
      }
    }
  }
  function near(p,r,field){
    const list=new Set();
    for(let x=bin(p.x-r);x<=bin(p.x+r);x++)
    for(let z=bin(p.z-r);z<=bin(p.z+r);z++){
      const c=cells.get(key(x,z));
      if(c)for(const item of c[field])list.add(item);
    }
    return list;
  }
  return {roads,walks,masts,near};
}

// Return a distance to the legal bumper stop, looking through short OSM
// segments. A driver already within the dilemma zone may finish on amber.
export function stopping(a,t){
  let e=a.edge,d=e.len-a.s;
  for(let i=0;i<64&&d<a.speed*a.speed/6+17;i++){
    const c=e.control;
    if(c&&d>0){
      if(!c.kind){
        if(a.passed!==c.id)return {d:d-3,id:c.id,kind:'stop'};
      }else{
        const color=signal(t,c.dx||c.dz?c.dx:e.dx,c.dx||c.dz?c.dz:e.dz);
        if(color==='red'||(color==='yellow'&&d>3+a.speed*a.speed/9)){
          return {d:d-3,id:c.id,kind:color};
        }
      }
    }
    if(!e.next)return {d:d-2.3,kind:'end'};
    e=e.next;d+=e.len;
  }
  return {d:Infinity};
}

// A local pairwise Rapier cast supplements the permanent tiled collider index.
// Rebase at the moving actor to preserve precision on the far streets.
const zero={x:0,y:0,z:0};
const rotation=a=>({x:0,y:-Math.sin(a*.5),z:0,w:Math.cos(a*.5)});
function envelope(mode,pad){
  if(mode==='car')return new R.Cuboid(.97+pad,.89,2.24+pad);
  if(mode==='walk')return new R.Capsule(.585,.344);
  return new R.Ball(.35);
}
const dy=mode=>mode==='car'?-.53:mode==='walk'?-.75:0;
function dynamicHit(a,b,mode,yaw,toYaw,others,skip=null){
  const v={x:b.x-a.x,y:b.y-a.y,z:b.z-a.z};
  const delta=mode==='car'?turn(toYaw-yaw):0;
  const r=mode==='car'?2.55:.51;
  let best=null;
  for(const o of others){
    if(o===skip)continue;
    const distance=r+(o.walk ? .51 : 2.55);
    if(Math.abs(o.x-a.x)>distance+Math.abs(v.x)||
       Math.abs(o.z-a.z)>distance+Math.abs(v.z)||
       Math.abs(o.y-a.y)>3+Math.abs(v.y))continue;
    const obstacle={x:o.x-a.x,y:o.y+.85-a.y-dy(mode),z:o.z-a.z};
    const box=envelope(o.walk?'walk':'car',0);
    const parts=Math.max(1,Math.ceil(Math.abs(delta)/.035));
    const shape=envelope(mode,1.25*Math.abs(delta)/parts);
    const w={x:v.x/parts,y:v.y/parts,z:v.z/parts};
    for(let j=0;j<parts;j++){
      const pos={x:w.x*j,y:w.y*j,z:w.z*j};
      const q=rotation(yaw+delta*(j+.5)/parts);
      const facing=rotation(o.yaw);
      // A stationary cast can report no TOI when starting in an overlap.
      if(shape.intersectsShape(pos,q,box,obstacle,facing)){
        const toi=j/parts;
        if(!best||toi<best.toi)best={toi,kind:o.walk?'pedestrian':'car',normal:zero};
        break;
      }
      const contact=shape.castShape(pos,q,w,box,obstacle,facing,zero,.005,1,true);
      if(!contact)continue;
      const toi=(j+contact.time_of_impact)/parts;
      if(!best||toi<best.toi)best={toi,kind:o.walk?'pedestrian':'car',normal:contact.normal1};
      break;
    }
  }
  return best;
}

export function trafficPhysics(base,agents){
  function sweep(a,b,mode,yaw=0,toYaw=yaw){
    const hit=base.sweep(a,b,mode,yaw,toYaw);
    if(hit?.toi===0)return hit;
    const moving=dynamicHit(a,b,mode,yaw,toYaw,agents);
    return moving&&(!hit||moving.toi<hit.toi)?moving:hit;
  }
  return {...base,sweep,clear:(p,mode,yaw=0)=>!sweep(p,p,mode,yaw)};
}

function lamps(){
  // The original closed signal lenses are 236 mm in diameter. Place an
  // illuminated disk directly over their exposed face, preserving the mast.
  const {solid,finish}=sculpt(),root=new T.Object3D();
  for(let j=0;j<3;j++){
    const part=new T.Object3D();
    part.rotation.x=Math.PI/2;
    part.position.set(0,5.586+.324*j,.218);
    root.add(part);
    solid(part,0xffffff,[[-.004,.119,.119],[.004,.119,.119]],12);
  }
  const {mesh,pose}=finish(root,new T.MeshBasicMaterial({vertexColors:true}));
  pose();
  mesh.name='Three-aspect signal';
  const attr=mesh.geometry.attributes.color,light=new T.Color();
  let previous;
  function update(c,t){
    const aspect=signal(t,c.dx,c.dz);
    if(aspect===previous)return;
    previous=aspect;
    for(const [i,name] of ['green','yellow','red'].entries()){
      light.setHex([0x0bffae,0xffbd20,0xff3724][i]);
      light.multiplyScalar(aspect===name?2.5:.049);
      for(let k=0;k<24;k++)attr.setXYZ(i*24+k,light.r,light.g,light.b);
    }
    attr.needsUpdate=true;
  }
  return {mesh,update};
}

function eye(a){return {x:a.x,y:a.y+(a.walk?1.68:1.32),z:a.z};}

function candidates(net,p,walk,r,yaw){
  const result=[];
  const step=walk?16:34;
  for(const e of net.near(p,r,walk?'walks':'roads')){
    if(e.len<(walk?3:7))continue;
    const seed=rng(e.id^Math.round(e.x*100)^Math.round(e.z*100));
    const n=Math.ceil(e.len/step);
    for(let i=0;i<n;i++){
      const id=rng(seed+i+1);
      const s=(i+.15+.7*random(id))*e.len/n;
      const {x,z}=point(e,s);
      const dist=Math.hypot(p.x-x,p.z-z);
      if(dist< (walk?4:14)||dist>r)continue;
      if(!walk&&(!e.next||e.control)&&e.len-s<5)continue;
      const forward=(x-p.x)*Math.sin(yaw)-(z-p.z)*Math.cos(yaw);
      const score=dist*(forward<0?1.65:1)-forward*.18;
      result.push({edge:e,s,x,z,walk,id,score});
    }
  }
  return result.sort((a,b)=>a.score-b.score);
}

function checkSupport(p,ground,walk){
  p.y=ground(p.x,p.z);
  if(!Number.isFinite(p.y)||ground.blocked?.(p.x,p.z))return false;
  if(ground.terrain){
    const base=ground.terrain(p.x,p.z);
    if(!Number.isFinite(base)||p.y<base+(walk ? .026 : .035))return false;
  }
  return true;
}

function heading(e,s,dir){
  const following=dir>0?e.next:e.prev;
  const d=dir>0?e.len-s:s;
  return e.yaw+(dir<0?Math.PI:0)+(following?.len?
    .5*turn(following.yaw-e.yaw)*clamp(1-d/(e.walk ? .45 : 2.2),0,1):0);
}

function advance(a,amount){
  let e=a.edge,s=a.s+a.dir*amount;
  for(let j=0;j<48&&(s>e.len||s<0);j++){
    const next=a.dir>0?e.next:e.prev;
    if(!next)return null;
    s=a.dir>0?s-e.len:s+next.len;
    e=next;
  }
  if(s<0||s>e.len)return null;
  return {edge:e,s,...point(e,s),yaw:heading(e,s,a.dir)};
}

function followingGap(a,agents){
  const dx=Math.sin(a.yaw),dz=-Math.cos(a.yaw);
  let gap=Infinity;
  for(const b of agents){
    if(a===b)continue;
    const rx=b.x-a.x,rz=b.z-a.z;
    const along=rx*dx+rz*dz;
    if(along<0||Math.abs(a.y-b.y)>2.1)continue;
    const angle=b.yaw-a.yaw;
    const dist=Math.abs(rx*dz-rz*dx);
    if(dist>(b.walk?1.46:2.12+1.25*Math.abs(Math.sin(angle))))continue;
    gap=Math.min(gap,along-(b.walk?3.88:5.36));
  }
  return gap;
}

function blocked(a,b,ground,base,obstacles){
  if(!b||!checkSupport(b,ground,a.walk))return true;
  const start=eye(a),end=eye({...b,walk:a.walk}),mode=a.walk?'walk':'car';
  if(base){
    if(dynamicHit(start,end,mode,a.yaw,b.yaw,obstacles,a))return true;
    // Every movement falls within a previously tested static sweep, or
    // gets its own cast when a bend, slope change or object intervenes.
    const straight=a.edge===b.edge&&Math.abs(turn(b.yaw-a.yaw))<.0001;
    let proof=a.proof;
    if(straight&&proof&&proof.edge===b.edge&&proof.dir===a.dir&&
        a.dir*(proof.s-b.s)>=0&&Math.abs(b.y-proof.y0-(b.s-proof.s0)*proof.slope)<.006)return false;
    a.proof=null;
    const ahead=a.walk ? .95 : 3.1;
    if(straight){
      proof=advance(a,ahead);
      if(proof&&proof.edge===a.edge&&Math.abs(turn(proof.yaw-a.yaw))<.0001&&
          checkSupport(proof,ground,a.walk)&&
          !base.sweep(start,eye({...proof,walk:a.walk}),mode,a.yaw,proof.yaw)){
        proof.dir=a.dir;proof.y0=a.y;proof.s0=a.s;proof.slope=(proof.y-a.y)/(proof.s-a.s);
        a.proof=proof;
        if(Math.abs(b.y-a.y-(b.s-a.s)*proof.slope)<.006)return false;
      }
    }
    return !!base.sweep(start,end,mode,a.yaw,b.yaw);
  }
  return false;
}

function integrate(a,t,dt,ground,base,obstacles){
  const rule=a.walk?{d:Infinity}:stopping(a,t);
  const gap=a.walk?Infinity:followingGap(a,obstacles);
  const free=Math.max(0,Math.min(rule.d,gap));
  // Leave a .72 s headway plus comfortable braking distance behind a
  // queue. Solving for speed avoids a stop/restart oscillation near zero.
  const reaction=.72*3.5;
  const follow=Math.sqrt(7*Math.max(0,gap)+reaction*reaction)-reaction;
  let limit=Math.min(a.desired,a.edge.limit,Math.sqrt(7*free),follow);
  if(rule.kind==='stop'&&rule.d<=.06&&a.speed<.08){
    a.dwell+=dt;
    if(a.dwell>1.2){a.passed=rule.id;a.dwell=0;}
  }else a.dwell=0;
  if(!a.walk&&a.edge.next){
    const next=a.edge.next;
    const bend=Math.abs(turn(next.yaw-a.edge.yaw));
    limit=Math.min(limit,Math.sqrt(Math.min(next.limit,7/(bend+.01))**2+7*(a.edge.len-a.s)));
  }
  a.brake=limit<a.speed-.1||free<.5;
  a.speed=clamp(limit,a.speed-6*dt,a.speed+(a.walk?1.6:2.65)*dt);
  const amount=Math.min(free,a.speed*dt);
  if(amount<.00001){
    a.speed=0;
    if(rule.kind==='end')a.end+=dt;
    return;
  }
  const b=advance(a,amount);
  if(blocked(a,b,ground,base,obstacles)){
    if(a.walk){a.dir=-a.dir;a.proof=null;}
    else{a.blocked+=dt;a.brake=true;}
    a.speed=0;return;
  }
  a.blocked=0;
  if(a.edge!==b.edge&&a.edge.control?.id===a.passed)a.passed=null;
  if(a.walk)b.yaw=a.yaw+clamp(turn(b.yaw-a.yaw),-6*dt,6*dt);
  Object.assign(a,b);
  a.distance+=amount;
}

export function createTraffic(scene,cfg,ground,base){
  const net=laneGraph(cfg),root=new T.Group(),agents=[],lampsNear=[],pool=new Map();
  root.name='Local street activity';
  scene.add(root);
  const clothes=new T.MeshStandardMaterial({vertexColors:true,roughness:.78,metalness:.015});
  let seconds=0,owed=0,lastPos,level=-1,refresh=0,lastDark=-1;
  const physics=base?trafficPhysics(base,agents):null;
  function take(tag,make){
    const entries=pool.get(tag)||[];
    const item=entries.pop()||make();
    item.tag=tag;
    root.add(item.mesh);
    return item;
  }
  function retire(item){
    root.remove(item.mesh);
    if(!pool.has(item.tag))pool.set(item.tag,[]);
    pool.get(item.tag).push(item);
  }
  function clear(){
    for(const a of agents)if(a.asset)retire(a.asset);
    for(const item of lampsNear)retire(item);
    agents.length=lampsNear.length=0;
  }
  function populate(p,budget,yaw,player){
    const [cars,people,r,pr]=budget;
    for(let i=agents.length-1;i>=0;i--){
      const a=agents[i];
      const d=planDistance(p,a);
      if(d>(a.walk?pr:r)*1.26||((a.end>1||a.blocked>2)&&d>19)){
        if(a.asset)retire(a.asset);
        agents.splice(i,1);
      }
    }
    for(const walk of [false,true]){
      let missing=(walk?people:cars)-agents.filter(a=>a.walk===walk).length;
      if(!missing)continue;
      const spots=candidates(net,p,walk,walk?pr:r,yaw);
      let attempts=0;
      for(const a of spots){
        if(agents.some(b=>a.id===b.id||planDistance(a,b)<(walk?2.7:10))||
          planDistance(player,a)<(walk?4:12)||!checkSupport(a,ground,walk))continue;
        const e=a.edge;
        a.dir=walk&&a.id%2?-1:1;
        a.yaw=heading(e,a.s,a.dir);
        if(++attempts>12)break;
        if(base&&!base.clear(eye(a),walk?'walk':'car',a.yaw))continue;
        const desired=walk?1.07+random(a.id)*.38:e.limit*(.68+.26*random(a.id));
        Object.assign(a,{desired,speed:walk?desired:Math.min(6,desired),brake:false,
          blocked:0,dwell:0,end:0,distance:0,asset:null});
        if(!walk)a.speed=Math.min(a.speed,Math.sqrt(7*Math.max(0,stopping(a,seconds).d)));
        agents.push(a);
        if(!--missing)break;
      }
    }
    for(const item of lampsNear)retire(item);
    lampsNear.length=0;
    const heads=[...net.near(p,r+25,'masts')].filter(o=>planDistance(o,p)<=r+25)
      .sort((a,b)=>planDistance(a,p)-planDistance(b,p)).slice(0,budget[5]);
    for(const c of heads){
      const y=(ground.terrain||ground)(c.x,c.z);
      if(!Number.isFinite(y))continue;
      const item=take('signal',lamps);
      item.control=c;
      item.mesh.position.set(c.x,y,c.z);
      item.mesh.rotation.y=-Math.atan2(c.dx,-c.dz);
      lampsNear.push(item);
    }
  }
  function pose(p,dt,dark,budget){
    let detail=budget[4];
    const ordered=[...agents].sort((a,b)=>planDistance(a,p)-planDistance(b,p));
    for(const a of ordered){
      const lod=a.walk?'walk':planDistance(a,p)<48&&detail-->0?'traffic':'far';
      const color=paint[a.id%paint.length];
      const tag=lod==='walk'?'walk:'+a.id%18:lod+':'+color;
      if(a.asset?.tag!==tag){
        if(a.asset)retire(a.asset);
        a.asset=take(tag,()=>a.walk?pedestrian(rng(a.id%18+1),clothes):
          {mesh:createCar({color,detail:lod})});
      }
      const {mesh}=a.asset;
      if(a.walk){
        mesh.position.set(a.x,a.y,a.z);
        mesh.rotation.y=-a.yaw;
        const phase=a.distance*2*Math.PI/(1.23*a.asset.height)+random(a.id)*Math.PI*2;
        a.asset.walk(phase,Math.min(1,a.speed/1.02));
      }else{
        poseCar(mesh,ground,a);
        animateCar(mesh,{speed:a.speed,brake:a.brake,signal:0,dark,steer:0},dt);
      }
    }
    for(const item of lampsNear)item.update(item.control,seconds);
  }
  function update(pos,dt,car=null,dark=0,quality=2,hidden=false){
    const b=budgets[quality];
    const p=car||pos;
    const surface=ground(p.x,p.z);
    if(hidden||!Number.isFinite(surface)||(!car&&Math.abs(pos.y-surface)>85)){
      if(!lastPos)return false;
      clear();lastPos=null;owed=0;
      return true;
    }
    const jump=!lastPos||planDistance(lastPos,p)>b[2]||level!==quality;
    owed+=Math.min(.20,dt);
    if(!jump&&owed<1/b[6]&&lastDark===dark&&dt>0)return false;
    if(jump){clear();refresh=0;level=quality;}
    const walking=Math.abs(pos.y-surface-1.68)<.6;
    const player={x:p.x,z:p.z,y:car?surface:pos.y-(walking?1.6:.85),yaw:car?.yaw||0,walk:!car};
    if(jump||refresh<=0||planDistance(lastPos,p)>12){
      populate(p,b,car?.yaw||0,player);
      refresh=.94;
      lastPos={x:p.x,z:p.z};
    }
    const obstacles=[player,...agents];
    let remaining=owed;
    while(remaining>.000001){
      const step=Math.min(remaining,.05);
      for(const a of agents)integrate(a,seconds,step,ground,base,obstacles);
      seconds+=step;
      remaining-=step;
    }
    refresh-=owed;
    lastDark=dark;
    pose(p,owed,dark,b);
    owed=0;
    return agents.length>0||lampsNear.length>0||jump;
  }
  return {root,update,physics,agents,lampsNear,net};
}
