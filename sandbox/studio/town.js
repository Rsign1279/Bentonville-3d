// Original, illustrative interiors in local metres. The south end is the approach.
// All the lettering and art below describe the exhibits in these designs.
import { art, bench, books, chair, desk, pendant, person, plant } from './kit.js';

const PI=Math.PI, Q=PI/2;
const ink='#233239', steel='#7e9396', nickel='#becac5', brass='#c89956',
  cream='#f4e9ce', snow='#fff9ea', pine='#c28b56', walnut='#76412b', oak='#d1a367',
  tide='#28646b', spruce='#244d46', brick='#b24231', mango='#e39e39', clay='#c66447',
  mint='#91bda2', denim='#315572', marine='#174561', seal='#243644', rubber='#21262a',
  lemon='#f8ce58', teal='#18999e', red='#ea5e41', sky='#86cbdf';

function mat(s,x,z,w,d,col) {
  s.box(x,.008,z,w,.016,d,col,0,'cloth');
  for(const i of [-1,1])s.box(x,.018,z+i*(d*.5-.09),w-.14,.004,.023,cream);
}

// Oriented along X, front at +Z. The flutes, reveal and metal pulls break up long spans.
function joinery(s,x,z,w,d,h,color,fluted=false,top=snow) {
  s.block(x,z,w,d);
  s.box(x,.059,z,w-.13,.118,d-.1,ink);
  s.box(x,(h+.058)/2,z,w-.065,h-.171,d-.08,color,0,fluted?'wood':'plain');
  s.box(x,h-.031,z,w,.062,d,top,0,top===oak?'wood':'plain');
  const n=Math.ceil(w/(fluted?.105:.56)),step=(w-.11)/n;
  for(let j=0;j<n;j++){
    const u=x+(j-.5*(n-1))*step;
    s.box(u,(h+.053)/2,z+d/2-.038,fluted?.038:step-.014,h-.21,.038,color,0,fluted?'wood':'plain');
    if(!fluted)s.box(u,h-.19,z+d/2-.009,.15,.02,.034,brass,0,'metal');
  }
}
function mug(s,x,y,z,c=snow) {
  s.cyl(x,y+.055,z,.051,.11,c);
  s.cyl(x,y+.111,z,.044,.004,walnut);
  s.rod(x+.046,y+.024,z,x+.074,y+.06,z,.009,c);
  s.rod(x+.074,y+.06,z,x+.046,y+.094,z,.009,c);
}
function screen(s,x,y,z) {
  s.box(x,y+.014,z,.25,.028,.18,steel,0,'metal');
  s.box(x,y+.13,z,.065,.24,.049,steel,0,'metal');
  s.box(x,y+.327,z,.605,.372,.052,ink);
  s.box(x,y+.327,z+.027,.565,.324,.009,'#568798',0,'glass');
  s.box(x-.16,y+.33,z+.033,.199,.265,.005,cream);
  for(let i=0;i<4;i++)s.box(x+.07+.05*i,y+.228+i*.027,z+.034,.032,.07+i*.054,.005,i===3?mango:mint);
  s.box(x,y+.016,z+.209,.42,.032,.145,ink);
}
function lamps(s,x,z,n,step,bottom=2.16) {
  for(let i=0;i<n;i++)pendant(s,x+(i-(n-1)/2)*step,z,bottom);
}
function service(s,x,z) {
  s.box(x,.15,z,.28,.035,.21,ink);
  s.box(x,.245,z,.062,.18,.068,steel,0,'metal');
  s.box(x,.382,z,.386,.267,.062,ink);
  s.box(x,.382,z+.034,.35,.223,.012,'#569298',0,'glass');
  s.sign(x,.386,z+.048,.31,.078,'WELCOME',spruce,snow);
}
function cafe(s) {
  const color=[spruce,'#713d38',tide][Math.floor(s.rand()*3)];
  s.floor='tile'; s.wall='#ece1cd';
  s.box(0,1.55,-3.966,6.95,3.1,.065,color,0,'tile');
  s.box(0,2.852,-3.907,6.94,.06,.07,brass,0,'metal');
  s.box(0,2.811,-3.899,6.9,.025,.035,cream,0,'glow');
  // Three inset menu boards framed by walnut rails.
  for(let i=0;i<3;i++){
    const x=(i-1)*1.91;
    s.box(x,2.136,-3.898,1.83,1.1,.077,oak,0,'wood');
    s.sign(x,2.136,-3.851,1.75,1.018,['ESPRESSO\nCortado     Latte\nFlat white','COFFEE\nHouse roast\nCold brew','BAKERY\nRye     Brioche\nFruit tarts'][i],ink,cream);
  }
  joinery(s,0,-3.563,5.78,.64,.925,color);
  for(let i=0;i<8;i++){
    const x=(i<4?-2.53:1.7)+.278*(i%4);
    s.cyl(x,1.123,-3.563,.107,.396,i%2?cream:pine);
    s.cyl(x,1.331,-3.563,.111,.021,brass, 'metal');
    s.box(x,1.12,-3.456,.11,.086,.008,color);
  }
  for(let i=-1;i<2;i++){
    s.box(i*.52,1.11,-3.563,.38,.38,.32,steel,0,'metal');
    s.cyl(i*.52,1.371,-3.563,.118,.17,walnut); s.cyl(i*.52,1.469,-3.563,.12,.03,ink);
    s.box(i*.52,1.079,-3.385,.303,.224,.042,ink);
    s.cyl(i*.52,.998,-3.305,.066,.146,nickel,'metal');
  }
  joinery(s,-.32,-1.585,4.78,.8,1.02,pine,true);
  s.sign(.858,.65,-1.196,1.81,.43,'ORDER HERE',color,cream);
  // Milk wands and two group heads under the copper espresso hood.
  s.group(-1.9,1.02,-1.62,0,()=>{
    s.box(0,.04,0,1.06,.082,.594,nickel,0,'metal');
    s.box(0,.268,-.161,.984,.386,.257,ink);
    s.box(0,.438,0,1.047,.214,.55,'#bf7452',0,'metal');
    for(const i of [-1,1]){
      s.cyl(.217*i,.309,.085,.09,.084,steel,'metal');
      s.rod(.217*i,.291,.116,.217*i,.291,.292,.022,ink);
      s.rod(.421*i,.355,.125,.482*i,.131,.154,.013,nickel,'metal');
      mug(s,.217*i,.081,.107); mug(s,.217*i,.545,.071);
    }
    for(let j=-2;j<=2;j++)s.box(j*.102,.449,.278,.057,.033,.02,snow);
  });
  s.group(-.47,.887,-1.53,0,()=>service(s,0,0));
  // Open pastry rack with pastries on trays, not a solid glass block.
  for(let i=0;i<3;i++){
    const y=1.035+.183*i;
    s.box(1.105,y,-1.6,1.474,.03,.54,nickel,0,'metal');
    if(i!==2)for(let j=0;j<5;j++){
      const x=.573+.269*j;
      s.ball(x,y+.064,-1.536,.225,.112,.157,i?oak:pine);
      s.ball(x,y+.102,-1.536,.157,.053,.114,i?snow:brick);
    }
  }
  for(let i of [.405,1.805])for(let z of [-1.4,-1.8])s.cyl(i,1.227,z,.021,.408,brass,'metal');
  lamps(s,-.32,-1.6,3,1.64,2.534);
  person(s,.34,-2.62,.09,'wave',color);
  person(s,-.51,-.63,PI-.13,'stand',clay);
  for(const side of [-1,1]){
    const x=side*2.377;
    art(s,side*3.477,1.81,1.22,1.436,1.22,-side*Q);
    for(const z of [.18,2.275]){
      const c=x+side*.619;
      s.cyl(x,.365,z,.072,.715,ink,'metal'); s.cyl(x,.039,z,.315,.077,ink,'metal');
      s.cyl(x,.751,z,.419,.058,oak,'wood'); s.block(x,z,.77,.77);
      chair(s,c,z,-side*Q,color); chair(s,x-side*.588,z,side*Q,walnut);
      mug(s,x+.09,.78,z+.167);
      s.cyl(x,.858,z-.165,.059,.156,cream);s.ball(x,.982,z-.165,.151,.155,.153,mint,0,'leaf');
    }
    person(s,x+side*.619,.18,-side*Q,side===1?'read':'sit',side===1?brick:tide);
  }
  plant(s,2.963,-2.617,1.479);
  plant(s,-2.966,3.465,1.403);
  mat(s,0,3.346,1.785,.706,color);
}

