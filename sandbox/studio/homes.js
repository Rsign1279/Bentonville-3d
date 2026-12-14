// Original domestic vignettes. Furniture, finishes and activities illustrate a
// possible use of each envelope, without inferring a resident's actual home.
import {art, books, chair, desk, monitor, pendant, person, plant} from './kit.js';

const palettes = [
  // upholstery, accent, light textile, joinery, painted panel, plaster
  ['#2b6465','#d78b49','#f4e3bb','#ac7047','#89aea3','#f0eadd'],
  ['#9f5340','#397076','#f2dfc5','#88563f','#e8c69f','#f7ede1'],
  ['#566a47','#dca142','#f9e5c9','#bf895c','#bdc4ab','#f4eedf'],
  ['#2e465d','#c56647','#edddc4','#a97c57','#98adb3','#e7e6df'],
  ['#a37140','#2e6050','#f7e9d3','#c29366','#d4bca8','#eee8de'],
  ['#6f4751','#d49456','#e9dcc8','#855238','#a2aca0','#e9e3d9'],
];
const ink='#293338', dark='#51382e', oak='#c58f5c', brass='#c3985f', pine='#455e50';
const paper='#fff3d9', light='#ffe3a5', steel='#a1adb2', ivory='#eee6d8', clay='#c56946';
const half=Math.PI/2;

// Thin overlaid weaves. The contrasting border follows the rug at each length.
function kilim(s,p,x,z,w,d) {
  s.box(x,.006,z,w,.012,d,p.soft,0,'cloth');
  s.box(x,.014,z,w-.09,.005,d-.09,p.base,0,'cloth');
  const count = Math.floor(w/.19);
  for(const sign of [-1,1]) {
    for(const [shift,thick,color] of [[.09,.015,p.soft],[.14,.044,p.pop],[.29,.012,p.soft]])
      s.box(x,.018,z+sign*(d/2-shift),w-.11,.002,thick,color,0,'cloth');
    for(let i=0;i<count;i++)
      s.box(x+(i-(count-1)/2)*.19,.018,z+sign*(d/2-.222),.074,.002,.074,p.soft,.785,'cloth');
  }
}

function lamp(s,x,y,z) {
  s.cyl(x,y+.02,z,.105,.04,brass,'metal');
  s.cyl(x,y+.18,z,.017,.30,brass,'metal');
  s.ball(x,y+.134,z,.157,.18,.157,ivory);
  s.cyl(x,y+.355,z,.148,.215,light,'glow');
  for (const i of [.249,.461]) s.cyl(x,y+i,z,.15,.01,brass,'metal');
}

function cup(s,p,x,y,z) {
  s.cyl(x,y+.048,z,.044,.096,p.pop);
  s.cyl(x,y+.096,z,.036,.002,dark);
  s.cyl(x,y+.051,z,.056,.038,p.pop);
  s.box(x+.052,y+.05,z,.04,.07,.012,p.pop);
}

function stack(s,p,x,y,z,n=3) {
  for(let i=0;i<n;i++) {
    const color=[p.pop,p.base,ivory,p.panel][i%4], a=.24*s.rand()-.12;
    s.box(x,y+i*.034+.017,z,.26,.034,.177,color,a);
    s.box(x,y+i*.034+.017,z+.006,.25,.021,.177,paper,a);
  }
}

function cabinet(s,p,x,z,w,h,rows=2,panels=2,color=p.wood) {
  const depth=.42, f=(h-.11)/rows;
  s.block(x,z,w,depth);
  s.box(x,.05,z,w-.1,.10,depth-.08,dark,0,'wood');
  s.box(x,h/2+.035,z,w-.02,h-.11,depth-.04,dark,0,'wood');
  s.box(x,h-.02,z,w,.04,depth+.03,p.wood,0,'wood');
  for(let i=0;i<panels;i++) for(let j=0;j<rows;j++) {
    const dx=x+w*((i+.5)/panels-.5), dy=.08+(j+.5)*f;
    s.box(dx,dy,z+.19,w/panels-.024,f-.015,.047,color,0,'wood');
    s.box(dx,dy+.04,z+.224,.126,.016,.028,brass,0,'metal');
  }
}

