// One occupied space at a time. Layouts are metric placement records only.
// Build the Three batches and Rapier world at the door, then release on exit.
import * as T from 'three';
import {makeRoom} from './rooms.js';
import {sizes,types,profile} from './studio/catalog.js';
import {study} from './studio/plan.js';
import {design} from './studio/design.js';
import {art,bench,chair,desk,pendant,person,plant} from './studio/kit.js';
import {roomSolids,safeEntry} from './studio/solids.js';
import {buildBasin,swimmingArea} from './studio/basin.js';
import {lapWater} from './studio/lapWater.js';
import {craft} from './studio/craft.js';

const rise=3.06, steps=18, tread=.255, run=tread*steps;
const additional={
  sanctuary:[6.4,7.4,3.7,'Sanctuary'], dining:[5.6,5.6,2.9,'Dining room'],
  freight:[6.4,7.4,3.7,'Warehouse'], mail:[3.8,4.4,2.7,'Apartment lobby'],
  stairs:[2.1,6.6,5.61,'Stair hall']
};
const mapped={church:'sanctuary',temple:'sanctuary',place_of_worship:'sanctuary',
  restaurant:'dining',warehouse:'freight',apartments:'mail'};
const pi=Math.PI, clamp=T.MathUtils.clamp;

// Project the site and the existing placements into the long-edge frame.
// Reject boundary contact, including inner rings or an entire courtyard
// hidden between the four corners. Existing room angles are rounded to 1e-6.
function planner(site,rows,flush=false) {
  const [cx,cz]=site.start;
  let angle=0,longest=0;
  for(const ring of site.rings)for(let i=1;i<ring.length;i++){
    const [x,z]=ring[i-1],[u,v]=ring[i],length=(x-u)**2+(z-v)**2;
    if(length>longest){angle=Math.atan2(z-v,u-x);longest=length;}
  }
  if(rows.length)angle=rows[0][3];
  const c=Math.cos(angle),q=Math.sin(angle);
  const local=(x,z)=>[(x-cx)*c-(z-cz)*q,(x-cx)*q+(z-cz)*c];
  const edges=[],reserved=[];
  let x0=Infinity,z0=Infinity,x1=-Infinity,z1=-Infinity;
  for(const ring of site.rings){
    let [a,b]=local(...ring[0]);
    for(let i=1;i<ring.length;i++){
      const [u,v]=local(...ring[i]);
      x0=Math.min(x0,u);z0=Math.min(z0,v);x1=Math.max(x1,u);z1=Math.max(z1,v);
      if(u!==a||v!==b)edges.push([a,b,u,v]);
      a=u;b=v;
    }
  }
  for(const [k,x,z,r,scale] of rows){
    const [w,d]=sizes[types[k]],u=Math.abs(Math.cos(r-angle)),v=Math.abs(Math.sin(r-angle));
    reserved.push([...local(x,z),scale*(u*w+v*d)*.5+.05,scale*(v*w+u*d)*.5+.05]);
  }
  function fits(x,z,w,d){
    if(x-w<x0||x+w>x1||z-d<z0||z+d>z1)return false;
    for(const [a,b,p,h] of reserved)if(Math.abs(a-x)<w+p&&Math.abs(b-z)<d+h)return false;
    let inside=false;
    for(const [a,b,u,v] of edges){
      if((b>z)!==(v>z)&&x<a+(z-b)*(u-a)/(v-b))inside=!inside;
      if(Math.max(a,u)<x-w||Math.min(a,u)>x+w||Math.max(b,v)<z-d||Math.min(b,v)>z+d)continue;
      if(Math.abs((v-b)*(x-a)-(u-a)*(z-b))<=Math.abs(v-b)*w+Math.abs(u-a)*d)return false;
    }
    return inside;
  }
  function place(kind,scale=1){
    const [width,depth]=sizes[kind];
    if((width*scale+.1)*(depth*scale+.1)>site.area)return;
    for(const turn of [0,1]){
      const w=(turn?depth:width)*.5*scale+.05,d=(turn?width:depth)*.5*scale+.05;
      if(2*w>x1-x0||2*d>z1-z0)continue;
      const accept=(x,z)=>{
        if(!fits(x,z,w,d))return;
        reserved.push([x,z,w,d]);
        return [types.indexOf(kind),cx+c*x+q*z,cz+c*z-q*x,angle+turn*pi/2,scale];
      };
      let row=flush?null:accept(0,0);
      if(row)return row;
      for(const [a,b,p,h] of reserved)for(const side of [-1,1])for(const offset of [0,1,-1]){
        row=accept(a+side*(w+p+.05),b+offset*(h-d))||accept(a+offset*(p-w),b+side*(d+h+.05));
        if(row)return row;
      }
      // Include flush placements in narrow properties.
      const n=site.area>450?10:6;
      for(let i=0;i<=n;i++)for(let j=0;j<=n;j++){
        row=accept(x0+w+.001+(x1-x0-w*2-.002)*i/n,z0+d+.001+(z1-z0-d*2-.002)*j/n);
        if(row)return row;
      }
    }
  }
  return place;
}