function pack(s,x,y,z,tint) {
  s.box(x,y+.183,z,.29,.366,.179,tint,0,'cloth');
  s.ball(x,y+.36,z,.288,.179,.181,tint,0,'cloth');
  s.box(x,y+.157,z+.105,.256,.176,.059,tint,0,'cloth');
  s.box(x,y+.214,z+.136,.245,.014,.009,ink);
  s.box(x,y+.302,z+.095,.079,.05,.012,cream);
  s.box(x,y+.443,z,.097,.038,.044,ink);
}
function flask(s,x,y,z,c) {
  s.cyl(x,y+.139,z,.061,.278,c,'metal');
  s.cyl(x,y+.293,z,.056,.038,ink);s.cyl(x,y+.324,z,.032,.024,nickel,'metal');
}
function trailShelf(s,x,z,yaw) {
  s.group(x,0,z,yaw,()=>{
    s.block(0,0,2.11,.476);
    s.box(0,1.029,-.203,2.077,2.057,.052,'#b7a68e',0,'wood');
    for(const i of [-1,1])s.box(i*1.037,1.038,0,.045,2.076,.454,ink,0,'metal');
    for(let i=0;i<4;i++){
      const y=.207+i*.558;
      s.box(0,y,0,2.051,.049,.442,oak,0,'wood');
      for(let j=-2;j<=2;j++){
        const c=[denim,tide,clay,mango,spruce][(j+2+i)%5];
        if(i<3)pack(s,j*.39,y+.025,.034,c);
        else flask(s,j*.39,y+.025,.014,c);
      }
    }
  });
}
function shop(s) {
  s.wall='#f0e6d6'; s.floor='wood';
  s.box(0,1.48,-3.462,5.949,2.952,.073,spruce);
  s.sign(.51,2.177,-3.417,3.077,.59,'TRAIL GOODS',spruce,cream);
  s.sign(.51,1.677,-3.417,2.155,.186,'CAMP    /    HIKE    /    CYCLE',spruce,oak);
  for(let i=0;i<10;i++)s.box(-2.716+i*.177,1.478,-3.39,.063,2.936,.107,oak,0,'wood');
  trailShelf(s,-2.597,-.587,Q);
  trailShelf(s,2.597,-.587,-Q);
  for(let i of [-1,1])s.sign(i*2.991,2.546,-.587,1.481,.274,i<0?'DAY PACKS':'TRAIL KITS',ink,cream,-i*Q);
  joinery(s,.526,-1.753,2.444,.709,.982,tide,false,oak);
  s.group(.967,.849,-1.731,0,()=>service(s,0,0));
  person(s,.248,-2.646,0,'talk',brick);
  person(s,-1.459,-.568,-Q,'reach',marine);
  for(const side of [-1,1]) {
    const x=1.635*side;
    joinery(s,x,1.331,1.242,1.038,.778,walnut,false,oak);
    s.box(x,.888,1.066,1.157,.22,.352,pine,0,'wood');
    for(let j=-2;j<=2;j++){
      flask(s,x+j*.202,.998,1.071,[denim,brick,mango,mint,tide][j+2]);
      flask(s,x+j*.202,.778,1.605,side<0?tide:clay);
    }
    s.sign(x,.492,1.84,1.015,.191,side<0?'STAINLESS':'INSULATED',spruce,snow);
    pendant(s,x,1.339,2.173);
    art(s,side*2.977,1.74,1.486,1.315,1.178,-side*Q);
  }
  mat(s,0,2.771,1.76,.911,tide);
  plant(s,-2.458,-2.667,1.48); plant(s,2.476,2.796,1.356);
}

