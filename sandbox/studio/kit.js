// Reusable full-scale objects. Local +Z is the front, Y is measured from the
// support plane. Geometry and the color palettes are original to this project.
const iron = '#3c4748', steel = '#798485', brass = '#c69b61', oak = '#af7648';
const paper = '#f7f1dc';
const bindings = ['#33525e','#be613e','#cf9d48','#52716b','#995356','#768999',
  '#c9b395','#526082','#798454','#954626','#e1c588','#236756','#d27939'];

// Stable detail variation without consuming the layout generator's random stream.
function roll(s,x,z,tag=0) {
  let n = (s.seed|0) ^ Math.imul(Math.round(x*157),0x2c1b3c6d)
    ^ Math.imul(Math.round(z*151),0x297a2d39) ^ Math.imul(tag,0x1b873593);
  n=Math.imul(n^(n>>>16),0x7feb352d);
  n=Math.imul(n^(n>>>15),0x846ca68b);
  return (n^(n>>>16))>>>0;
}

export function chair(s,x,z,yaw=0,color='#295b62',y=0) {
  s.group(x,y,z,yaw,()=>{
    s.block(0,0,.48,.52);
    // Splayed steel tube legs, rails, plywood shell and upholstered pad.
    for(const side of [-1,1]) {
      s.rod(side*.205,0,.213,side*.177,.42,.165,.016,iron,'metal');
      s.rod(side*.206,0,-.21,side*.177,.715,-.193,.016,iron,'metal');
      s.box(side*.177,.389,-.013,.031,.032,.392,iron,0,'metal');
    }
    s.box(0,.411,0,.48,.028,.465,'#b89068',0,'wood');
    s.box(0,.436,.006,.462,.028,.44,color,0,'cloth');
    s.box(0,.711,-.218,.48,.258,.045,color,0,'cloth');
  });
}

export function desk(s,x,z,w=1.25,d=.65,yaw=0,color='#b77f51',y=0) {
  s.group(x,y,z,yaw,()=>{
    s.block(0,0,w,d);
    const dx=.425*w, dz=.395*d;
    for(const side of [-1,1]) {
      for(const end of [-1,1])
        s.box(side*dx,.353,end*dz,.038,.706,.038,iron,0,'metal');
      s.box(side*dx,.679,0,.043,.056,d*.86,steel,0,'metal');
    }
    s.box(0,.672,-dz,w*.85,.063,.032,iron,0,'metal');
    s.box(0,.709,0,w*.964,.016,d*.963,'#6a4b35',0,'wood');
    s.box(0,.733,0,w,.034,d,color,0,'wood');
  });
}

export function bench(s,x,z,w=1.6,yaw=0,color='#826449',y=0) {
  s.group(x,y,z,yaw,()=>{
    s.block(0,0,w,.5);
    for(const side of [-1,1]) {
      const a=side*w*.355;
      for(const e of [-1,1]) s.box(a,.183,e*.174,.052,.366,.049,iron,0,'metal');
      s.box(a,.371,0,.063,.054,.445,iron,0,'metal');
    }
    s.box(0,.318,0,w*.72,.068,.055,iron,0,'metal');
    for(const e of [-1,0,1]) s.box(0,.424,e*.168,w,.052,.157,color,0,'wood');
  });
}