function layoutFor(site,existing){
  const {id,kind,area}=site,rows=existing||[];
  const special=mapped[site.type];
  const height=(site.eave??site.top)-site.door[1];
  const stairCandidate=height>=additional.stairs[2]+.14&&area>38;
  if(existing&&!special&&!stairCandidate)return rows;
  let place=planner(site,rows);
  if(special){
    // Keep the original programs. Add the shared entrance or special use
    // at the front when a spare rectangle exists.
    const entry=place(special)||place(special,.86);
    if(entry)rows.unshift(entry);
    else if(rows.length){
      // Repack compact sites instead of dropping an existing program.
      for(const scale of [1,.95,.9,.85,.8,.75,.7,.65]){
        const trial=planner(site,[],true);
        const all=[special,...rows.map(([k])=>types[k])].map(k=>trial(k,scale));
        if(all.every(Boolean)){
          rows.splice(0,rows.length,...all);
          place=trial;
          break;
        }
      }
      if(types[rows[0][0]]!==special)throw Error('No fit for '+special+' in '+id);
    }
  }
  if(!existing){
    for(const type of profile(id,kind,area)){
      const row=place(type);
      if(row)rows.push(row);
    }
    if(!rows.length){
      const options={garage:['shed'],workshop:['garage','shed'],school:['work','nook'],
        shop:['nook'],cafe:['kitchen'],home:['loft','nook'],shed:['shed']};
      for(const type of [...(options[kind]||['loft','nook','shed']),'micro']){
        const row=place(type)||place(type,.9);
        if(row){rows.push(row);break;}
      }
      for(let m=85;!rows.length&&m>=20;m-=5){
        const row=place('micro',m/100);
        if(row)rows.push(row);
      }
      if(!rows.length)throw Error('No room fits building '+id);
    }
  }
  if(!stairCandidate||rows[0][4]<.85)return rows;
  const stair=place('stairs');
  if(!stair)return rows;
  // Reserve a self-contained upper study. Avoid overlapping the horizontal
  // projection of the others so high-volume rooms retain their headroom.
  const upperType={home:'bedroom',school:'office',bhs:'office',west:'office',bcc:'office',
    shop:'work',cafe:'work',work:'work',workshop:'work',garage:'work'}[kind]||'loft';
  let upper;
  for(const k of [upperType,'loft','nook']){
    if(sizes[k][2]+rise+.14>height)continue;
    upper=place(k);
    if(upper)break;
  }
  if(!upper)return rows;
  upper[5]=rise;
  rows.push(stair,upper);
  return rows;
}

export function installRooms6(cfg,list,registry){
  // Append catalog indices after the 30 saved studies. Never renumber a
  // previously exported template or mutate the shared study generator.
  for(const [k,size] of Object.entries(additional)){
    sizes[k]=size;
    if(!types.includes(k))types.push(k);
  }
  const sites=registry.buildings||registry;
  if(cfg.interiors.sites===sites)return;
  if(list&&list.length!==sites.length)throw Error('Interior registry length mismatch');
  cfg.interiors.sites=sites;
  for(let i=0;i<sites.length;i++){
    const site=sites[i];
    if(site.id!==i+1||(list&&list[i].id!==site.id))throw Error('Interior registry order mismatch');
    cfg.use.kinds[i]??=site.kind;
    cfg.interiors.layout[i]=layoutFor(site,cfg.interiors.layout[i]);
  }
}