// The bridge galleries inspired these timber ribs. The exhibit and its artwork are original.
function gallery(s) {
  s.wall='#edeae2'; s.floor='wood';
  for(const z of [-5.8,-3.45,-1.1,1.25,3.6,5.95]){
    for(const f of [-1,1]){
      s.box(5.846*f,1.666,z,.234,3.332,.219,pine,0,'wood');
      s.rod(5.846*f,3.316,z,4.428*f,4.2,z,.121,pine,'wood');
      s.rod(4.428*f,4.2,z,2.669*f,4.625,z,.121,pine,'wood');
      s.rod(2.669*f,4.625,z,0,4.753,z,.121,pine,'wood');
    }
  }
  for(const f of [-1,1]) {
    const x=3.76*f;
    s.box(x,4.12,0,.075,.075,12.887,seal,0,'metal');
    for(let i=-2;i<=2;i++){
      s.rod(x,4.134,i*2.257,x+.194*f,3.883,i*2.257,.071,ink);
      s.ball(x+.194*f,3.883,i*2.257,.121,.109,.12,snow,0,'glow');
    }
    for(let i=-2;i<=2;i++){
      const z=i*2.352+.067;
      art(s,f*5.977,1.809,z,i%2===0?1.58:1.361,i%2===0?1.293:1.916,-f*Q);
      s.sign(f*5.991,1.33,z+f*.914,.237,.115,'STUDY 0'+(i+3),cream,ink,-f*Q);
    }
  }
  s.box(0,2.44,-6.443,11.404,4.836,.09,'#38565c');
  s.sign(0,3.634,-6.389,3.847,.433,'OZARK LIGHT','#38565c',snow);
  // Layered relief panorama in sunset tones.
  s.box(0,1.965,-6.352,5.537,2.385,.094,brass,0,'metal');
  s.box(0,1.965,-6.288,5.362,2.242,.045,'#f0ba82');
  s.ball(-.61,2.351,-6.248,.897,.897,.082,snow,0);
  for(let i=0;i<55;i++){
    const u=(i-27)*.097;
    for(let j=0;j<3;j++){
      const h=1.237-.278*j+.255*Math.sin(u*2.132-j)+.23*Math.cos(u*4.22+j);
      s.box(u,.862+h/2,-6.25+j*.018,.096,h,.045,[clay,tide,marine][j]);
    }
    s.box(u,.931,-6.182,.096,.087+.038*Math.sin(i),.025,i%5?sky:mint);
  }
  s.sign(3.165,1.39,-6.389,.503,.213,'DUSK\nTimber relief',cream,ink);
  for(const i of [-1,1]) {
    const x=i*2.435,z=i*1.334-.273;
    s.cyl(x,.393,z,.697,.786,'#ede6d6'); s.block(x,z,1.356,1.356);
    s.cyl(x,.814,z,.681,.056,walnut,'wood');
    if(i===1){
      // A family of twisted fins forming a wave.
      for(let j=0;j<19;j++)s.box(x,.881+j*.078,z,1.148,.08,.235,j%3?clay:brass,j*.171,'metal');
    }else{
      for(let j=0;j<14;j++){
        const a=j*PI/7;
        s.rod(x+.334*Math.cos(a),.831,z+.334*Math.sin(a), x+.462*Math.cos(a+2.37),2.336,z+.462*Math.sin(a+2.37),.053,j%2?mint:brass,'metal');
      }
      s.ball(x,1.613,z,.59,.631,.59,brick,0,'metal');
    }
    s.sign(x,.532,z+.711,.366,.154,i===1?'TORSION':'ORBIT',ink,cream);
  }
  bench(s,-1.411,2.038,2.403,PI,walnut);
  person(s,-1.515,2.038,PI,'sit',tide);
  person(s,-3.795,-1.975,-Q,'stand',clay);
  person(s,1.061,-4.758,PI+.299,'stand',spruce);
  person(s,4.583,2.464,Q,'stand',denim);
  s.view(0,4.924,0,-.044);
}

