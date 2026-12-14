// Original teaching and activity vignettes. Metric furnishings and staged
// settings illustrate uses, without tracing a school's routes or floor plan.
import { art, bench, books, chair, desk, pendant, person, plant } from './kit.js';

const pi = Math.PI, sides = [-1, 1];
const white = '#fcfaf1', paper = '#f4ead4', walnut = '#865735';
const steel = '#9dadb1', grey = '#475660', ink = '#1e313c', pane = '#7495a6';
const chalk = '#305451', red = '#b75340', green = '#568671', blue = '#3f7496';
const tones = [green, blue, red, '#d18a3f', '#56639b', '#6c526f'];

function palette(west) {
  return west ?
    { base:'#163454', trim:'#295882', gold:'#d5b779', maple:'#dab993', cap:'#447a9e',
      name:'Bentonville West', team:'WOLVERINES', short:'WEST', hand:-1 } :
    { base:'#222931', trim:'#424a50', gold:'#edb632', maple:'#c99966', cap:'#677079',
      name:'Bentonville High', team:'TIGERS', short:'BHS', hand:1 };
}

// A pair of bands above the skirting, interrupted by equipment and millwork.
function dado(s, p, height, depth=.036) {
  const w=s.w, d=s.d;
  s.box(0,height/2,-d/2+depth/2,w,height,depth,p.trim);
  for (const k of sides) s.box(k*(w-depth)/2,height/2,depth/2,depth,height,d-depth,p.trim);
  for(const [h,th,c] of [[height,.082,p.gold],[height+.085,.044,p.base]]) {
    s.box(0,h,-d/2+depth,w,th,depth,c);
    for (const k of sides) s.box(k*(w/2-depth),h,depth,depth,th,d-2*depth,c);
  }
}

function folio(s, x, y, z, color, angle=0) {
  s.group(x,y,z,angle,()=>{
    s.box(0,.015,0,.212,.03,.275,color);
    s.box(.005,.017,0,.21,.019,.268,paper);
    s.box(0,.031,-.046,.121,.003,.041,paper);
  });
}

function screen(s,x,z,y=.75,yaw=0) {
  s.group(x,y,z,yaw,()=>{
    s.box(0,.012,0,.25,.024,.18,grey);
    s.box(0,.13,-.041,.052,.25,.037,steel);
    s.box(0,.328,0,.523,.342,.053,ink);
    s.box(0,.328,.028,.492,.305,.006,'#4c8b9e',0,'glow');
    s.box(-.107,.326,.033,.216,.255,.008,'#dce8ed');
    for (let i=0;i<3;i++) s.box(-.12,.398-i*.041,.039,.145,.012,.005,blue);
    s.box(.113,.36,.034,.158,.175,.008,'#307584');
    s.box(0,.016,.244,.35,.032,.136,grey);
    s.box(.234,.019,.238,.064,.038,.1,grey);
  });
}

function notices(s,w,label,p) {
  s.box(0,1.66,.085,w,1.255,.072,p.base);
  s.box(0,1.56,.125,w-.11,.953,.018,'#b78350',0,'wood');
  s.sign(0,2.143,.137,w*.84,.195,label,p.base,white);
  const n = Math.floor((w-.1)/.424);
  for(let j=0;j<n;j++) {
    const x=(j-(n-1)*.5)*.424;
    const y=1.56+.12*Math.sin(j*4+1.2);
    s.box(x,y,.14,.349,.526,.01,[paper,white,'#cce1d1','#e3d8bc'][j%4]);
    s.box(x,y+.125,.15,.286,.17,.013,tones[j%6]);
    for(let i=0;i<3;i++) s.box(x,y-.013-i*.063,.15,i===2?.157:.251,.022,.011,grey);
    s.ball(x,y+.234,.154,.027,.027,.027,red);
  }
}

function side(s,k,z,build) {
  s.group(k*s.w*.5,0,z,-k*pi/2,build);
}