const oak='#af794b',trim='#fff1da',iron='#35454e',brass='#d0ab65',dark='#584334';
const both=[-1,1];
function sanctuary(s){
  s.wall='#ede5d5';
  // Timber pews, lectern, central aisle and a leaded glass triptych.
  for(const side of both){
    for(let i=0;i<4;i++){
      const x=1.67*side,z=i*.94-1.1;
      bench(s,x,z,1.92,pi,oak);
      s.box(x,.73,z+.214,1.91,.49,.072,dark,0,'wood');
      s.box(x,.986,z+.214,1.94,.052,.084,oak,0,'wood');
      for(const e of both)s.box(x+e*.932,.438,z,.065,.876,.5,oak,0,'wood');
    }
    for(let i=0;i<3;i++)pendant(s,side*1.69,-1.8+i*1.9,2.53);
    plant(s,side*2.47,-2.88,1.52);
    person(s,side*1.49,side<0?-.16:1.72,pi,'read',s.accent);
  }
  for(let k=-1;k<=1;k++){
    const x=k*1.04;
    s.box(x,1.86,-3.654,.99,3.34,.085,dark,0,'wood');
    const panes=['#7fa8bb','#eddc8d','#c57d5b','#aaceab','#d3b8c5'];
    for(let j=-1;j<=1;j++)for(let i=0;i<6;i++)
      s.box(x+j*.304,.55+i*.522,-3.594,.286,.503,.038,panes[(i+Math.abs(j)+Math.abs(k))%5],0,'glow');
  }
  s.box(0,2.723,-3.504,.085,1.194,.095,oak,0,'wood');
  s.box(0,2.902,-3.504,.732,.085,.095,oak,0,'wood');
  s.block(0,-2.34,.8,.54);
  s.box(0,.05,-2.34,.782,.1,.534,dark);
  s.box(0,.58,-2.34,.473,.96,.386,oak,0,'wood');
  s.box(0,1.093,-2.34,.794,.067,.458,dark,0,'wood');
  s.box(0,1.136,-2.34,.418,.021,.28,trim);
}

function dining(s){
  s.wall='#e7d6bf';s.floor='tile';
  for(const side of both){
    const x=side*1.62;
    for(const z of [-1.32,.83]){
      desk(s,x,z,1.17,.78,0,oak);
      for(const e of both){
        chair(s,x,z+e*.635,e<0?0:pi,s.accent);
        s.cyl(x,.76,z+e*.203,.149,.02,trim,'tile');
        s.cyl(x,.773,z+e*.203,.106,.014,'#dfa84e');
        for(const k of both)s.box(x+k*.19,.76,z+e*.203,.015,.016,.22,iron,0,'metal');
        s.cyl(x+.31,.827,z+e*.15,.044,.154,'#8abec7','glass');
      }
      plant(s,x-.36,z,.284,.75);
      pendant(s,x,z,2.05);
    }
    person(s,x,side<0?-1.955:.195,0,'sit',s.accent);
    art(s,x,1.6,-2.755,1.17,1.46);
  }
  s.sign(0,1.721,-2.757,1.16,.844,'DAILY SPECIAL\nSoup & bread',iron,trim);
  s.box(0,.45,-2.51,.926,.9,.502,dark,0,'wood');
  s.box(0,.925,-2.51,1,.05,.55,oak,0,'wood');
  s.block(0,-2.51,1,.55);
  for(let i=0;i<7;i++)s.cyl(-.194,.962+.025*i,-2.51,.148,.021,trim,'tile');
}