function canopy(s,x,z,w,color,y=2.44) {
  const n=19;
  for(let i=0;i<n;i++){
    const c=i%2?cream:color,u=x+w*((i+.5)/n-.5);
    s.box(u,y,z,w/n,.078,.811,c);
    s.box(u,y-.109,z+.388,w/n,.174,.042,c,0,'cloth');
    s.ball(u,y-.186,z+.388,w/n,.139,.042,c,0,'cloth');
  }
  for(const sign of [-1,1])s.cyl(x+sign*(w*.5-.057),y/2,z-.3,.027,y,walnut,'wood');
}

function exhibit(s) {
  s.wall='#f4dfbc';s.floor='wood';
  const historic=/walmart|walton/i.test(s.name);
  const main=historic?'WALTON’S   5-10':'THE GENERAL STORE';
  s.box(0,1.624,-4.462,7.955,3.247,.069,cream);
  s.sign(0,2.877,-4.419,4.844,.601,main,cream,brick);
  canopy(s,0,-3.964,6.469,brick,2.465);
  for(const sign of [-1,1]){
    const x=sign*2.089;
    s.box(x,1.114,-4.247,1.907,2.215,.08,spruce);
    for(const side of [-1,1])s.box(x+side*.946,1.111,-4.109,.058,2.221,.377,walnut,0,'wood');
    for(let i=0;i<4;i++){
      const y=.407+.481*i;
      s.box(x,y,-4.102,1.902,.043,.397,pine,0,'wood');
      for(let j=0;j<8;j++){
        const u=x+.207*(j-3.5);
        const color=[brick,tide,mango,sky][(Math.floor(j/2)+i)%4];
        if(i%2) {
          s.box(u,y+.168,-4.061,.169,.293,.162,color);
          s.box(u,y+.181,-3.977,.135,.045,.01,snow);
        }else{
          s.cyl(u,y+.136,-4.083,.08,.229,color);
          s.cyl(u,y+.26,-4.083,.085,.02,brass,'metal');
        }
      }
    }
  }
  s.box(0,1.084,-4.305,1.68,2.166,.118,brick);
  for(const side of [-1,1]){
    s.box(.407*side,1.327,-4.227,.723,1.311,.043,seal,0,'glass');
    s.box(.108*side,1.031,-4.168,.038,.368,.087,brass,0,'metal');
  }
  joinery(s,-.436,-2.086,4.039,.784,.981,walnut,true,oak);
  // Antique till, hand-keyed register with brass buttons.
  s.group(-.436,.981,-2.109,0,()=>{
    s.box(0,.062,0,.692,.124,.459,ink);
    s.box(0,.21,-.08,.618,.261,.279,brass,0,'metal');
    s.cyl(0,.397,-.062,.052,.193,brass,'metal');
    s.sign(0,.533,-.062,.442,.186,'0.10',ink,cream);
    for(let i=-3;i<=3;i++)for(let j=0;j<2;j++)s.cyl(.079*i,.137+j*.015,.111+j*.079,.026,.067,snow);
  });
  for(let i=0;i<3;i++)s.cyl(-1.461+i*.236,1.121,-2.034,.089,.28,[tide,brick,pine][i]);
  s.sign(-.44,.579,-1.704,2.063,.265,'THE FIVE AND DIME',brick,snow);
  person(s,.557,-3.064,.175,'wave',spruce);
  for(const i of [-1,1]){
    art(s,i*3.977,1.855,-.684,2.118,1.636,-i*Q);
    s.sign(i*3.991,1.946,2.011,1.938,.433,i<0?'LOCAL HISTORY':'LIFE IN TOWN',brick,cream,-i*Q);
    joinery(s,i*2.28,1.135,1.773,.911,.778,pine,false,oak);
    // Raised scale town facades and street.
    for(let j=-2;j<=2;j++){
      const c=[denim,clay,cream,brick,spruce][j+2], x=i*2.28+j*.317, h=.297+.095*(j%2);
      s.box(x,.778+h/2,1.076,.307,h,.346,c);
      s.box(x,.798+h,1.076,.307,.041,.388,walnut);
      for(const dir of [-1,1])s.box(x+dir*.081,.854,1.25,.085,.118,.016,ink);
    }
    s.sign(i*2.28,.539,1.607,1.394,.202,i<0?'MAIN STREET':'THE SQUARE',spruce,cream);
    pendant(s,i*2.28,1.135,2.166);
  }
  person(s,-1.508,-.273,PI,'stand',denim);
  person(s,2.336,2.305,PI-.118,'talk',tide);
}

