// First-person strokes and buoyancy. All depths are visual estimates.
// World coordinates stay in metres. Only a room or a mapped shore may
// supply water, so the user cannot dive through dry ground or road decks.
import {createSwimmer} from './swimmer.js';
const $=id=>document.getElementById(id);
const gap=(a,b)=>Math.hypot(a.x-b.x,a.z-b.z);
const smooth=t=>t*t*(3-2*t);
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));

export function swimController({pos,water,physics,ground,free,room,hud,face,restore,resetKeys,refresh}){
  const rig=createSwimmer();
  const deck=$('swimDock');
  let state=null,wet=0,style='breast',last=-Infinity;
  const basin=()=>room()?.pool;
  const sample=(x,z)=>(basin()||water).sample(x,z);
  function blocked(a,b){
    return physics.sweep(a,b,'swim') || water.obstructed?.(a,b);
  }
  function dry(){
    state=null;
    document.body.classList.remove('afloat');
    deck.hidden=true;
    refresh();
  }
  function stop(){
    if(state)dry();
    wet=0;
    document.body.classList.remove('wet');
  }
  function start(p,back){
    const hit=sample(p.x,p.z);
    if(!hit)return false;
    const y=hit.surface+.18;
    if(!basin() && !physics.clear({x:p.x,y,z:p.z},'swim'))return false;
    pos.set(p.x,y,p.z);
    state={action:'tread',back,air:1,target:0,depth:0,climb:null,clock:0,level:-.18,moving:false};
    wet=0;
    resetKeys();
    $('msg').hidden=true;
    deck.hidden=false;
    document.body.classList.remove('wet');
    document.body.classList.add('afloat');
    indicator();
    refresh();
    return true;
  }
  function enter(x,z,prev){
    const p=basin()?basin().enters(x,z):{x,z};
    if(!p||!sample(p.x,p.z))return false;
    if(!basin() && physics.sweep(pos,{...p,y:sample(p.x,p.z).surface+.18},'swim'))return false;
    return start(p,prev());
  }
  function cancel(){
    if(!state)return;
    const back=state.back;
    stop();
    resetKeys();
    restore(back);
  }
  function descend(down){
    if(!state||state.climb)return;
    if(down&&state.air<.23){hud('Take a breath at the surface');return;}
    state.exit=null;
    state.target=down?1:0;
    refresh();
  }
  function landing(x,z){
    if(basin())return basin().landing(x,z);
    if(sample(x,z)||!free(x,z))return null;
    const y=ground(x,z)+1.68;
    if(gap(pos,{x,z})<1.3){
      const lifted={x:pos.x,y,z:pos.z};
      if(physics.sweep(pos,lifted,'swim')||physics.sweep(lifted,{x,y,z},'swim'))return null;
    }
    return {x,z};
  }
  // Find a short clear approach. Travel to an exit under normal movement
  // constraints, without jumping across intervening land or solid objects.
  function nearest(){
    if(basin())return basin().landing(pos.x,pos.z);
    const dirs=Array.from({length:40},(_,i)=>[Math.cos(i*Math.PI/20),Math.sin(i*Math.PI/20)]);
    for(let r=.44;r<220&&dirs.length;r+=.44){
      for(let i=dirs.length-1;i>=0;i--){
        const [u,v]=dirs[i], x=pos.x+u*r,z=pos.z+v*r;
        if(sample(x,z))continue;
        dirs.splice(i,1);
        for(const d of [.38,.56,.78]){
          const to=landing(x+d*u,z+d*v);
          if(to)return to;
        }
      }
    }
  }
  function ascend(){
    if(!state||state.climb)return;
    if(state.exit){state.exit=null;return;}
    state.target=0;
    state.exit=nearest();
    if(!state.exit)hud('Move toward a clear section of bank.');
  }
  function climb(end){
    if(state.depth>.06||!end)return;
    const dist=gap(pos,end);
    if(dist>(basin()?1.65:1.25))return;
    if(!basin()&&!landing(end.x,end.z)){state.exit=null;return;}
    state.climb={from:pos.clone(),to:end,y:basin()?room().floor+room().eye:ground(end.x,end.z)+1.68};
    state.action='climb';
    state.progress=0;
    state.exit=null;
    state.target=0;
    face(Math.atan2(end.x-pos.x,pos.z-end.z),-.34);
  }
  function step(dx,dz){
    const s=state;
    const x=pos.x+dx,z=pos.z+dz;
    const d=Math.hypot(dx,dz);
    if(!d)return false;
    const at=sample(x,z);
    if(at){
      const y=at.surface+.18-Math.min(s.depth,at.depth-.53);
      if(basin()?basin().allows(x,z,y):!blocked(pos,{x,y,z})){
        pos.set(x,y,z);return true;
      }
      if(basin() && s.depth<.05 && basin().atEdge(x,z) && !basin().sample(x+.95*dx/d,z+.95*dz/d)){
        const end=basin().landing(x,z);
        if(end&&gap(end,pos)<1.55)climb(end);
      }
    }else{
      s.target=0;
      climb(landing(x+.52*dx/d,z+.52*dz/d));
    }
    return false;
  }
  function indicator(){
    const s=state,air=Math.round(s.air*100);
    deck.dataset.state=s.action;
    deck.dataset.under=String(s.level>.025);
    deck.dataset.distance=s.distance?.toFixed(3)||'0';
    $('oxygen').setAttribute('aria-valuenow',air);
    $('lung').style.transform='scaleX('+s.air+')';
    $('lung').style.backgroundColor=s.air<.25?'#ffc675':'#77e3d5';
    $('breath').textContent='Air '+air+'%';
    $('depthRead').textContent=s.level>.025?s.level.toFixed(1)+' m':'Surface';
    $('waterStatus').textContent=s.exit?'To edge · '+Math.ceil(gap(pos,s.exit))+' m':({
      climb:'Climbing out',dive:'Underwater',free:'Freestyle',breast:'Breaststroke',tread:'Treading water'
    })[s.action];
    $('stroke').textContent=style==='free'?'Freestyle':'Breaststroke';
    $('dive').textContent=s.target?'Surface':'Dive';
    $('climb').textContent=s.exit?'Stop':'Climb out';
  }
  function move(dt,forward,side,yaw){
    if(!state){
      if(wet>0){
        wet=Math.max(0,wet-dt/16);
        if(!wet){document.body.classList.remove('wet');refresh();}
      }
      return;
    }
    const s=state;
    s.clock+=dt;
    if(s.climb){
      const {from,to,y}=s.climb;
      s.progress=clamp(s.progress+dt/1.24,0,1);
      const shift=smooth(clamp((s.progress-.52)/.48,0,1));
      pos.set(from.x+(to.x-from.x)*shift,from.y+(y-from.y)*smooth(Math.min(1,s.progress/.52)),
        from.z+(to.z-from.z)*shift);
      if(s.progress===1){
        wet=1;dry();
        resetKeys();
        document.body.classList.add('wet');
        return;
      }
      indicator();
      return;
    }
    const at=sample(pos.x,pos.z);
    if(!at){cancel();return;}
    if(s.level>.025){
      s.air=Math.max(0,s.air-dt/24);
      if(s.air<.13&&s.target){s.target=0;hud('Returning to the surface for air');}
    }else s.air=Math.min(1,s.air+dt/5);
    if(forward||side)s.exit=null;
    if(s.exit&&s.depth<.05){
      const d=gap(s.exit,pos);
      if(d<(basin()?1.27:.88)){climb(s.exit);return;}
      yaw=Math.atan2(s.exit.x-pos.x,pos.z-s.exit.z);
      face(yaw,-.13);
      forward=1;
    }
    const maximum=Math.max(.21,Math.min(2.95,at.depth-.55));
    const goal=s.target?maximum:0;
    const next=clamp(s.depth+clamp(goal-s.depth,-1.5*dt,1.32*dt),0,maximum);
    const bob=(1-Math.min(1,next*5))*.023*Math.sin(s.clock*3.6);
    const y=at.surface+.18-next+bob;
    if(basin()?basin().allows(pos.x,pos.z,y):!blocked(pos,{x:pos.x,y,z:pos.z})){
      pos.y=y;s.depth=next;
    }else if(s.air<.07){
      // A swimmer directly under a rope may have to clear it before rising.
      // Recover to the remembered safe entry if ascent is still obstructed.
      cancel();hud('Recovered at the entry point');return;
    }
    const oldX=pos.x,oldZ=pos.z;
    const speed=s.depth>.21?1.48:style==='free'?2.02:1.33;
    const cadence=style==='free'?8.6:4.5;
    const stride=dt*speed*(1+.155*Math.sin(s.clock*cadence))/Math.max(1,Math.hypot(forward,side));
    const dx=stride*(Math.sin(yaw)*forward+Math.cos(yaw)*side);
    const dz=stride*(Math.sin(yaw)*side-Math.cos(yaw)*forward);
    const n=Math.ceil(Math.hypot(dx,dz)/.082);
    for(let i=0;i<n&&!s.climb;i++){
      if(!step(dx/n,dz/n)&&!s.climb&&!step(dx/n,0)&&!s.climb)step(0,dz/n);
    }
    const distance=Math.hypot(pos.x-oldX,pos.z-oldZ);
    s.distance=(s.distance||0)+distance;
    s.moving=distance>1e-4;
    if(s.exit&&forward&&!s.moving&&!s.climb){s.exit=null;hud('Route blocked. Try another bank.');}
    s.level=(sample(pos.x,pos.z)?.surface??at.surface)-pos.y;
    if(!s.climb)s.action=s.level>.025?'dive':s.moving?style:'tread';
    indicator();
  }
  function draw(renderer,camera,t,night){
    if(state||wet){
      const {action='wet',level=-1,moving=false,progress=0}=state||{};
      rig.draw(renderer,camera,t,{action,level,underwater:level>.025,progress,night,moving,wet:state?1:wet});
      last=t;
    }
  }
  $('stroke').onclick=()=>{style=style==='free'?'breast':'free';if(state)indicator();};
  $('dive').onclick=()=>descend(!state?.target);
  $('climb').onclick=ascend;
  $('backDry').onclick=cancel;
  return {start,stop,enter,move,draw,cancel,ascend,descend,
    get active(){return !!state;},
    refresh:t=>(state||wet)&&t-last>33};
}