function cabinets(s, width, p, h=.81, depth=.59) {
  const n=Math.max(1,Math.round(width/.54)), step=width/n;
  s.box(0,.041,0,width-.073,.082,depth-.085,p.base);
  s.box(0,h/2+.019,0,width,h-.126,depth,walnut,0,'wood');
  for(let j=0;j<n;j++){
    const x=step*(j-(n-1)/2);
    s.box(x,h/2+.019,depth*.5,step-.016,h-.14,.037,p.maple,0,'wood');
    s.box(x,h-.168,depth*.5+.025,.16,.021,.026,grey,0,'metal');
  }
  s.box(0,h-.026,0,width+.038,.052,depth+.058,paper);
  s.block(0,0,width+.038,depth+.058);
}

// Marker board, aluminum marker tray, and a diagram drawn in solid strokes.
function lesson(s,p,science=false) {
  const back = -s.d*.5;
  const headline = science ? 'Life science    /    Leaf structure' :
    s.west ? 'Geometry    /    Similar triangles' : 'Algebra    /    Rise and run';
  s.box(0,1.62,back+.091,4.8,1.56,.072,steel,0,'metal');
  s.box(0,1.62,back+.128,4.703,1.459,.012,white);
  s.sign(-.79,2.08,back+.15,2.782,.307,headline,white,ink);
  s.sign(-.79,1.519,back+.15,2.475,.483,
    science ? 'Observe, sketch, compare' : s.west ? 'a / b   =   c / d' : 'm   =   (y2 - y1) / (x2 - x1)',white,blue);
  if(science) {
    for(let i=0;i<3;i++) {
      const x=1.06+.396*i;
      s.rod(x,1.17,back+.153,x,2.1,back+.153,.012,chalk);
      for(const a of sides) for(let j=0;j<3;j++)
        s.rod(x,1.277+j*.23,back+.153,x+.155*a,1.42+j*.23,back+.153,.014,green);
    }
  } else {
    for (const [x,y,u,v,c] of [[.82,1.14,2.054,1.14,blue],[2.054,1.14,2.054,2.064,red],[2.054,2.064,.82,1.14,chalk]])
      s.rod(x,y,back+.153,u,v,back+.153,.013,c);
    s.box(1.91,1.279,back+.153,.016,.28,.012,red);
    s.box(1.98,1.419,back+.153,.156,.016,.012,red);
  }
  s.box(0,.85,back+.173,4.83,.03,.154,steel,0,'metal');
  [red,blue,ink].forEach((c,i)=>s.box(-.66+i*.21,.878,back+.202,.126,.027,.032,c));
  s.sign(0,2.681,back+.066,4.16,.362,p.name+'   /   '+(science?'Science lab':'Mathematics'),p.base,white);
  s.box(0,2.466,back+.06,4.16,.051,.038,p.gold);
}

function classroom(s,p) {
  s.floor='carpet';
  dado(s,p,.88);
  lesson(s,p);
  s.view(0,3.98,0,-.101,1.64);
  const a = p.hand;
  side(s,a,-1.89,()=>notices(s,3.6,'Student projects',p));
  side(s,-a,-1.05,()=>art(s,0,1.785,.085,2.11,1.13));
  const teacher = -2.84*a;
  desk(s,teacher,-3.501,1.88,.743,0,p.maple);
  chair(s,teacher,-4.204,0,grey);
  screen(s,teacher-.38*a,-3.476,.75,pi);
  folio(s,teacher+.48*a,.75,-3.47,red,.082);
  person(s,-1.037*a,-3.367,.478*a,'talk',s.west?green:blue);
  plant(s,3.88*a,-4.056,1.44);
  // One class is arranged in paired rows. West has four collaboration islands.
  if(!s.west) {
    for (let j=0;j<3;j++) for (const k of sides) for(let i=0;i<2;i++) {
      const x=k*(1.468+1.067*i), z=-1.67+j*1.791;
      desk(s,x,z,.991,.59,pi,p.maple);
      chair(s,x,z+.573,pi,p.trim);
      const occupied = (i===0 && k===1 && j===1) || (i===1 && k===-1 && j===0) || (i===1 && k===1 && j===2);
      if(occupied) person(s,x,z+.573,pi,j===1?'read':'sit',tones[j+1]);
      if (!occupied || j!==1) folio(s,x-.193*k,.75,z,tones[(i+j+2)%6],.159*k);
      if(i===0) s.box(x+.21*k,.765,z,.16,.019,.023,p.gold,.2);
    }
  } else {
    for(const k of sides) for(const j of sides) {
      const x=k*2.224, z=.14+1.566*j;
      desk(s,x,z,2.27,1.094,0,p.maple);
      for (const i of sides) for(const m of sides) {
        const u=x+.544*i, v=z+.821*m, yaw=m>0?pi:0;
        chair(s,u,v,yaw,m===1?p.trim:p.cap);
        const occupied=i===k && (j===-1 || k===-1) && m===-k;
        if(occupied) person(s,u,v,yaw,j===1?'read':'sit',m>0?green:red);
        if(!occupied && (m===i || m<0)) folio(s,u,.75,z+.293*m,tones[2+i+m],m*.18);
      }
      s.cyl(x,.81,z,.063,.12,p.base,'metal');
      for(let i=-1;i<=1;i++) s.box(x+i*.032,.906,z,.017,.16,.017,p.gold);
    }
  }
  for(const k of sides) {
    side(s,k,3.7,()=>s.group(0,0,.414,0,()=>{
      cabinets(s,1.795,p);
      folio(s,0,.81,0,p.trim,.21);
      plant(s,-.571,0,.514,.81);
      s.sign(0,1.52,-.344,1.59,.249,k===1?'Supplies':'Class library',p.base,white);
    }));
  }
}