function cart(s,x,z) {
  s.group(x,0,z,0,()=>{
    s.block(0,0,1.085,.517);
    for(const i of [-1,1])for(const dir of [-1,1])
      s.rod(i*.421,.077,dir*.186-.042,i*.421,.077,dir*.186+.042,.077,rubber);
    s.box(0,.508,0,1.027,.734,.473,brick,0,'metal');
    for(let i=0;i<5;i++){
      s.box(0,.252+.131*i,.241,.947,.114,.026,red);
      s.box(0,.291+.131*i,.264,.862,.018,.033,nickel,0,'metal');
    }
    s.box(0,.893,0,1.085,.057,.519,ink);
    for(let i=0;i<3;i++){
      s.cyl(.384-.168*i,1.044,-.051,.062,.245,i===0?denim:snow);
      s.cyl(.384-.168*i,1.184,-.051,.048,.034,steel);
    }
  });
}
function garage(s) {
  s.floor='concrete';s.wall='#e2e1d6';
  for(let i of [-1,1]){
    s.box(i*2.471,.509,0,.046,1.018,5.924,steel);
    s.box(i*2.459,1.072,0,.069,.108,5.962,mango);
    s.box(i*2.468,1.162,0,.073,.048,5.962,ink);
  }
  // Sectional door and its upper row of lights.
  s.box(-.957,1.18,-2.956,2.892,2.36,.068,ink);
  for(let j=0;j<6;j++)s.box(-.957,.216+j*.38,-2.898,2.813,.359,.069,nickel);
  for(let j=0;j<5;j++)s.box(-2.038+.54*j,2.105,-2.846,.416,.189,.043,'#b3d9db',0,'glass');
  for(let i of [-1,1])s.box(-.957+i*1.441,2.461,-.997,.036,.052,4.006,steel,0,'metal');
  s.sign(1.463,2.155,-2.991,1.643,.409,'BIKE CARE',ink,lemon);
  cart(s,1.085,-2.334);
  s.box(0,.012,0,.051,.024,5.919,lemon);
  const paint=[tide,denim,brick,steel][Math.floor(s.rand()*4)];
  s.group(-1.16,0,-.351,0,()=>{
    s.block(0,0,1.864,4.173);
    s.box(0,.516,0,1.75,.625,3.542,paint,0,'metal');
    s.ball(0,.651,.035,1.87,.764,4.172,paint,0,'metal');
    s.box(0,.695,1.727,1.654,.368,.512,paint,0,'metal');
    s.ball(0,.965,-.133,1.705,1.065,3.042,seal,0,'glass');
    s.ball(0,1.361,-.283,1.64,.341,1.855,paint,0,'metal');
    s.box(0,.44,1.959,1.624,.221,.154,rubber);
    s.box(0,.649,1.996,.834,.286,.072,ink);
    for(let k=0;k<4;k++)s.box(0,.562+k*.061,2.033,.81,.018,.016,steel);
    for(const side of [-1,1]){
      s.ball(side*.605,.762,1.959,.377,.163,.156,cream,0,'glass');
      s.box(side*.851,.935,.844,.186,.116,.127,paint,0,'metal');
      for(const z of [-1.235,1.228]){
        s.rod(side*.796,.318,z,side*.935,.318,z,.318,rubber);
        s.rod(side*.931,.318,z,side*.946,.318,z,.188,nickel,'metal');
        s.rod(side*.932,.318,z,side*.951,.318,z,.061,ink);
      }
    }
  });
  // Repair stand and metal bicycle. Short closed chords form each rim.
  s.group(2.154,0,.602,-Q,()=>{
    s.block(0,0,1.914,.523);
    s.cyl(0,.535,-.076,.046,1.07,ink,'metal');
    s.box(0,.039,-.075,.766,.078,.368,ink);
    for(let x of [-.56,.56]){
      for(let k=0;k<20;k++){
        const a=k*PI/10,b=(k+1)*PI/10;
        const px=x+Math.cos(a)*.328,py=.586+Math.sin(a)*.328;
        s.rod(px,py,0,x+Math.cos(b)*.328,.586+Math.sin(b)*.328,0,.028,rubber);
        if(k%2===0)s.rod(px,py,0,x,.586,0,.006,nickel,'metal');
      }
      s.rod(x,.586,0,Math.sign(x)*.294,1.216,0,.024,mango);
      s.rod(-.1,.586,0,Math.sign(x)*.316,1.069,0,.031,mango);
    }
    s.rod(-.296,1.117,0,.303,1.117,0,.027,mango);
    s.rod(-.56,.586,0,-.1,.586,0,.022,mango);
    s.rod(.293,1.213,-.208,.293,1.213,.208,.023,rubber);
    s.ball(-.296,1.245,0,.267,.089,.181,rubber);
  });
  person(s,1.384,.05,.874,'stand',spruce);
  s.view(.436,2.397,.152,-.172);
}