function freight(s){
  s.wall='#d2d5d3';s.floor='concrete';
  for(const side of both){
    const x=side*2.19;
    for(const z of [-2.31,.29]){
      s.block(x,z,1.46,2.48);
      for(const a of both)for(const b of both){
        s.box(x+.698*a,1.621,z+b*1.194,.071,3.242,.071,iron,0,'metal');
        s.box(x+.698*a,.211,z+b*1.194,.098,.422,.098,'#e7b245');
      }
      for(let j=0;j<3;j++){
        const y=.13+j*1.027;
        s.box(x,y,z,1.45,.104,2.432,'#df7632',0,'metal');
        for(let i=0;i<3;i++){
          const h=.414+s.rand()*.317,u=z+(i-1)*.747;
          s.box(x,y+.052+h/2,u,1.143,h,.719,i%2?oak:'#d8ac73');
          s.box(x,y+.056+h,u,1.15,.014,.108,brass);
          s.box(x-side*.58,y+.325,u,.022,.142,.21,trim);
        }
      }
    }
    s.box(x-side*.95,.006,-.63,.084,.012,5.22,'#fed345');
    s.sign(x,2.529,1.55,1.278,.282,side<0?'RECEIVING':'DISPATCH',iron);
  }
  person(s,-.612,-1.857,-.23,'carry',s.accent);
  s.box(0,1.343,-3.674,2.361,2.686,.046,iron,0,'metal');
  for(let i=0;i<14;i++)s.box(0,.112+i*.183,-3.618,2.259,.165,.067,'#919a96',0,'metal');
  s.sign(0,2.978,-3.648,1.865,.338,'LOADING BAY',iron);
}

function mail(s){
  s.wall='#f2e7dc';s.floor='tile';
  s.box(0,1.27,-2.116,3.17,2.54,.152,oak,0,'wood');
  s.box(0,1.29,-2.017,2.46,1.162,.079,iron,0,'metal');
  for(let i=-2;i<=2;i++)for(let j=0;j<4;j++){
    const x=i*.48,y=.887+j*.272;
    s.box(x,y,-1.96,.46,.255,.044,'#799197',0,'metal');
    s.box(x,y+.024,-1.935,.252,.026,.014,iron);
    s.box(x+.151,y-.064,-1.924,.034,.034,.024,brass,0,'metal');
    s.box(x-.124,y-.064,-1.93,.146,.048,.011,trim);
  }
  s.sign(0,2.102,-2.021,1.57,.265,'MAIL  /  PARCELS',s.accent);
  bench(s,-1.567,.131,1.53,pi/2,oak);
  art(s,-1.859,1.58,.11,1.177,.851,pi/2);
  plant(s,1.415,-1.32,1.554);
  person(s,-1.557,.33,pi/2,'read',s.accent);
  pendant(s,0,-.287,2.235);
}

function staircase(s){
  const half=run/2;
  s.wall='#f1e6d1';
  s.view(0,s.d/2-.52,0,.29,1.62);
  for(let i=0;i<steps;i++){
    const h=(i+1)*rise/steps,z=half-(i+.5)*tread;
    s.box(0,h/2,z,s.w,h,tread,dark,0,'wood');
    s.box(0,h-.024,z,s.w,.048,tread+.017,oak,0,'wood');
    s.box(0,h-.015,z+tread/2+.01,s.w,.03,.011,brass,0,'metal');
    if(i%3===0)s.box(0,h-.086,z+tread/2+.004,1.218,.019,.008,'#ffecba',0,'glow');
  }
  const landing=s.d/2-half;
  s.box(0,rise/2,-half-landing/2,s.w,rise,landing,dark,0,'wood');
  s.box(0,rise-.02,-half-landing/2,s.w,.04,landing,oak,0,'wood');
  for(const side of both){
    const x=side*.842;
    for(let i=0;i<=steps;i+=2){
      const y=i*rise/steps,z=half-i*tread;
      s.box(x,y+.483,z,.043,.966,.043,iron,0,'metal');
    }
    s.rod(x,.961,half,x,.961+rise,-half,.041,oak,'wood');
    for(const e of both){
      const y=.961+(e<0?rise:0);
      s.rod(x,y,e*half,x,y,e*(s.d/2-.05),.041,oak,'wood');
      s.box(x,y-.475,e*(s.d/2-.08),.045,.95,.045,iron,0,'metal');
    }
  }
  for(let i=-1;i<=1;i++)art(s,-1.009,3.19-i*.765,i*1.296,.891,.97,pi/2);
}