// Book spines are depicted as small runs of related bindings. Trade a separate
// mesh per volume for enough silhouette variation to read at street scale.
export function books(s,x,z,w=1.2,h=2,yaw=0,y=0) {
  s.group(x,y,z,yaw,()=>{
    s.block(0,0,w,.34);
    const sides=Math.min(.035,w*.07), inset=w-2*sides;
    const rows=Math.max(1,Math.min(6,Math.round(h/.385)));
    const plinth=Math.min(.075,h*.07), edge=Math.min(.029,h*.063);
    const pitch=(h-edge-plinth)/rows;
    const slots=Math.max(2,Math.min(Math.floor((63-rows)/rows)-2,Math.round(inset/.128)));
    s.box(0,h/2,-.156,w,h,.028,'#654834',0,'wood');
    for(const end of [-1,1]) s.box(end*(w-sides)/2,h/2,.014,sides,h,.312,oak,0,'wood');
    s.box(0,plinth/2,.124,inset,plinth,.047,'#684b36',0,'wood');
    for(let i=0;i<=rows;i++) {
      const a=plinth+i*pitch;
      s.box(0,a+edge/2,.014,inset,edge,.312,'#c3986b',0,'wood');
      if(i===rows)break;
      const selector=roll(s,x,z,i+30);
      for(let j=0;j<slots;j++) {
        const n=roll(s,x,z,i*100+j+60);
        const c=bindings[(n+3*j+i)%bindings.length];
        const size=inset/slots, dx=(j+.5)*size-inset/2;
        const width=size*(.919+(n%6)*.01), depth=.186+((n>>>8)%60)*.001;
        const height=Math.min(.35,(pitch-edge)*(.62+((n>>>16)%28)*.01));
        s.box(dx,a+edge+height/2,-.129+depth/2,width,height,depth,c,0,'cloth');
        if(j%5===selector%5 && j<10)
          s.box(dx,a+edge+height*.69,depth-.128,width*.9,.012,.004,paper);
      }
    }
  });
}

export function plant(s,x,z,height=1,y=0) {
  const g=height, n=roll(s,x,z,23);
  const glaze=['#b75e41','#eee0c8','#577876','#d29f62'][n%4];
  s.group(x,y,z,0,()=>{
    s.block(0,0,.285*g,.285*g);
    s.cyl(0,.108*g,0,.116*g,.216*g,glaze);
    s.cyl(0,.211*g,0,.134*g,.035*g,glaze);
    s.cyl(0,.229*g,0,.119*g,.006*g,'#433629');
    s.cyl(0,.525*g,0,.011*g,.596*g,'#60774b','leaf');
    const foliage=['#405d3f','#548053','#82a85a','#406f47','#6e944e'];
    // Opposing crowns on a spiral stem. Leaf height and radial spread vary
    // toward the central growing tip. Maximum projected radius is 0.25 h.
    for(let i=0;i<8;i++) {
      const angle=i*2.39996+n%10, r=(.157-.072*(i/7)**2)*g;
      const dx=Math.sin(angle)*r, dz=Math.cos(angle)*r, dy=g*(.362+i*.071);
      s.rod(0,dy-.091*g,0,dx,dy,dz,.007*g,'#5d7844','leaf');
      s.ball(dx,dy+.038*g,dz,.132*g,.22*g,.053*g,foliage[(i+n)%5],angle,'leaf');
    }
    s.ball(0,.885*g,0,.108*g,.23*g,.067*g,'#83a954',n%10,'leaf');
  });
}

export function pendant(s,x,z,bottom=2.15) {
  const rise=s.h-bottom;
  if(!(rise>0))return;
  const g=Math.min(1,rise/.38);
  s.cyl(x,s.h-.013*g,z,.076*g,.026*g,iron,'metal');
  s.cyl(x,(s.h+bottom+.175*g)/2,z,.006*g,rise-.175*g,iron,'metal');
  s.cyl(x,bottom+.194*g,z,.046*g,.083*g,brass,'metal');
  s.ball(x,bottom+.099*g,z,.39*g,.185*g,.39*g,iron,0,'metal');
  s.cyl(x,bottom+.045*g,z,.21*g,.07*g,iron,'metal');
  s.cyl(x,bottom+.015*g,z,.211*g,.012*g,brass,'metal');
  s.cyl(x,bottom+.008*g,z,.192*g,.016*g,'#fff0c6','glow');
}