function hangar(s) {
  s.floor='concrete';s.wall='#c3cdca';
  // Light civilian plane, elliptical fairings, high wings and fixed tricycle gear.
  s.group(-1.103,0,-1.853,-.284,()=>{
    s.block(0,-.78,1.565,7.451);
    s.block(0,.374,10.036,1.416);
    s.block(0,-3.571,3.607,.879);
    s.ball(0,1.333,.277,1.338,1.327,4.412,snow,0,'metal');
    s.ball(0,1.302,-1.748,.889,.804,5.983,snow,0,'metal');
    s.ball(0,1.968,.247,1.424,.901,2.208,marine,0,'glass');
    s.box(0,2.303,.338,9.947,.194,1.334,snow,0,'metal');
    s.box(0,2.342,.922,10.024,.138,.226,brick,0,'metal');
    s.box(0,1.461,-3.748,3.548,.141,.792,snow,0,'metal');
    s.ball(0,2.066,-3.833,.155,1.581,1.491,snow,0);
    s.box(0,2.462,-3.851,.163,.182,1.089,brick);
    for(const i of [-1,1]){
      s.rod(.493*i,1.072,.449,3.216*i,2.253,.246,.047,nickel,'metal');
      s.rod(.553*i,1.046,.202,.616*i,.294,.414,.065,ink);
      s.rod(.51*i,.294,.414,.731*i,.294,.414,.294,rubber);
      s.rod(.691*i,.294,.414,.743*i,.294,.414,.152,nickel);
      s.ball(i*4.928,2.295,.312,.493,.179,1.391,brick,0);
      s.rod(i*.642,1.411,.971,i*.646,1.42,-.476,.052,brick);
      s.rod(i*.646,1.42,-.476,i*.134,1.487,-4.041,.052,brick);
    }
    s.cyl(0,.612,1.576,.046,.821,steel);
    s.rod(-.106,.241,1.576,.106,.241,1.576,.241,rubber);
    s.ball(0,1.325,2.333,.928,.857,.625,brick,0);
    s.rod(-.758,.687,2.676,.758,1.964,2.676,.084,rubber);
    s.ball(0,1.325,2.678,.326,.344,.436,snow,0,'metal');
  });
  for(let i of [-1,1]){
    s.box(5.937*i,.009,0,.101,.018,21.75,lemon);
    s.box(i*9.43,.927,0,.093,1.854,21.781,denim);
    s.box(i*9.43,1.942,0,.109,.177,21.781,mango);
  }
  for(let k=-2;k<=2;k++){
    const z=k*4.84;
    s.box(0,4.542,z,18.88,.135,.142,steel,0,'metal');
    for(let f of [-1,1]){
      s.box(9.241*f,2.667,z,.173,5.334,.234,ink);
      s.rod(9.241*f,4.894,z,0,5.831,z,.103,ink,'metal');
      for(let j=1;j<=6;j++){
        s.rod((j-1)*1.519*f,4.584,z,j*1.519*f,5.811-j*.151,z,.055,steel);
        s.rod(j*1.519*f,4.584,z,j*1.519*f,5.811-j*.151,z,.055,steel);
      }
    }
    if(k%2===0)lamps(s,0,z,3,4.132,3.964);
  }
  s.box(0,2.094,-10.935,17.741,4.188,.082,ink);
  for(let i=-6;i<=6;i++){
    s.box(i*1.342,2.04,-10.848,1.315,3.998,.097,steel);
    s.box(i*1.342,2.99,-10.756,1.134,1.177,.09,'#bbd9dc',0,'glow');
    s.box(i*1.342,2.99,-10.693,1.134,.053,.04,nickel);
  }
  s.sign(0,2.095,-10.791,5.86,.857,'FIELD   /   AVIATION',marine,cream);
  cart(s,4.805,1.359); cart(s,-7.384,-3.181);
  for(let i=0;i<3;i++){
    joinery(s,7.391,-6.32+i*3.54,2.098,.972,.973,steel,false,oak);
    for(let j=0;j<=i;j++)s.box(6.885+j*.447,1.162,-6.32+i*3.54,.391,.381,.449,pine);
  }
  person(s,4.618,2.41,PI,'stand',denim);
  person(s,-3.485,1.194,.96,'talk',tide);
  person(s,6.738,-1.792,0,'carry',clay);
  s.view(1.361,7.631,.219,-.05);
}