function sofa(s,p,x,z,w,seats=3) {
  s.block(x,z,w,.92);
  for(const xx of [-1,1]) for(const zz of [-1,1])
    s.cyl(x+xx*(w/2-.12),.076,z+zz*.33,.045,.152,dark,'wood');
  s.box(x,.197,z,w-.04,.11,.88,p.wood,0,'wood');
  s.box(x,.52,z-.368,w,.69,.18,p.base,0,'cloth');
  const unit=(w-.28)/seats;
  for(let i=0;i<seats;i++) {
    const X=x+unit*(i-(seats-1)/2);
    s.box(X,.347,z+.082,unit-.012,.19,.71,p.base,0,'cloth');
    s.box(X,.683,z-.245,unit-.015,.53,.176,p.base,0,'cloth');
    s.box(X,.398,z+.44,unit-.03,.011,.012,p.panel,0,'cloth');
    s.box(X,.89,z-.154,unit-.028,.012,.012,p.panel,0,'cloth');
  }
  for(const sign of [-1,1]) {
    s.box(x+sign*(w/2-.07),.454,z+.01,.14,.49,.91,p.base,0,'cloth');
    if(seats===1) continue;
    const xx=x+sign*(w/2-.37), a=-sign*.26;
    s.box(xx,.635,z+.029,.407,.403,.188,sign===1?p.pop:p.soft,a,'cloth');
    s.ball(xx+Math.sin(a)*.097,.635,z+.029+Math.cos(a)*.097,.028,.028,.021,p.base,a);
  }
}

function coffeeTable(s,p,x,z) {
  s.block(x,z,1.18,.65);
  const w=1.18, d=.65;
  for(const xx of [-1,1])for(const zz of [-1,1])
    s.rod(x+xx*.46,.022,z+zz*.24,x+xx*.39,.355,z+zz*.195,.029,dark,'wood');
  s.box(x,.381,z,w,.064,d,p.wood,0,'wood');
  stack(s,p,x-.31,.413,z+.04,2);
  cup(s,p,x+.25,.413,z-.13);
  s.cyl(x+.39,.419,z+.13,.072,.012,brass,'metal');
  s.ball(x+.39,.47,z+.13,.082,.092,.082,ivory);
}

function printShelf(s,p,x,z,w,y) {
  s.box(x,y,z,w,.05,.2,p.wood,0,'wood');
  for(const side of [-1,1]) {
    const xx=x+side*w*.31;
    s.box(xx,y-.097,z-.068,.032,.15,.025,brass,0,'metal');
    s.rod(xx,y-.16,z-.068,xx,y-.026,z+.07,.011,brass,'metal');
  }
  s.sign(x-.08*w,y+.215,z-.024,w*.41,.38,'OZARK\nTRAILS',p.base,p.soft);
  stack(s,p,x-w*.38,y+.025,z,3);
  plant(s,x+.33*w,z,.42,y+.025);
}