function microscope(s,x,z,rotation=0) {
  s.group(x,.897,z,rotation,()=>{
    s.box(0,.035,0,.222,.07,.276,white);
    s.rod(0,.065,-.074,0,.322,-.064,.036,steel,'metal');
    s.box(0,.158,.016,.195,.025,.139,grey);
    s.cyl(0,.247,.015,.032,.086,ink,'metal');
    s.box(0,.332,-.019,.099,.098,.179,white);
    s.rod(0,.371,.03,0,.452,.089,.03,ink);
    s.rod(-.07,.224,-.069,.07,.224,-.069,.036,grey);
  });
}

function lab(s,p) {
  s.floor='tile';
  dado(s,p,.905);
  lesson(s,p,true);
  const a=p.hand;
  side(s,a,-1.781,()=>notices(s,3.3,'Field journal',p));
  side(s,-a,-2.167,()=>art(s,0,1.791,.105,2.71,1.19));
  for(const k of sides) {
    const x=k*3.91;
    s.group(x,0,-5.058,0,()=>{
      cabinets(s,2.483,p);
      plant(s,.747,0,1.032,.81);
      plant(s,.267,.044,.617,.81);
      folio(s,-.628,.81,0,blue,.15);
      s.sign(0,2.111,-.35,2.109,.32,k===1?'Botany':'Samples',p.base,white);
    });
  }
  // Tall worktops, slide boxes, books and paired microscopes.
  for(const k of sides) for(const j of sides) {
    const turn = s.west ? k*pi/2 : 0;
    const x=k*(s.west?2.743:2.675), z=(s.west?2.13:1.68)*j;
    s.group(x,0,z,turn,()=>{
      cabinets(s,2.781,p,.861,1.065);
      s.box(0,.879,0,2.871,.036,1.171,ink);
      for(const r of sides) {
        microscope(s,r*.973,.11*r,r>0?0:pi);
        folio(s,r*.572,.897,r*.189,tones[3+j+k],.095*r);
        s.box(.071*r,.926,-.343*r,.362,.058,.174,steel,0,'metal');
        for(let i=-1;i<=1;i++){
          s.cyl(.071*r+i*.1,1.039,-.343*r,.032,.168,'#85aeaf','glass');
          s.cyl(.071*r+i*.1,1.128,-.343*r,.036,.024,[red,green,blue][i+1]);
        }
        s.cyl(r*.84,.337,.916,.042,.595,steel,'metal');
        s.cyl(r*.84,.031,.916,.177,.062,p.trim);
        s.cyl(r*.84,.62,.916,.188,.064,p.cap);
        s.block(r*.84,.916,.354,.354);
      }
    });
  }
  person(s,-1.272*a,-3.73,.36*a,'talk',green);
  person(s,s.west?2.48:-2.68,s.west?.087:2.59,pi,'stand',p.cap);
  plant(s,4.639*a,4.408,1.54);
}