function market(s) {
  s.wall='#e5ddd1';s.floor='concrete';
  for(let i=0;i<4;i++){
    const c=[spruce,brick,denim,clay][i], x=i%2?2.854:-2.854, z=i<2?-3.082:1.358;
    s.group(x,0,z,0,()=>{
      canopy(s,0,0,3.645,c,2.542);
      s.sign(0,2.84,.315,2.325,.463,['THE ORCHARD','FRESH BREAD','VEGETABLES','FLOWER BAR'][i],c,cream);
      s.box(0,2.567,.315,.394,.172,.16,walnut,0,'wood');
      joinery(s,0,.183,3.534,1.045,.877,pine,true,oak);
      for(let k=-1;k<=1;k++){
        const u=1.14*k;
        s.box(u,.927,.124,1.071,.10,.754,walnut,0,'wood');
        for(const dir of [-1,1])s.box(u+dir*.517,.987,.124,.038,.215,.768,pine,0,'wood');
        const tint=[[brick,mango,lemon],[pine,oak,'#ae642b'],['#d66a2b',brick,'#7c9c46'],[lemon,red,mint]][i][k+1];
        for(let j=0;j<8;j++){
          const a=u+((j%4)-1.5)*.239, b=.124+(Math.floor(j/4)-.5)*.326;
          if(i===3){
            s.cyl(a,1.071,b,.096,.188,steel);
            s.cyl(a,1.247,b,.019,.192,spruce,'leaf');
            s.ball(a,1.36,b,.182,.147,.182,tint,0);
          }else{
            s.ball(a,1.049,b,i===1?.165:.193,i===2?.204:.172,i===1?.308:.212,tint,0);
            if(i===0)s.cyl(a,1.13,b,.009,.068,walnut);
          }
        }
        s.sign(u,.625,.695,.955,.159,[['APPLES','PEARS','LEMONS'],['RYE','OAT','WHEAT'],['CARROTS','PEPPERS','GREENS'],['DAISIES','TULIPS','SAGE']][i][k+1],c,cream);
      }
      if(i===0||i===3)person(s,0,-.877,0,'wave',i===0?brick:spruce);
    });
  }
  for(const sign of [-1,1]){
    s.box(sign*5.412,.009,0,.065,.018,11.891,mango);
    art(s,sign*5.977,1.993,-.871,2.476,1.675,-sign*Q);
    bench(s,sign*4.047,4.295,1.979,PI);
    plant(s,sign*5.389,4.571,1.415);
  }
  person(s,-2.482,-1.601,PI-.128,'talk',denim);
  person(s,3.754,2.953,PI,'stand',brick);
  person(s,-4.33,4.295,PI,'sit',tide);
  s.box(0,2.129,-5.939,11.889,4.249,.11,'#774439');
  s.sign(0,3.442,-5.875,4.565,.717,/8th|eighth/i.test(s.name)?'8TH STREET MARKET':'MARKET HALL',ink,snow);
  for(let z of [-4.51,-.828,3.227]){
    s.box(0,4.201,z,11.927,.197,.185,ink,0,'metal');
    lamps(s,0,z,2,5.94,3.187);
  }
  s.view(0,5.126,0,-.063);
}

function work(s) {
  s.floor='carpet';s.wall='#e7e7df';
  const accent=[spruce,marine,'#74392f'][Math.floor(s.rand()*3)];
  s.box(0,1.481,-3.955,6.928,2.947,.081,accent);
  for(const i of [-1,1])books(s,i*2.466,-3.632,1.409,2.197);
  s.box(0,1.531,-3.879,3.17,1.597,.091,oak,0,'wood');
  s.box(0,1.531,-3.824,3.065,1.487,.042,snow);
  for(let j=0;j<3;j++){
    const x=(j-1)*1.011;
    s.sign(x,2.069,-3.79,.934,.208,['IDEAS','IN PROGRESS','REVIEW'][j],accent,snow);
    for(let i=0;i<9-j*2;i++)s.box(x+(i%3-1)*.271,1.788-.291*Math.floor(i/3),-3.787,.218,.224,.034,[sky,lemon,mint][(i+j)%3]);
  }
  s.sign(0,2.583,-3.905,2.681,.279,'PROJECT STUDIO',accent,cream);
  for(const side of [-1,1]){
    art(s,side*3.477,1.72,.289,1.813,1.284,-side*Q);
    for(const z of [-1.184,1.643]){
      const x=side*1.721;
      desk(s,x,z,2.09,.878,0,oak);
      s.group(x,.75,z-.105,0,()=>screen(s,0,0,0));
      chair(s,x,z+.586,PI,accent);
      if((side<0&&z<0)||(side>0&&z>0))person(s,x,z+.586,PI,'type',side===1?clay:denim);
      mug(s,x+.584,.75,z+.088,accent);
      for(let i=0;i<3;i++)s.box(x-.636,.774+.047*i,z,.291,.048,.363,[accent,mango,brick][i],i*.112);
      pendant(s,x,z,2.214);
    }
    plant(s,side*2.889,3.281,1.354);
  }
  person(s,-.859,-2.991,PI-.174,'reach',tide);
  mat(s,0,3.284,1.716,.795,accent);
}