function living(s,p) {
  const side=s.rand()>.5?1:-1;
  s.wall=p.wall;
  s.floor='wood';
  s.box(0,1.35,-2.769,3.98,2.69,.042,p.panel);
  for (const k of [-1,1]) for(let j=0;j<7;j++)
    s.box(k*(1.447+.081*j),1.35,-2.72,.047,2.69,.064,p.wood,0,'wood');
  if(s.rand()<.5) {
    for (const i of [-1,0,1]) art(s,.82*i,1.677,-2.676,.724,1.044);
  } else {
    art(s,0,1.679,-2.676,1.81,1.031);
    for (const k of [-1,1]) {
      s.box(k*1.19,1.67,-2.69,.056,.48,.102,brass,0,'metal');
      s.ball(k*1.19,1.704,-2.577,.18,.18,.18,light,0,'glow');
    }
  }
  sofa(s,p,0,-2.194,2.66);
  kilim(s,p,0,-.64,3.33,2.125);
  coffeeTable(s,p,0,-.909);
  // A low companion chair faces the long side of the reading table.
  const a=-side*1.03;
  s.group(side*1.447,0,-.617,a,()=>{
    sofa(s,p,0,0,.924,1);
    person(s,0,.175,0,'read',p.pop);
  });
  cabinet(s,p,side*1.723,-2.412,.619,.592,2,1);
  lamp(s,side*1.723,.592,-2.412);
  plant(s,-side*2.04,-2.035,1.649);
  books(s,side*2.541,-.735,1.886,2.072,-side*half);
  s.group(-side*2.46,0,.049,side*half,()=>{
    cabinet(s,p,0,0,1.94,.78,2,3);
    stack(s,p,-.586,.78,.03);
    plant(s,.617,0,.569,.78);
    art(s,0,1.735,-.235,.86,.906);
    // Record player on a timber console.
    s.box(0,.832,0,.503,.104,.367,ink);
    s.cyl(-.038,.894,0,.152,.02,'#161922');
    s.cyl(-.038,.906,0,.045,.004,p.pop);
    s.rod(.185,.93,-.13,.065,.926,.063,.009,brass,'metal');
    s.box(.06,.921,.066,.027,.029,.039,steel);
  });
  // A handmade placard is attached to the wall, away from the main artwork.
  s.sign(-side*2.767,1.49,-1.29,.516,.251,'WELCOME',p.base,p.soft,side*half);
  plant(s,side*2.241,1.741,.953);
  pendant(s,0,-.894,2.145);
}

function shaker(s,x,y,z,w,h,p,pair) {
  // Stiles overlay the raised center of each painted door.
  const a=w/pair;
  for(let i=0;i<pair;i++) {
    const u=x+(i-(pair-1)/2)*a;
    s.box(u,y,z,a-.011,h-.012,.033,p.base);
    s.box(u,y,z+.019,a-.096,h-.097,.012,p.base);
    const pull=u+(i===0?1:-1)*(a/2-.044);
    s.box(pull,y,z+.039,.016,.155,.038,brass,0,'metal');
  }
}