// Framed abstract studies of ridge lines and the setting sun. Relief is shallow
// to keep the whole print inside a five-centimetre wall mounting.
export function art(s,x,y,z,w,h,yaw=0) {
  const n=roll(s,x,z,Math.round(y*18));
  const [sky,sun,far,near,water]=[
    ['#e7c799','#df7545','#759484','#285c55','#889da1'],
    ['#89a4b1','#ffdf95','#576d78','#273d46','#c1d5cb'],
    ['#ddd0af','#ecaa39','#ba7255','#813f43','#e4ac73'],
    ['#a8b3aa','#ffecbd','#3b7478','#1a4759','#c6d6d2'],
  ][n%4];
  const f=n%3 ? 1 : -1;
  s.group(x,y,z,yaw,()=>{
    s.box(0,0,-.012,w,h,.026,'#78462c',0,'wood');
    s.box(0,0,.002,w*.94,h*.93,.005,'#fff7e5');
    s.box(0,0,.005,w*.824,h*.794,.003,sky);
    const sunSize=.22*Math.min(w,h);
    s.ball(f*.157*w,.183*h,.009,sunSize,sunSize,.006,sun,0);
    s.ball(-f*.139*w,-.065*h,.011,.525*w,.322*h,.006,far,0);
    s.ball(f*.12*w,-.098*h,.013,.576*w,.271*h,.007,near,0);
    s.box(0,-.248*h,.017,.824*w,.296*h,.004,water);
    for(const i of [0,1,2])
      s.box(f*.158*w,(-.136-i*.053)*h,.02,(.226-.043*i)*w,.012*h,.002,paper);
    s.ball(-f*.177*w,-.242*h,.021,.419*w,.089*h,.005,near,0);
  });
}

export function monitor(s,x,z,yaw=0,y=.75) {
  s.group(x,y,z,yaw,()=>{
    s.box(0,.012,0,.245,.024,.184,steel,0,'metal');
    s.box(0,.13,-.028,.052,.244,.038,steel,0,'metal');
    s.box(0,.262,0,.518,.308,.034,'#243134',0,'metal');
    s.box(0,.265,.018,.495,.277,.005,'#577f8c',0,'glass');
    // Paired document windows, a sidebar and small rows in the open page.
    s.box(.053,.26,.021,.274,.221,.003,'#e8f1eb',0,'glow');
    s.box(-.126,.26,.021,.083,.221,.003,'#344e64');
    for(let i=0;i<3;i++)
      s.box(.033,.322-i*.04,.023,.167-i*.023,.011,.002,'#6b9399');
    s.box(0,.011,.285,.364,.022,.135,iron,0,'metal');
    for(let i=0;i<4;i++) s.box(0,.024,.24+i*.028,.335,.007,.019,steel,0,'metal');
    s.ball(-.222,.024,.271,.067,.048,.102,steel,0,'metal');
  });
}