function enclosed(type,id,name){
  const s=design(type,id,false,name);
  ({dining,mail,freight,sanctuary,stairs:staircase})[type](s);
  const {w,d,h}=s;
  s.box(0,-.075,0,w,.15,d,'#ffffff',0,'floor');
  s.box(0,h+.07,0,w,.14,d,trim,0,'ceiling');
  for(const side of both){
    s.box(side*(w/2+.015),h/2,0,.03,h,d,s.wall,0,'wall');
    if(type!=='stairs')s.box(side*(w/2-.012),.065,0,.024,.13,d,dark,0,'wood');
  }
  if(type!=='stairs')s.box(0,h/2,-d/2-.015,w+.06,h,.03,s.wall,0,'wall');
  for(const z of [-d*.32,0,d*.32]){
    s.box(0,h-.035,z,.86,.07,.391,iron,0,'metal');
    s.box(0,h-.078,z,.787,.021,.324,'#fff3da',0,'glow');
  }
  return s;
}

// Vary the finish schedule without changing props or the collision layout.
// Order is plaster, wood, cabinetry and upholstery, painted metal.
const finishes=[
  ['#f5e8d2','#b88851','#285955','#6b9191'],
  ['#e3ece9','#965e43','#2b4e6b','#507796'],
  ['#eee3d9','#af7950','#713e39','#af674b'],
  ['#ebe5dc','#bf8e63','#75495f','#88647b'],
  ['#e0e6eb','#976c50','#3c595b','#4e8474'],
  ['#f4e3d9','#794f37','#7a432f','#b87344']
];
function finishRoom(s){
  if(!additional[s.kind]&&s.kind!=='cafe'&&s.kind!=='shop')return;
  const [plaster,timber,cabinet,metal]=finishes[s.seed%finishes.length];
  const color={'#244d46':cabinet,'#713d38':cabinet,'#28646b':cabinet,
    '#799197':metal,'#df7632':metal};
  s.wall=plaster;
  for(const o of s.items){
    if(o.actor>=0)continue;
    if(o.mat==='wall')o.color=plaster;
    else if(o.mat==='wood'&&[oak,'#c28b56','#d1a367'].includes(o.color))o.color=timber;
    else if(color[o.color])o.color=color[o.color];
  }
}

// Replace only the original study's rear daylight strip and rear wall.
// Other furnishings, visitors, signs, windows and the BCC basin stay intact.
function rearOpening(s){
  // Omit the two padded panels in front of the court doors.
  if(s.kind==='court'){
    for(let i=s.items.length-1;i>=0;i--){
      const {p,mat}=s.items[i];
      if(mat==='cloth'&&p[2]>s.d/2-.16&&Math.abs(p[0]+.59)<.62)s.items.splice(i,1);
    }
  }
  const floor=s.items.findIndex(o=>o.mat==='floor');
  for(let i=s.items.length-1;i>floor;i--){
    const o=s.items[i];
    if(o.p[2]>=s.d/2-.102&&o.d<.155)s.items.splice(i,1);
  }
}
function portalWall(s,doors,back=true,y=0){
  const W=s.w/2,H=Math.min(2.11,s.h-y-.132);
  const width=s.w<3?.81:.928;
  const z=s.d/2*(back?1:-1);
  // In wall-local space +z faces into the room.
  s.group(0,0,z,back?pi:0,()=>{
    let edge=-W-.03;
    function framing(a,b){
      if(b<=a)return;
      const x=(a+b)/2,w=b-a;
      s.box(x,s.h/2,-.015,w,s.h,.03,s.wall,0,'wall');
      s.box(x,.056+y,.012,w,.112,.024,dark,0,'wood');
      if(w<.57||s.kind==='stairs'||!back)return;
      const n=Math.ceil(w/2.14),span=w/n-.185,base=Math.min(.99,s.h*.36),height=s.h-.29-base;
      for(let i=0;i<n;i++){
        const u=a+w*(i+.5)/n,v=base+height/2;
        s.box(u,v,.024,span,height,.043,iron,0,'metal');
        s.box(u,v,.056,span-.09,height-.092,.023,'#e1f3fc',0,'daylight');
        s.box(u,base,.074,span+.036,.046,.145,trim);
        s.box(u,v,.081,.043,height,.027,trim);
        s.box(u,base+height*.68,.081,span,.043,.027,trim);
      }
    }
    for(const [u,title,exit] of doors){
      const x=back?-u:u;
      framing(edge,x-width/2);
      edge=x+width/2;
      const lintel=s.h-H-y;
      if(y>0)s.box(x,y/2,-.015,width,y,.03,s.wall,0,'wall');
      s.box(x,y+H+lintel/2,-.015,width,lintel,.03,s.wall,0,'wall');
      s.group(x,y,0,0,()=>{
        const color=exit?'#196051':s.accent;
        s.box(0,H/2,.001,width,H,.048,color,0,'wood');
        for(const k of both)s.box(k*(width/2+.023),H/2,.032,.064,H,.071,iron,0,'metal');
        s.box(0,H+.038,.032,width+.112,.076,.071,iron,0,'metal');
        s.box(0,.013,.063,width,.026,.126,brass,0,'metal');
        s.box(0,.192,.036,width-.083,.244,.021,'#afaea4',0,'metal');
        s.box(0,1.414,.034,width-.174,.781,.022,iron);
        s.box(0,1.415,.053,width-.228,.728,.019,exit?'#c3e1dd':'#adbdc0',0,exit?'daylight':'glass');
        s.box(0,1.633,.069,width-.198,.018,.016,trim);
        s.sign(0,1.381,.081,width-.152,.214,title,color,trim);
        s.box(0,.904,.045,width-.125,.086,.041,iron,0,'metal');
        s.box(0,.918,.083,width-.18,.05,.054,brass,0,'metal');
        s.box(0,H+.035,.072,width*.654,.022,.014,'#ffe8ae',0,'glow');
      });
    }
    framing(edge,W+.03);
  });
}