function lockers(s,p,n,wing) {
  const w=.374*n;
  s.box(0,.992,.309,w+.063,1.956,.491,p.base);
  s.box(0,1.982,.32,w+.075,.055,.541,p.gold);
  s.box(0,.066,.332,w+.092,.132,.538,grey);
  for(let i=0;i<n;i++) {
    const x=.374*(i-(n-1)/2);
    const paint = s.west ? (i%4===0?p.cap:p.trim) : ((i+wing)%6===1?p.gold:p.trim);
    s.box(x,1.043,.564,.361,1.777,.04,paint,0,'metal');
    for(let j=0;j<3;j++) s.box(x,1.607+j*.055,.588,.219,.018,.011,ink);
    for(let j=0;j<2;j++) s.box(x,.341+j*.053,.588,.219,.016,.011,ink);
    s.box(x-.122,1.007,.591,.054,.203,.021,steel);
    s.box(x-.122,1.007,.607,.028,.132,.032,ink);
    s.box(x,1.807,.588,.122,.063,.011,paper);
  }
  s.block(0,.332,w+.081,.554);
}

function hall(s,p) {
  s.floor='tile';
  dado(s,p,1.056);
  const a=p.hand;
  // The glazed panels frame a decorative end wall.
  s.box(0,1.289,-8.874,4.095,2.578,.126,p.base);
  for (const k of sides) {
    s.box(k*.536,1.222,-8.787,1.031,2.422,.072,p.maple,0,'wood');
    s.box(k*.536,1.671,-8.749,.806,1.178,.025,pane,0,'glass');
    s.box(k*.173,.911,-8.694,.063,.425,.108,steel,0,'metal');
    s.box(k*1.552,1.28,-8.797,.797,2.269,.042,pane,0,'glass');
    s.box(k*1.552,1.141,-8.761,.831,.076,.058,p.base);
    s.box(k*1.514,2.913,-8.873,.22,.45,.124,p.gold);
    s.box(k*1.763,.004,0,.086,.008,17.837,p.gold);
    s.box(k*1.931,.004,0,.154,.008,17.837,p.base);
  }
  s.sign(0,2.916,-8.861,2.626,.472,p.name,p.base,white);
  s.block(0,-8.829,4.091,.34);
  for(const k of sides) {
    const center=k*a;
    for(const z of [-5.301,.71,5.581]) {
      side(s,k,z+.72*center,()=>lockers(s,p,10,k===a?1:3));
    }
    side(s,k,-2.302+.72*center,()=>{
      if(k===a){
        notices(s,1.956,'Clubs',p);
        bench(s,0,.522,1.789,0,p.maple);
        person(s,.457,.522,0,'read',red);
      } else {
        art(s,0,1.747,.098,1.587,1.088);
        plant(s,0,.574,1.396);
      }
    });
    for(const z of [-5.301,.71,5.581]) {
      side(s,k,z+.72*center,()=>{
        s.sign(0,2.445,.082,3.132,.342,
          z<0?'Create together':z<2?(k>0?'Go '+p.team+'!':'Arts & music'):'Learn together',
          p.base,k===1?p.gold:white);
      });
    }
  }
  const rows=s.west?[[2.371,'Reading lounge'],[-4.651,'Student commons']]:[[3.384,'Student commons'],[-3.293,'Library']];
  for (const [z,label] of rows) {
    for(const k of sides) s.rod(k*.83,2.952,z,k*.83,s.h,z,.018,steel);
    s.box(0,2.755,z,2.451,.493,.117,p.base);
    s.sign(0,2.775,z+.073,2.256,.317,label,p.base,white);
    s.box(0,2.521,z,2.461,.052,.135,p.gold);
  }
  person(s,-1.962*a,.086-.72,pi*.574*a,'reach',green);
  person(s,1.335*a,-4.687,-1.91*a,'talk',blue);
  person(s,.631*a,-4.987,1.221*a,'stand',p.cap);
  s.view(0,6.48,0,-.037,1.587);
}

function arc(s,x,y,z,r,lo,hi,n,stroke,color) {
  const step=(hi-lo)/n;
  for(let i=0;i<n;i++){
    const a=lo+(i+.5)*step;
    s.box(x+r*Math.cos(a),y,z+r*Math.sin(a),2*r*Math.tan(step/2),.006,stroke,color,pi/2-a);
  }
}