function kitchen(s,p){
  s.floor='tile';
  s.wall=p.wall;
  // A 3 m fitted run, stone worktop and backlit ceramic splash wall.
  s.block(-.475,-2.024,3.116,.654);
  s.box(-.475,.05,-2.057,3,.1,.542,ink);
  s.box(-.475,.487,-2.043,3.088,.777,.572,p.wood,0,'wood');
  s.box(-.475,.906,-2.024,3.117,.06,.656,ivory,0,'tile');
  const tile=['#cedbd6','#a2bbb5','#dfe8e1','#e7e1ce'];
  for(let i=0;i<21;i++)for(let j=0;j<5;j++)
    s.box(-1.955+.148*i,1.001+.124*j,-2.355,.143,.119,.033,tile[Math.floor(s.rand()*tile.length)],0,'tile');
  for (const a of [-1.635,-.863,.681]) {
    shaker(s,a,.488,-1.739,.76,.734,p,2);
    s.box(a,1.976,-2.166,.761,.821,.35,p.base);
    shaker(s,a,1.976,-1.975,.764,.82,p,2);
    s.box(a,1.55,-2.018,.72,.022,.064,light,0,'glow');
  }
  // Oven with four burners, controls, door glazing and recirculating hood.
  s.box(-.091,.495,-1.73,.734,.75,.077,steel,0,'metal');
  s.box(-.091,.416,-1.683,.628,.474,.028,ink,0,'glass');
  s.box(-.091,.658,-1.633,.641,.036,.07,brass,0,'metal');
  for(let i=0;i<4;i++){
    s.box(-.35+.173*i,.79,-1.674,.045,.045,.046,ink);
    const x=-.091+(i%2-.5)*.302,z=-2.036+Math.floor(i/2)*.254-.127;
    s.cyl(x,.943,z,.116,.014,ink);
    s.cyl(x,.953,z,.084,.006,steel,'metal');
  }
  s.box(-.091,1.787,-2.092,.749,.145,.483,steel,0,'metal');
  s.box(-.091,2.27,-2.194,.371,.855,.323,steel,0,'metal');
  s.box(-.091,1.706,-2.013,.5,.024,.086,light,0,'glow');
  // Stainless sink, basin and arched tap.
  s.box(-1.36,.945,-2,.693,.02,.394,steel,0,'metal');
  s.box(-1.36,.957,-2,.621,.009,.324,ink);
  s.rod(-1.36,.934,-2.24,-1.36,1.291,-2.24,.02,steel,'metal');
  s.rod(-1.36,1.286,-2.24,-1.36,1.286,-2.047,.02,steel,'metal');
  s.rod(-1.36,1.286,-2.047,-1.36,1.213,-2.047,.02,steel,'metal');
  for(const [i,color] of [p.pop,ivory,clay].entries()){
    const h=.203-.025*i;
    s.cyl(.507+.146*i,.935+h/2,-2.222,.063,h,color);
    s.cyl(.507+.146*i,.952+h,-2.222,.067,.031,oak,'wood');
  }
  s.block(1.596,-1.996,.878,.745);
  s.box(1.596,1.045,-2.018,.893,2.09,.675,steel,0,'metal');
  for(const [h,y] of [[.672,.385],[1.31,1.399]]) {
    s.box(1.596,y,-1.644,.893,h,.071,ivory);
    s.box(1.218,y,-1.567,.031,h*.46,.083,brass,0,'metal');
  }
  s.sign(1.635,1.516,-1.581,.428,.275,'FARMERS\nMARKET',p.pop,paper);
  // Island with an open channel between the counter and sink.
  const x=.248,z=-.245;
  s.block(x,z,1.91,.836);
  s.box(x,.452,z-.06,1.802,.904,.624,p.base);
  s.box(x,.934,z,1.91,.061,.836,ivory,0,'tile');
  for(let i=-9;i<=9;i++)s.box(x+.092*i,.497,z+.266,.031,.805,.029,p.wood,0,'wood');
  s.box(x-.42,.979,z,.435,.029,.303,p.wood,0,'wood');
  for(let i=0;i<5;i++)
    s.ball(x-.557+i*.069,1.04,z+(i%2-.5)*.105,.105,.10,.106,[clay,'#efb841','#8eaa56'][i%3]);
  cup(s,p,.625,.965,-.395);
  for (const i of [-1,1]){
    const xx=x+i*.462;
    s.cyl(xx,.64,z+.629,.185,.064,p.wood,'wood');
    s.cyl(xx,.059,z+.629,.18,.08,ink,'metal');
    s.cyl(xx,.336,z+.629,.035,.565,brass,'metal');
    s.block(xx,z+.629,.365,.365);
    pendant(s,xx,z,2.025);
  }
  person(s,-.501,-1.195,.16,'wave',p.pop);
  s.view(-.239,1.99,-.061,-.148,1.593);
  plant(s,-1.859,.756,1.024);
  art(s,-2.131,1.515,-.521,.687,.895,half);
  s.group(1.983,0,.102,-half,()=>printShelf(s,p,0,0,1.591,1.443));
}