// Closed rooms share Rapier's capsule and swept geometry tests. The stair
// hall has only a straight run, solid landings, walls, rails and two doors.
// Use a support profile directly from the treads rather than a constant
// height capsule (which would collide with the next riser on every step).
const stairHeight=z=>rise*clamp(Math.floor((run/2-z)/tread)+1,0,steps)/steps;
function stairSolids(s){
  const walk=(x,z,prev)=>{
    if(!(Math.abs(x)<=.64&&Math.abs(z)<=s.d/2-.275))return false;
    return !prev||Math.abs(stairHeight(z)-stairHeight(prev[1]))<=rise/steps+.001;
  };
  return {walk,count:s.items.length,dispose(){}};
}

export function visit6(s,ground,pos,cfg,num=0,fromNum){
  const shell=makeRoom(s,ground),site=cfg.interiors.sites[s.id-1];
  const rows=cfg.interiors.layout[s.id-1];
  const [kind,x,z,r,scale,level=0]=rows[num];
  const type=types[kind],stair=type==='stairs',upper=level>0;
  const name=cfg.use.names[s.id]||s.name;
  const record=additional[type]?enclosed(type,s.id,name):study(type,upper?s.id+10007:s.id,s.type==='west',name);
  finishRoom(record);
  const [,,yaw,pitch,eye]=record.camera;
  // A separate exit is always available. Follow the colored internal doors
  // to tour each assigned room. The upper study returns to the stair head.
  const dest=upper?num-1:(num+1)%rows.length;
  const exit=[0,record.d/2],next=rows.length===1?null:
    stair?[0,-record.d/2]:[-Math.min(1.22,record.w/2-.604),record.d/2];
  const exitDoor=[0,'EXIT',true],doors=[exitDoor];
  if(!additional[type])rearOpening(record);
  if(next){
    const label=upper?'DOWNSTAIRS':sizes[types[rows[dest][0]]][3].toUpperCase();
    if(stair)portalWall(record,[[0,'UP  /  '+label]],false,rise);
    else doors.push([next[0],label]);
  }
  portalWall(record,doors);
  if(type==='pool')buildBasin(record);
  const solids=stair?stairSolids(record):roomSolids(record);
  const c=Math.cos(r),q=Math.sin(r);
  const local=(a,b)=>[((a-x)*c-(b-z)*q)/scale,((a-x)*q+(b-z)*c)/scale];
  const global=(u,v)=>[x+scale*(u*c+v*q),z+scale*(v*c-u*q)];
  const descending=stair&&rows[fromNum]?.[5]>0;
  const entry=[0,(record.d/2-.48)*(descending?-1:1)];
  const [ex,ez]=global(...entry);
  const entryPose={x:ex,z:ez,yaw:(descending?pi:0)-r};
  const start=global(...safeEntry(record,solids));
  if(!solids.walk(...entry)||!shell.inside(ex,ez)||!shell.inside(...start)){
    solids.dispose();
    throw Error('Invalid interior doorway '+s.id+' / '+type);
  }
  const floor=site.door[1]+level;
  const scaleY=Math.min(scale,(site.top-floor)/(record.h+.14));
  const eyeAt=(a,b)=>floor+scaleY*(eye+(stair?stairHeight(local(a,b)[1]):0));
  const allows=(a,b)=>solids.walk(...local(a,b),local(pos.x,pos.z));
  const through=(point,a,b)=>{
    if(!point)return false;
    const [u,v]=local(a,b),[pu,pv]=local(pos.x,pos.z);
    const side=Math.sign(point[1]),distance=side*(point[1]-v);
    // Trigger only in the direction of travel and within one walking step
    // of the leaf. No lateral teleporting or skipping a piece of furniture.
    return distance<=.298&&distance>=-.11&&side*(v-pv)>1e-7&&
      Math.abs(u-point[0])<.265&&Math.abs(pu-point[0])<.31&&Math.abs(v-pv)<.152;
  };
  const exitAt=(a,b)=>through(exit,a,b);
  const adjacentAt=(a,b)=>through(next,a,b)?dest:undefined;
  const pool=type==='pool'?swimmingArea({local,global,solids,floor,pos,r}):null;
  return {...shell,entryPose,start,floor,eye:eye*scaleY,eyeAt,local,global,allows,exit,next,exitAt,adjacentAt,
    solids,dispose:solids.dispose,margin:.152*scale,pool,colliderCount:solids.count,
    furnished:true,num,type,scale,scaleY,heading:-yaw-r,pitch,record,level,angle:r};
}