function workshop(s) {
  s.floor='concrete';s.wall='#ddded6';
  s.box(0,1.731,-4.447,7.921,3.429,.084,denim);
  s.sign(0,2.878,-4.396,3.782,.576,'CLAY STUDIO',denim,cream);
  joinery(s,0,-3.885,6.932,.862,.918,spruce,false,oak);
  for(const i of [-1,1]){
    const x=i*2.131;
    for(let j=0;j<3;j++){
      const y=1.249+j*.468;
      s.box(x,y,-4.129,2.666,.06,.384,pine,0,'wood');
      for(let k=-3;k<=3;k++){
        const u=x+k*.358,c=[clay,sky,tide,cream][(k+3+j)%4];
        s.ball(u,y+.155,-4.083,.289,.258,.266,c,0);
        s.cyl(u,y+.289,-4.083,.078,.086,c);
        s.cyl(u,y+.333,-4.083,.063,.004,ink);
      }
    }
    for(const f of [-1,1])s.box(x+f*1.305,1.633,-4.064,.062,1.438,.274,ink);
    s.box(i*3.915,1.173,0,.072,2.337,8.882,steel);
    art(s,i*3.858,1.719,-.483,1.69,1.105,-i*Q);
    for(const z of [-1.274,1.748]){
      const u=i*2.16;
      desk(s,u,z,1.972,1.04,0,oak);
      s.cyl(u,.807,z,.293,.114,steel,'metal');
      s.cyl(u,.882,z,.267,.043,nickel,'metal');
      s.ball(u,1.037,z,.308,.327,.308,clay,0);
      s.cyl(u,1.188,z,.118,.104,clay);
      s.cyl(u,1.242,z,.098,.004,walnut);
      for(let j=0;j<3;j++)s.cyl(u+i*.588,.831,z+(j-1)*.216,.071,.162,[tide,cream,mango][j]);
      chair(s,u,z+.691,PI,tide);
      pendant(s,u,z,2.267);
      if(i===-1&&z>0)person(s,u,z+.691,PI,'sit',denim);
    }
  }
  cart(s,0,-3.069);
  person(s,1.312,-2.689,PI-.261,'carry',clay);
  person(s,-1.225,-.385,-.531,'talk',spruce);
  plant(s,3.143,3.776,1.383);
}

function discovery(s) {
  s.wall='#efebe3';s.floor='tile';
  s.box(0,2.217,-5.448,11.915,4.434,.093,marine);
  s.sign(0,3.602,-5.392,5.929,.669,'SCIENCE   +   PLAY',marine,cream);
  // Open marble-run exhibit with colorful balls and interlinked tracks.
  for(let j=0;j<6;j++){
    const x=-4.861+j*1.952;
    s.box(x,1.496,-5.271,.068,2.992,.163,nickel,0,'metal');
    for(let i=0;i<7;i++)s.ball(x,.52+i*.39,-5.141,.094,.094,.094,lemon,0);
  }
  for(let j=0;j<4;j++){
    const y=2.982-j*.656,dir=j%2?1:-1;
    s.rod(dir*4.731,y,-5.063,-dir*4.73,y-.412,-5.063,.057,j%2?teal:red);
    for(let i=0;i<5;i++)s.ball(dir*(3.862-i*1.91),y+.143-i*.082,-5.063,.305,.305,.305,[lemon,red,sky,mint,clay][i],0);
  }
  joinery(s,0,-4.799,9.752,.49,.488,teal);
  for(let f of [-1,1]){
    s.group(3.391*f,0,-1.592,-f*.153,()=>{
      const c=f===1?teal:red;
      s.block(0,0,2.791,1.55);
      s.box(0,.381,0,2.621,.762,1.317,c);
      s.box(0,.815,0,2.794,.106,1.541,oak,0,'wood');
      s.sign(0,.425,.674,1.942,.336,f===1?'TURN THE GEARS':'BUILD A BRIDGE',c,snow);
      if(f===1){
        for(const [x,z,r,t] of [[-.722,0,.423,marine],[.072,.201,.312,mango],[.741,-.11,.368,brick]]){
          s.cyl(x,.943,z,r,.149,t);
          s.cyl(x,1.057,z,.087,.142,steel);
          for(let i=0;i<12;i++){
            const a=i*PI/6;
            s.box(x+r*Math.sin(a),.944,z+r*Math.cos(a),.105,.145,.137,t,a);
          }
        }
      }else{
        for(let i of [-1,1])for(let j=0;j<4;j++)s.box(i*.899,.943+j*.149,.029,.481,.15,.483,j%2?marine:teal);
        s.box(0,1.516,.026,2.262,.098,.573,mango);
        for(let j=-4;j<=4;j++)s.box(j*.263,.95,-.451,.187,.164,.207,j%2?red:lemon,.195*j);
      }
    });
    bench(s,4.552*f,2.753,2.265,-f*Q,oak);
    s.sign(f*5.991,2.07,1.051,2.362,.546,f===1?'PUSH   /   PULL':'MAKE   /   TEST',f===1?marine:clay,snow,-f*Q);
    mat(s,3.33*f,2.345,3.643,3.118,f===1?tide:denim);
  }
  // Suspended colored planets.
  for(let i=0;i<7;i++){
    const x=(i-3)*1.429,y=3.443-.388*Math.cos(i*1.751),r=[.56,.44,.81,.72,.362,.896,.35][i];
    s.cyl(x,(4.5+y)/2,-.665,.012,4.5-y,steel,'metal');
    s.ball(x,y,-.665,r,r,r,[mango,mint,teal,red,sky,lemon,clay][i],0);
  }
  person(s,-2.708,-.14,PI-.017,'talk',spruce);
  person(s,-4.552,2.753,Q,'read',brick);
  person(s,3.692,-.095,PI,'stand',denim);
  person(s,1.006,-4.04,PI,'reach',tide);
  s.view(0,4.535,0,.025);
}

const designs={ cafe,shop,gallery,exhibit,garage,hangar,market,work,workshop,discovery };
export function furnish(s) {
  designs[s.kind](s);
}