function bedroom(s,p) {
  s.floor=s.rand()>.45?'carpet':'wood';
  s.wall=p.wall;
  const side=s.rand()>.5?1:-1;
  s.box(0,1.04,-2.364,3.745,2.06,.043,p.panel);
  s.box(0,2.061,-2.321,3.786,.055,.062,p.wood,0,'wood');
  s.block(0,-1.208,1.795,2.221);
  for(const i of [-1,1]) for(const k of [-1,1])
    s.box(i*.774,.11,-1.21+k*.906,.088,.22,.085,dark,0,'wood');
  s.box(0,.279,-1.21,1.794,.256,2.204,p.wood,0,'wood');
  s.box(0,.69,-2.211,1.797,1,.169,p.wood,0,'wood');
  for(let i=-3;i<=3;i++)
    s.box(i*.236,.829,-2.129,.218,.578,.047,p.base,0,'cloth');
  s.box(0,.49,-1.171,1.688,.22,1.997,ivory,0,'cloth');
  s.box(0,.589,-.957,1.701,.119,1.624,p.soft,0,'cloth');
  s.box(0,.621,-1.51,1.705,.113,.265,ivory,0,'cloth');
  for(const i of [-1,1]){
    s.ball(i*.41,.681,-1.895,.767,.223,.468,paper,.055*i,'cloth');
    s.box(i*.851,.486,-.957,.047,.328,1.623,p.soft,0,'cloth');
    cabinet(s,p,i*1.311,-2.041,.591,.633,2,1);
    lamp(s,1.311*i,.633,-2.041);
    if(s.rand()>.5) art(s,i*1.306,1.604,-2.263,.364,.456);
  }
  s.box(0,.651,-.553,1.758,.036,.597,p.pop,0,'cloth');
  for(let i=-1;i<=1;i++) {
    for(const k of [-1,1]) s.box(0,.672,-.553+k*.207+.031*i,1.753,.007,.015,p.soft,0,'cloth');
  }
  art(s,0,1.634,-2.244,1.096,.652);
  kilim(s,p,0,.478,2.66,.97);
  s.group(-side*1.79,0,-.161,side*half,()=>{
    cabinet(s,p,0,0,1.42,.949,3,2);
    plant(s,-.436,0,.521,.949);
    stack(s,p,.408,.949,.017);
    s.box(0,1.697,-.209,.762,1.151,.121,p.wood,0,'wood');
    s.box(0,1.697,-.143,.686,1.092,.021,'#aebfc0',0,'glass');
    s.sign(-.23,1.378,-.112,.218,.143,'SMILE',p.pop,paper);
  });
  const x=side*1.57,z=.428,a=-side*1.243;
  chair(s,x,z,a,p.base);
  person(s,x,z,a,'read',p.pop);
  plant(s,side*1.683,-.814,.906);
  art(s,side*2.038,1.789,.068,.748,.796,-side*half);
  pendant(s,0,.374,2.048);
  s.view(-side*.073,2.054,-side*.018,-.153,1.588);
}

function loft(s,p) {
  s.floor='wood';
  s.wall=p.wall;
  // A convertible daybed with pull-out storage opposite a tiny galley.
  const side=s.rand()>.5?1:-1;
  sofa(s,p,0,-1.661,2.195,2);
  for(const i of [-1,1]){
    s.box(i*.493,.166,-1.223,.937,.201,.062,p.wood,0,'wood');
    s.box(i*.493,.188,-1.184,.126,.018,.019,brass,0,'metal');
  }
  printShelf(s,p,0,-2.077,2.012,1.528);
  plant(s,1.469,-1.704,1.159);
  lamp(s,-1.469,.52,-1.704);
  cabinet(s,p,-1.469,-1.704,.485,.52,1,1);
  s.group(side*1.578,0,.227,-side*half,()=>{
    cabinet(s,p,0,0,1.728,.904,1,3,p.base);
    s.box(0,.922,0,1.781,.053,.525,ivory,0,'tile');
    s.box(-.378,.952,0,.644,.015,.347,ink);
    for (const i of [-1,1]) s.cyl(-.378+i*.162,.963,0,.092,.016,steel,'metal');
    cup(s,p,.63,.95,.064);
    for(let i=-1;i<=1;i++){
      s.box(i*.562,1.797,-.092,.562,.558,.302,p.base);
      shaker(s,i*.562,1.797,.072,.563,.561,p,1);
      s.box(i*.562,1.51,-.053,.537,.023,.071,light,0,'glow');
    }
  });
  s.group(-side*1.474,0,.292,side*half,()=>{
    desk(s,0,0,1.082,.523,0,p.wood);
    stack(s,p,.302,.751,-.061,2);
    cup(s,p,-.279,.751,.032);
    const a=Math.PI+.455;
    chair(s,-.039,.574,a,p.pop);
    person(s,-.039,.574,a,'sit',p.base);
    art(s,0,1.435,-.326,.71,.746);
  });
  kilim(s,p,0,-.663,1.72,.813);
  pendant(s,0,-.254,1.942);
  s.view(side*.234,1.906,side*.153,-.164,1.505);
}