function court(s,p) {
  for (const k of sides) {
    s.box(k*7.626,.006,0,.062,.012,25.658,p.base);
    s.box(0,.006,k*12.8,15.252,.012,.058,p.base);
    s.box(0,.006,k*10.085,3.658,.01,5.349,p.trim);
    s.box(0,.015,k*7.4,3.658,.009,.056,p.gold);
    for (const t of sides) {
      s.box(t*1.801,.015,k*10.085,.056,.009,5.35,p.gold);
      s.box(t*6.023,.008,k*12.022,.062,.01,1.496,p.base);
    }
    const phase=k===1?pi:0;
    arc(s,0,.018,k*7.402,1.796,phase,phase+pi,22,.056,p.gold);
    arc(s,0,.018,k*11.277,6.023,phase,phase+pi,32,.062,p.base);
    // Suspended transparent-look backboard and rim with a tapering net.
    const z=k*11.673;
    s.box(0,3.517,z,1.832,1.081,.081,white);
    s.box(0,3.517,z-k*.045,1.722,.985,.016,'#a1bec7',0,'glass');
    s.box(0,3.319,z-k*.062,.625,.475,.027,white);
    s.box(0,3.319,z-k*.078,.526,.385,.018,pane);
    for(const a of sides) {
      s.rod(a*.664,3.88,z+k*.059,a*.664,s.h,z+k*.451,.051,grey,'metal');
      s.rod(a*.663,4.076,z+k*.064,a*.663,s.h,z+k*2.79,.055,grey,'metal');
    }
    s.box(0,3.055,z-k*.125,.189,.079,.272,red);
    const rim=z-k*.446;
    for(let j=0;j<12;j++){
      const a=pi*2*j/12,b=pi*2*(j+1)/12;
      const x=.23*Math.cos(a), q=rim+.23*Math.sin(a);
      s.rod(x,3.055,q,.23*Math.cos(b),3.055,rim+.23*Math.sin(b),.017,'#cf5026');
      s.rod(x,3.05,q,.149*Math.cos(b),2.684,rim+.149*Math.sin(b),.007,white);
    }
    arc(s,0,2.684,rim,.149,0,2*pi,12,.016,white);
  }
  s.box(0,.006,0,15.252,.012,.059,p.base);
  s.cyl(0,.012,0,1.799,.009,p.base);
  arc(s,0,.021,0,1.78,0,2*pi,36,.081,p.gold);
  for(const k of sides) s.box(k*.352,.022,0,.341,.008,1.832,p.gold,.39);
}

function bleachers(s,p,w,n) {
  const step=.68, rise=.389;
  for(let i=0;i<n;i++) {
    const h=(n-i)*rise;
    s.box(0,h*.5,step*(i+.5),w,h,step-.008,p.trim);
    s.box(0,h+.031,step*(i+.5),w+.025,.062,step-.004,i%3===0?p.gold:p.maple,0,'wood');
    s.box(0,h-.088,step*(i+1),w-.02,.063,.041,p.cap);
  }
  const top=n*rise;
  for(const k of sides){
    const x=k*(w/2-.068);
    for(const f of [.22,2.315]) s.rod(x,top-(Math.floor(f/step)*rise),f,x,top+1.051-(f-.22)*rise/step,f,.035,steel,'metal');
    s.rod(x,top+1.051,.22,x,top+1.051-(2.315-.22)*rise/step,2.315,.039,steel,'metal');
  }
  s.block(0,n*step/2,w+.03,n*step+.058);
}