// Positional anchors for non-interactive visitors. Seat, shoe and eye heights
// are fixed to the scale of the adjacent furniture. Arms are two links per side
// so each activity has a recognizable pose even in a still Blender render.
const complexions=['#996344','#dca278','#7b4a36','#bc7b59','#efba90','#c38864'];
const hairstyles=['#251e1c','#714229','#403029','#302724','#a98053','#514237'];
const trousers=['#394754','#364451','#534d46','#526678','#50504c','#31404c'];
const seated=new Set(['read','type','sit']);
export function person(s,x,z,yaw=0,action='stand',color='#386574',y=0) {
  const n=roll(s,x,z,Math.round(yaw*53)+color.charCodeAt(2));
  const skin=complexions[n%6], hair=hairstyles[(n>>>8)%6], pants=trousers[(n>>>16)%6];
  const sitting=seated.has(action), walking=action==='walk';
  const hip=sitting?.536:.888, shoulder=hip+.407, head=hip+.647;
  const reach=action==='reach', lean=sitting?.046:reach?.038:0;
  const style=(n>>>10)%4;
  const ink='#262326', shoe=['#49413c','#31363d','#7d5442','#464743'][n%4];
  s.group(x,y,z,yaw,()=>{
    if(!sitting) s.block(0,0,.455,walking?.52:.32);
    s.actor(action,()=>{
      // Trousers and shoes. Both shoes touch the floor, even in mid-stride.
      for(const side of [-1,1]) {
        const k=side*.093, ankle=side*(walking?.166:.025)+(sitting?.34:0);
        const kz=sitting?.342:walking?side*.079+.071:.031, ky=sitting?.497:.484;
        const ax=side*(sitting?.102:.115);
        s.rod(k,hip+.016,0,k,ky,kz,.077,pants,'cloth');
        s.ball(k,ky,kz,.149,.149,.149,pants,0,'cloth');
        s.rod(k,ky,kz,ax,.07,ankle,.059,pants,'cloth');
        s.ball(ax,.057,ankle+.048,.131,.114,.257,shoe,side*.08,'cloth');
      }
      s.ball(0,hip,0,.324,.174,.212,pants,0,'cloth');
      s.ball(0,hip+.233,lean*.52,.366,.542,.254,color,0,'cloth');
      s.ball(0,shoulder-.036,lean,.408,.181,.212,color,0,'cloth');
      s.cyl(0,hip+.487,lean,.061,.162,skin);
      const neck=s.pivot("head",0,head-.119,lean);
      s.ball(0,head,lean,.213,.261,.232,skin);
      // A swept fringe with several different silhouettes. The face is
      // deliberately simple, avoiding photographic or individual likenesses.
      s.ball(0,head+.075,lean-.012,.224,.14,.237,hair);
      if(style===0) s.ball(0,head-.02,lean-.077,.225,.239,.117,hair);
      if(style===1) s.ball(0,head+.072,lean-.128,.103,.126,.112,hair);
      if(style===2) s.ball(-.065,head+.038,lean+.044,.105,.139,.114,hair);
      if(style===3) s.ball(.064,head+.044,lean+.039,.111,.135,.115,hair);
      for(const side of [-1,1]) s.ball(side*.039,head+.003,lean+.104,.018,.023,.018,ink);
      s.ball(0,head-.023,lean+.113,.025,.033,.025,skin);
      s.rod(-.019,head-.049,lean+.105,.019,head-.049,lean+.105,.005,'#804134');

      s.rig(neck);
      for(const side of [-1,1]) {
        const right=side===1;
        // Elbow and hand positions in the visitor's local coordinate system.
        let elbow=[side*.209,hip+.135,.014], hand=[side*.198,hip-.11,.094];
        if(sitting) {
          elbow=[side*.214,.696,.066];
          hand=[side*.101,.647,.262];
          if(action==='type') {
            elbow=[side*.2,.79,.119];
            hand=[side*.122,.802,.386];
          } else if(action==='read') {
            elbow=[side*.212,.788,.111];
            hand=[side*.163,.889,.34];
          }
        } else if(walking) {
          elbow=[side*.207,1.034,-.118*side];
          hand=[side*.192,.85,-.212*side+.061];
        } else if(action==='carry') {
          elbow=[side*.222,1.019,.068];
          hand=[side*.188,1.009,.316];
        } else if(right && reach) {
          elbow=[.199,1.355,.298];
          hand=[.191,1.487,.521];
        } else if(right && action==='wave') {
          elbow=[.404,1.367,.066];
          hand=[.389,1.619,.116];
        } else if(right && action==='talk') {
          elbow=[.231,1.045,.083];
          hand=[.208,1.164,.312];
        }
        s.rod(side*.159,shoulder-.007,lean,...elbow,.061,color,'cloth');
        s.ball(...elbow,.104,.104,.104,skin);
        const wrist=s.pivot(right?"right":"left",...elbow);
        s.rod(...elbow,...hand,.043,skin);
        s.ball(...hand,.086,.106,.085,skin);
        if(action==='type'||(right&&['talk','wave','reach'].includes(action)))s.rig(wrist);
      }
      if(action==='read') {
        s.box(0,.872,.335,.331,.028,.209,'#994839',0,'cloth');
        for(const side of [-1,1])
          s.box(.077*side,.897,.335,.151,.029,.188,paper);
        s.box(.061,.914,.39,.014,.005,.155,'#4a7768');
      }
      if(action==='carry') {
        s.box(0,1.055,.313,.318,.236,.222,'#c39561');
        s.box(0,1.174,.313,.049,.004,.222,'#deb888');
        s.box(0,1.055,.425,.049,.236,.004,'#deb888');
        s.box(.091,1.083,.425,.086,.052,.004,paper);
      }
    });
  });
}