function nook(s,p){
  s.wall=p.wall;
  s.floor='wood';
  desk(s,-.218,-1.084,1.746,.691,0,p.wood);
  monitor(s,-.21,-1.181);
  plant(s,-.881,-1.148,.563,.75);
  stack(s,p,.34,.75,-1.159);
  cup(s,p,.346,.75,-.897);
  chair(s,-.217,-.538,Math.PI,p.base);
  person(s,-.217,-.538,Math.PI,'type',p.pop);
  const w=1.714;
  s.box(-.221,1.675,-1.447,w,.804,.059,p.panel);
  art(s,-.619,1.663,-1.345,.724,.671);
  s.sign(.138,1.719,-1.376,.652,.378,'FIELD NOTES',p.base,p.soft);
  for(const k of [-1,1])
    s.box(.143+k*.135,1.428,-1.38,.202,.132,.021,k<0?ivory:p.pop,-k*.01);
  books(s,.99,-1.213,.541,1.904);
  art(s,-1.303,1.398,.023,.461,.679,half);
  s.view(.149,1.105,.121,-.126,1.439);
}

function shed(s,p){
  s.wall='#cfd2c5';
  s.floor='concrete';
  // Bench, pegboard, seedlings, hand trowel and paper packets.
  cabinet(s,p,-.243,-1.143,1.655,.878,2,3,p.wood);
  s.box(-.243,.894,-1.143,1.727,.058,.578,oak,0,'wood');
  s.box(-.243,1.547,-1.433,1.721,1.067,.061,pine,0,'wood');
  for(let i=0;i<16;i++)for(let j=0;j<7;j++)
    s.box(i*.101-.995,1.187+j*.114,-1.401,.013,.013,.006,ink);
  s.sign(-.243,1.894,-1.379,.842,.212,'POTTING BENCH',p.soft,pine);
  for(let i=0;i<3;i++){
    s.box(.058+i*.153,1.515,-1.365,.131,.196,.026,[p.pop,p.soft,clay][i]);
    s.cyl(.058+i*.153,1.626,-1.365,.018,.044,brass);
    plant(s,-.875+.223*i,-1.149,.441+.061*i,.923);
  }
  s.box(-.783,1.531,-1.345,.058,.251,.058,oak,0,'wood');
  s.ball(-.783,1.344,-1.345,.118,.204,.036,steel,0,'metal');
  const cx=.24;
  for(let i=0;i<4;i++) {
    s.cyl(cx,1.008+.043*i,-1.218,.092,.153,clay);
    s.cyl(cx,1.079+.043*i,-1.218,.108,.033,p.pop);
  }
  s.cyl(cx,1.226,-1.218,.091,.008,dark);
  // Three labelled bins on an open utility rack.
  s.group(.978,0,-.449,-half,()=>{
    s.block(0,0,1.659,.429);
    for(const x of [-.777,.777])for(const z of [-.172,.172])
      s.box(x,.954,z,.047,1.908,.052,ink,0,'metal');
    for(let i=0;i<4;i++) {
      const y=.142+i*.536;
      s.box(0,y,0,1.654,.044,.448,oak,0,'wood');
      if(i===3) continue;
      s.box(0,y+.198,0,1.259,.352,.388,[p.base,p.pop,pine][i]);
      s.box(0,y+.397,0,1.299,.046,.415,ivory);
      s.sign(0,y+.193,.214,.381,.156,['POTS','SOIL','SEEDS'][i],paper,ink);
    }
  });
  person(s,-.665,-.100,.67,'carry',p.base);
  s.view(.155,1.072,.091,-.117,1.435);
}

function micro(s,p) {
  // Even the smallest outbuilding has a compact seat and workspace.
  s.floor='wood';
  s.wall=p.wall;
  const side=s.rand()>.5?1:-1;
  const x=-side*.289,z=-.511,a=side*.272;
  chair(s,x,z,a,p.base);
  person(s,x,z,a,'read',p.pop);
  cabinet(s,p,side*.416,-.534,.44,.615,2,1);
  lamp(s,side*.416,.615,-.534);
  art(s,x,1.682,-.833,.655,.54);
  s.sign(side*.417,1.533,-.853,.464,.28,'BOOK\nNOOK',p.base,p.soft);
  s.view(.007*side,.651,side*.041,-.212,1.253);
}

const scenes={living,kitchen,bedroom,loft,nook,shed,micro};
export function furnish(s){
  const [base,pop,soft,wood,panel,wall]=palettes[Math.floor(s.rand()*palettes.length)];
  scenes[s.kind](s,{base,pop,soft,wood,panel,wall});
}