function gym(s,p) {
  s.floor='court';
  s.wall='#ebe7dc';
  dado(s,p,2.269,.062);
  court(s,p);
  for(const k of sides) {
    const rows=s.west?[-9.906,0,9.906]:[-7.596,7.596];
    for(const z of rows) {
      side(s,k,z,()=>{
        s.group(0,0,.193,0,()=>{
          bleachers(s,p,s.west?8.53:13.297,5);
          if(k===p.hand&&z===rows[0]) {
            person(s,1.597,2.486,0,'sit',green,.386);
            person(s,.86,2.486,0,'read',white,.386);
          }
        });
        s.sign(0,5.347,.12,s.west?6.39:8.197,1.381,p.team,p.base,p.gold);
      });
    }
    for(const z of [-14.8,-7.4,0,7.4,14.8]) {
       s.box(k*12.763,7.352,z,.427,1.666,.199,steel,0,'metal');
    }
    for(let i=0;i<6;i++) s.box(k*(1.26+i*1.264),1.033,-17.804,1.211,2.041,.198,p.base,0,'cloth');
  }
  for(const z of [-14.8,-7.4,0,7.4,14.8]) {
    s.box(0,7.677,z,25.674,.178,.188,steel,0,'metal');
    s.box(0,7.149,z,25.674,.101,.136,grey,0,'metal');
    for(let j=-8;j<=8;j++) s.rod(j*1.474-.729,7.18,z,j*1.474+.729,7.64,z,.031,grey,'metal');
  }
  s.group(-4.747*p.hand,0,-17.798,0,()=>{
    s.box(0,4.896,0,5.984,3.193,.259,p.base);
    s.sign(0,5.968,.145,5.67,.653,p.name,p.base,white);
    s.sign(0,4.983,.145,4.883,.543,'HOME      PRACTICE      GUEST',p.base,p.gold);
    s.sign(0,4.157,.145,5.266,.944,'00    08 00    00',ink,'#f18757');
  });
  s.sign(4.737*p.hand,6.063,-17.853,6.412,1.042,'Play together',p.gold,p.base);
  for(const k of sides) {
    s.box(k*10.002,4.893,-17.859,1.995,4.422,.123,k>0?p.gold:p.base);
    s.sign(k*10.002,5.252,-17.774,1.757,.865,p.short,k>0?p.gold:p.base,k>0?p.base:p.gold);
  }
  const a=p.hand;
  person(s,-3.87*a,-6.472,1.072*a,'reach',p.cap);
  person(s,-1.382*a,-7.123,-1.361*a,'stand',red);
  s.ball(-2.24*a,.142,-6.483,.284,.284,.284,'#cc5928');
  const sideX=8.431*a;
  bench(s,sideX,-6.571,3.123,-pi/2*a,p.trim);
  person(s,sideX,-6.397,-pi/2*a,'sit',p.gold);
  // From a sideline the near basket frames the far court.
  s.view(-7.981*a,4.871,-.768*a,.056,1.667);
}

function tray(s,x,y,z,k) {
  s.box(x,y+.012,z,.348,.024,.249,steel);
  s.cyl(x-.055,y+.029,z,.099,.014,white);
  s.cyl(x-.055,y+.054,z,.069,.041,'#d59550');
  s.ball(x+.096,y+.071,z+.047,.091,.096,.084,k>0?green:red);
  s.cyl(x+.111,y+.083,z-.066,.041,.123,paper);
}