export function furnished(s,ground,pos,cfg,num=0,mobile=false,fromNum){
  const room=visit6(s,ground,pos,cfg,num,fromNum);
  const {record,pool,local,angle,floor,scaleY}=room;
  const scene=new T.Scene(),lens=new T.PerspectiveCamera(58,1.6,.038,105);
  const asset=craft(record,{detail:!mobile});
  scene.add(asset.root);
  const water=pool?lapWater(scene,asset,mobile):null;
  const motion=matchMedia('(prefers-reduced-motion: reduce)');
  let last=-1,lit=true,previous;
  function illumination(night){
    // craft() batches its baked lighting by finish. Dim the practicals,
    // surfaces, and room signs independently of the daylight coming in.
    const key=Number(night)*2+Number(lit);
    if(previous===key)return;
    previous=key;
    asset.illumination(night);
    const changed=new Set();
    for(const mesh of asset.root.children){
      const m=mesh.material;
      if(!m.color||changed.has(m))continue;
      changed.add(m);
      if(m.name==='Luminous')m.color.setScalar(lit?1:.064);
      else if(m.name==='daylight')m.color.setRGB(...(night?[.105,.158,.222]:[1,1,1]));
      else if(m.name==='Lettering')m.color.setScalar(lit?1:night?.39:.68);
      else if(!lit)m.color.multiply(new T.Color(...(night?[.127,.192,.328]:[.49,.606,.697])));
    }
  }
  function draw(renderer,camera,heading,t,night){
    const [a,b]=local(pos.x,pos.z);
    lens.position.set(a,(pos.y-floor)/scaleY,b);
    const fov=camera.aspect<1?81:record.w<4?74:58;
    if(lens.aspect!==camera.aspect||lens.fov!==fov){
      lens.fov=fov;lens.aspect=camera.aspect;lens.updateProjectionMatrix();
    }
    lens.rotation.set(camera.rotation.x,-heading-angle,0,'YXZ');
    illumination(night);
    if(!motion.matches)asset.animate(t);
    water?.update(renderer,motion.matches?0:t,night||!lit);
    renderer.render(scene,lens);last=t;
  }
  function toggleLight(){lit=!lit;return lit;}
  function dispose(){water?.dispose();room.dispose();asset.dispose();}
  return {...room,draw,dispose,toggleLight,
    refresh:t=>!motion.matches&&!document.hidden&&t-last>(mobile?65:33)};
}