function cafeteria(s,p) {
  s.floor='tile';
  dado(s,p,1.124);
  const a=p.hand;
  s.box(0,1.638,-6.814,11.374,3.265,.128,p.trim);
  s.box(0,2.614,-6.664,11.396,.138,.632,p.gold);
  s.sign(0,2.957,-6.724,6.011,.516,p.name+'   /   Commons',p.base,white);
  const stations=['Fresh fruit','From the oven','Greens'];
  for(let j=0;j<3;j++) {
    s.group((j-1)*3.618*a,0,-5.197,0,()=>{
      s.sign(0,2.122,-1.536,3.201,.526,stations[j],chalk,white);
      s.box(0,.503,0,3.588,1.006,.936,p.base);
      s.box(0,.489,.474,3.521,.831,.026,p.maple,0,'wood');
      s.box(0,1.037,0,3.593,.066,1.04,steel,0,'metal');
      s.box(0,.914,.592,3.514,.038,.216,steel,0,'metal');
      for(const k of sides) s.box(1.606*k,1.381,-.135,.073,.637,.073,grey,0,'metal');
      s.box(0,1.726,-.044,3.326,.102,.736,grey,0,'metal');
      s.box(0,1.654,-.011,3.195,.042,.562,'#f9e3ad',0,'glow');
      for(const k of sides) {
        s.box(k*.694,1.119,0,1.153,.097,.61,white);
        for(let v=0;v<5;v++) for (const m of sides) {
          const x=k*.694+(v-2)*.191;
          const c=j===0?(v%2?red:'#d89934'):j===1?'#c88b4f':v%2?green:'#8ea260';
          s.ball(x,1.198,.142*m,.142,.109,.141,c);
        }
      }
      s.block(0,.099,3.588,1.164);
    });
  }
  person(s,1.019*a,-6.038,0,'wave',white);
  person(s,3.781*a,-4.056,pi,'stand',blue);
  for(const k of sides) {
    side(s,k,-1.313,()=>art(s,0,2.041,.12,3.081,1.509));
    side(s,k,3.563,()=>s.sign(0,2.018,.13,3.651,.655,k===a?'Gather together':'Lunch club',p.base,white));
    plant(s,k*6.511,-5.653,1.829);
    for(let j=0;j<3;j++) {
      const z=-1.904+j*3.041;
      if (s.west) {
        // Round pedestal tables with alternating four-chair groups.
        for (const x of [2.148*k,5.287*k]){
          s.cyl(x,.037,z,.412,.074,p.base);
          s.cyl(x,.397,z,.096,.719,steel,'metal');
          s.cyl(x,.728,z,.834,.058,p.maple,'wood');
          s.block(x,z,1.481,1.481);
          for(let i=0;i<4;i++){
            const theta=i*pi/2+.328, u=x+1.129*Math.sin(theta), v=z+1.129*Math.cos(theta);
            chair(s,u,v,theta+pi,i%2===0?p.cap:p.trim);
            if(j===1 && k===-1 && Math.abs(x)<3 && i%2===0)
              person(s,u,v,theta+pi,'sit',i===0?green:red);
          }
          if(j!==2) tray(s,x+.197,.758,z+.222,k);
        }
      } else {
        const x=k*3.983;
        desk(s,x,z,4.262,1.087,0,p.maple);
        for(const m of sides) {
          bench(s,x,z+m*.876,4.173,0,p.trim);
          if(j===1 && k===1)
            person(s,x-.713,z+m*.876,m===1?pi:0,'sit',m===1?green:red);
          for(const r of sides) if(j===1 || m===k) tray(s,x+r*.69,.75,z+m*.277,k*r);
        }
      }
    }
  }
  s.view(0,5.672,0,-.081,1.566);
}

function readingLamp(s,x,z,p) {
  s.cyl(x,.778,z,.106,.056,grey,'metal');
  s.cyl(x,.958,z,.018,.318,steel,'metal');
  s.box(x,1.163,z,.424,.132,.157,p.trim);
  s.box(x,1.088,z,.369,.025,.112,'#f7e6a5',0,'glow');
}

function stacks(s,p) {
  s.floor='carpet';
  const a=p.hand;
  dado(s,p,.939);
  // Subject bays along the end wall, with two reading islands and angled
  // pockets on the West side. Every shelf carries its own colored bindings.
  for(const k of [-2,-1,0,1,2])
    books(s,1.901*k,-6.663,1.883,2.175);
  s.sign(0,2.707,-6.881,6.523,.603,p.name+'   /   Library',p.base,white);
  s.box(0,2.319,-6.866,6.523,.074,.067,p.gold);
  for(const k of sides) {
    side(s,k,-3.367,()=>notices(s,3.724,k===a?'Authors in focus':'Book club',p));
    side(s,k,3.127,()=>art(s,0,2.084,.13,3.412,1.233));
    const x=k*4.642, yaw=s.west?-k*.447:0;
    for(const j of sides){
      s.group(x,0,j*2.478,yaw,()=>{
        for (const m of sides) {
          const r=pi/2*m;
          books(s,.184*m,0,2.889,1.708,r);
          s.sign(.388*m,1.528,0,1.386,.218,
            k===a?(j===1?'Fiction':'Poetry'):(j===1?'Science':'History'),p.base,white,r);
        }
      });
    }
    plant(s,k*5.614,-5.664,1.638);
    plant(s,k*5.466,5.208,1.313);
    const u=k*2.265, v=s.west?k*1.732:0;
    const turn=s.west?-k*.084:0;
    s.group(u,0,v,turn,()=>{
      desk(s,0,0,1.514,3.616,0,p.maple);
      for(const j of [-1,0,1]) for(const m of sides) {
        const z=j*1.133;
        const yaw=-m*pi/2;
        chair(s,m*1.038,z,yaw,p.cap);
        if(j===0 && m===-k) person(s,m*1.038,z,yaw,'read',m>0?red:green);
        if(j===1 && m===k) {
          screen(s,m*.332,z,.75,m*pi/2);
          person(s,m*1.038,z,yaw,'type',blue);
        }
        if(j===-1) folio(s,m*.365,.75,z+.071,p.base,m*.211);
      }
      readingLamp(s,0,-.592,p);
      readingLamp(s,0,.575,p);
      pendant(s,0,0,2.317);
    });
  }
  person(s,-2.719*a,-5.837,pi,'reach',red);
  s.box(0,.004,0,1.314,.008,11.52,p.trim,0,'cloth');
  for(const k of sides) s.box(k*.571,.011,0,.032,.006,11.491,p.gold);
  s.view(0,5.452,0,-.099,1.621);
}

function office(s,p) {
  s.floor='carpet';
  const a=p.hand;
  dado(s,p,.847);
  const u=.673*a;
  s.box(u,1.496,-3.88,4.689,2.987,.101,p.base);
  // Oak wall slats flank a quiet reception sign.
  for(const k of sides) for(let i=0;i<7;i++)
    s.box(u+k*(1.82+i*.078),1.477,-3.794,.038,2.925,.087,p.maple,0,'wood');
  s.sign(u,2.222,-3.804,3.411,.432,p.name,p.base,white);
  s.box(u,1.93,-3.78,3.331,.038,.046,p.gold);
  s.sign(u,1.708,-3.804,2.265,.293,'Front office',p.base,p.gold);
  s.group(u,0,-1.673,0,()=>{
    const w=3.764;
    s.box(0,.377,0,w,.754,.918,p.maple,0,'wood');
    s.box(0,.78,0,w+.087,.052,.987,paper);
    s.box(0,.501,.497,w,.962,.087,p.trim);
    s.box(0,1.021,.458,w+.091,.078,.364,p.maple,0,'wood');
    s.box(0,.241,.556,w,.05,.047,p.gold);
    s.sign(0,.648,.565,1.946,.298,'Welcome',p.trim,white);
    s.block(0,.048,w+.081,1.166);
    chair(s,-1.448*a,-.893,.196*a,p.base);
    screen(s,.298*a,-.054,.806,pi);
    person(s,-.563*a,-.916,0,'wave',green);
    folio(s,-.739*a,.806,-.151,red,.093);
    plant(s,1.392*a,.451,.491,1.06);
    s.cyl(-1.412*a,1.124,.463,.055,.128,p.base);
    for(let j=-1;j<=1;j++) s.box(-1.412*a+j*.018,1.207,.462,.012,.133,.012,p.gold);
  });
  if(s.west) {
    s.group(-4.053,0,-1.974,pi/2,()=>{
      cabinets(s,2.694,p);
      folio(s,0,.81,0,blue);
      plant(s,.824,0,.763,.81);
    });
  } else {
    books(s,-3.186,-3.615,1.571,1.772);
    s.sign(-3.186,2.167,-3.859,1.813,.308,'Resources',p.base,white);
  }
  side(s,a,1.127,()=>{
    notices(s,3.541,'Campus calendar',p);
    bench(s,0,.643,2.824,0,p.maple);
    person(s,.615,.643,0,'read',red);
  });
  side(s,-a,.831,()=>{
    art(s,0,1.734,.131,2.387,1.031);
    for(const k of sides) chair(s,k*.787,.647,0,p.trim);
    desk(s,0,.671,.72,.588,0,p.maple);
    folio(s,0,.75,.671,p.base,.152);
  });
  plant(s,(s.west?3.147:3.648)*a,-3.209,1.689);
  plant(s,-3.689*a,2.983,1.413);
  for(const k of sides) pendant(s,u+k*1.213,-1.39,2.177);
  s.view(0,2.956,-.102*a,-.127,1.586);
}

const spaces = { classroom, hall, gym, cafeteria, stacks, office, lab };

export function furnish(s) {
  const p=palette(s.west);
  if (!s.west && s.name!=='Bentonville' && !/Bentonville High/i.test(s.name)) {
    Object.assign(p,{base:'#17403c',trim:'#437367',gold:'#ebba65',name:'School',team:'OUR TEAM',short:'TEAM'});
  }
  spaces[s.kind](s,p);
}
