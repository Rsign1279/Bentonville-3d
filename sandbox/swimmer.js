// First-person aquatic rig. Model the right hand in metres with dorsal side +Y,
// fingertips -Z, then mirror it for the left. Each silhouette, including nails,
// thumb and wrist seam, is made here. No image maps or downloaded motion clips.
import * as T from 'three';

const TAU = 2 * Math.PI;
const {sin,cos,max,min,pow} = Math;
const clamp = x => min(1,max(0,x));
const mix = (a,b,x) => a+(b-a)*x;
const ease = t => t*t*(3-2*t);
const cycle = u => u-Math.floor(u);
const wave = u => .5-.5*cos(TAU*u);
const vec = (x,y,z) => new T.Vector3(x,y,z);
const skin = 0xc58057, knuckle = 0xb77052, fingertip = 0xbc765b;
const ink = 0x183658, indigo = 0x22446a, trim = 0x66e9db, yellow = 0xf8b45d;

// Make closed elliptical cross sections with shared vertex normals. Different
// parts share one vertex-colored draw. Surface code 1 is woven fabric, 2 nail.
function lofts() {
  const pos=[],rgb=[],face=[],surface=[];
  function add(x,y,z,tint,kind){
    pos.push(x,y,z);
    rgb.push(tint.r,tint.g,tint.b);
    surface.push(kind);
  }
  // [distance, width radius, height radius, x, y, finish]
  function tube(rows,kind=0,segments=12){
    const start=pos.length/3;
    for(let r=0;r<rows.length;r++){
      const [d,w,h,x,y,col]=rows[r], tint=new T.Color(col);
      for(let j=0;j<segments;j++){
        const theta=TAU*j/segments;
        add(x+w*cos(theta),y+h*sin(theta),-d,tint,kind);
        if(r===0)continue;
        const a=start+(r-1)*segments+j,b=start+(r-1)*segments+(j+1)%segments;
        face.push(a,a+segments,b, b,a+segments,b+segments);
      }
    }
    for(const r of [0,rows.length-1]){
      const [d,,,x,y,col]=rows[r],c=pos.length/3;
      add(x,y,-d,new T.Color(col),kind);
      for(let j=0;j<segments;j++){
        const a=start+r*segments+j,b=start+r*segments+(j+1)%segments;
        if(r===0) face.push(c,a,b);
        else face.push(c,b,a);
      }
    }
  }
  function finish(){
    const g=new T.BufferGeometry();
    g.setIndex(face);
    g.setAttribute('position',new T.Float32BufferAttribute(pos,3));
    g.setAttribute('tint',new T.Float32BufferAttribute(rgb,3));
    g.setAttribute('surface',new T.Float32BufferAttribute(surface,1));
    g.computeVertexNormals();
    return g;
  }
  return {tube,finish};
}

function palm(){
  const {tube,finish}=lofts();
  tube([
    [-.004,.019,.015,0,0,knuckle],[.002,.029,.021,0,0,skin],[.014,.031,.020,0,0,skin],
    [.037,.040,.021,-.003,-.001,skin],[.064,.043,.017,0,0,skin],
    [.079,.041,.014,0,0,skin],[.088,.029,.010,-.004,0,knuckle],
    [.090,.018,.008,-.004,0,knuckle]
  ],0,20);
  // Length, radius, base position, direction of fan, vertical arch.
  function digit(length,radius,base,start,fan,arch){
    const center=u=>[start+length*u,base+fan*u,arch-.014*u*u+.004*sin(u*4.6)];
    const profile=[
      [0,.96,skin],[.15,1.07,knuckle],[.24,1,skin],
      [.405,.895,skin],[.447,.98,knuckle],[.47,.98,skin],[.50,.946,knuckle],
      [.56,.915,skin],[.68,.84,skin],[.73,.87,knuckle],[.8,.84,fingertip],
      [.91,.765,fingertip],[.975,.49,fingertip],[1,.15,knuckle],
    ];
    tube(profile.map(([u,q,col])=>{
      const [d,x,y]=center(u);
      return [d,radius*q,radius*q*.94,x,y,col];
    }));
    const nail=[[.77,.22],[.795,.51],[.88,.59],[.935,.49],[.951,.23]];
    tube(nail.map(([u,q],j)=>{
      const [d,x,y]=center(u);
      return [d,radius*q,.0014,x,y+radius*(.765-(u-.77)*.71),j===4?0xf2d2b8:0xdaa185];
    }),2,8);
  }
  digit(.090,.0102,-.029,.074,-.009,.004);
  digit(.098,.0107,-.008,.075,-.003,.005);
  digit(.091,.0099,.013,.073,.006,.004);
  digit(.076,.0086,.031,.068,.014,.002);
  digit(.077,.012,-.025,.018,-.041,-.005);
  return finish();
}

function jersey(){
  const {tube,finish}=lofts();
  // Distance along the animated elbow-wrist segment as a fraction.
  tube([
    [-.30,.048,ink],[-.12,.053,ink],[0,.051,indigo],[.12,.053,indigo],
    [.26,.051,indigo],[.36,.046,indigo],[.395,.046,ink],[.427,.048,indigo],
    [.48,.044,indigo],[.54,.042,indigo],[.55,.043,ink],[.58,.044,indigo],
    [.60,.042,indigo],[.70,.039,indigo],[.74,.038,ink],[.748,.039,trim],
    [.777,.0385,trim],[.785,.037,ink],[.825,.036,ink],[.835,.0365,yellow],
    [.849,.036,yellow],[.855,.035,ink],[.923,.034,ink],[.936,.035,indigo],
    [.97,.034,ink],[.989,.034,ink],[1,.033,ink],[1.016,.031,indigo],[1.023,.026,ink]
  ].map(([s,r,tint])=>[s,r,r*.807,0,0,tint]),1,20);
  return finish();
}

function finishMaterial(){
  return new T.ShaderMaterial({
    uniforms:{
      time:{value:0},water:{value:0},immersed:{value:0},
      wet:{value:1},night:{value:0},inWater:{value:0}
    },
    vertexShader:`
      attribute vec3 tint;
      attribute float surface;
      varying vec3 vNormal, vPos, vTint,vLocal;
      varying float vKind;
      void main(){
        vNormal=normalize(normalMatrix*normal);
        vec4 p=modelViewMatrix*vec4(position,1.);
        vPos=p.xyz; vTint=tint; vLocal=position; vKind=surface;
        gl_Position=projectionMatrix*p;
      }`,
    fragmentShader:`
      uniform float time,water,immersed,wet,night,inWater;
      varying vec3 vNormal,vPos,vTint,vLocal;
      varying float vKind;
      float bands(vec2 q){
        vec2 c=sin(q+sin(q.yx*1.21+time*1.8)+time*.74);
        return pow(1.-abs((c.x+c.y)*.5),6.);
      }
      void main(){
        vec3 n=normalize(vNormal),v=normalize(-vPos);
        vec3 l=normalize(vec3(-.46,.86,-.14));
        vec3 halfV=normalize(v+l);
        float nl=max(0.,dot(n,l)),nh=max(0.,dot(n,halfV));
        float rim=pow(1.-max(0.,dot(v,n)),3.);
        float jersey=1.-step(.25,abs(1.-vKind));
        vec3 base=vTint*(1.-.25*jersey*wet);
        vec3 light=vec3(.55,.59,.64)+vec3(.74,.72,.69)*nl;
        // Two crossed ribs on the sleeve, fading continuously below pixel scale.
        vec2 weave=vec2(vLocal.z*400.,(vLocal.x+vLocal.y)*730.);
        float keep=1.-smoothstep(2.,5.,max(fwidth(weave.x),fwidth(weave.y)));
        float stitch=sin(weave.x-weave.y)*cos(weave.x+weave.y)*keep;
        base*=1.+stitch*jersey*.16;
        float sheen=pow(nh,36.)*mix(.035,.148,wet)
          +rim*mix(.04,.145,wet)+pow(nh,125.)*.225*wet;
        sheen*=1.+jersey*stitch*.22;
        vec3 c=base*light+vec3(.89,.98,1.)*sheen;
        float edge=water+.004*sin(vPos.x*75.+time*7.)+.003*cos(vPos.z*68.-time*6.)-vPos.y;
        float sub=max(immersed,inWater*smoothstep(-.006,.008,edge));
        c+=inWater*(1.-immersed)*.26*exp(-420.*abs(edge));
        vec2 q=vPos.xz*37.+vPos.y*9.;
        float shafts=bands(q)*bands(q.yx*.79+vec2(.35,1.2));
        vec3 blue=c*vec3(.59,.86,.94)+vec3(.011,.086,.119)+vec3(.34,.65,.61)*shafts*(.3+.7*nl);
        c=mix(c,blue,sub);
        c*=mix(vec3(1.),vec3(.28,.41,.58),night);
        gl_FragColor=vec4(c,1.);
        #include <colorspace_fragment>
      }`
  });
}

// Wrist tracks in local metres, followed by pitch, yaw, and palm roll.
// A closed Hermite curve preserves velocity at the recovery/catch boundary.
const breast=[
  [0,.067,-.130,.603,-.12,.02,-.11],
  [.21,.091,-.134,.590,-.15,-.21,.10],
  [.43,.276,-.154,.492,-.33,-.53,.71],
  [.58,.278,-.168,.391,-.51,.04,1.16],
  [.72,.166,-.175,.354,-.31,.59,1.05],
  [.82,.078,-.157,.390,-.18,.18,.55],
  [.945,.064,-.135,.563,-.12,.01,.03],
];
const crawl=[
  [0,.129,-.114,.608,-.24,.07,-.22],
  [.19,.170,-.128,.592,-.32,.05,-.18],
  [.34,.212,-.218,.488,-.70,.30,-.21],
  [.48,.185,-.316,.317,-1.28,.40,-.09],
  [.62,.329,-.271,.167,-1.70,.36,.48],
  [.73,.383,-.112,.214,-1.27,-.12,.89],
  [.82,.308,-.037,.365,-.59,.35,.63],
  [.93,.165,-.046,.559,-.34,.13,.04],
];
function spline(rows,u,k) {
  const n=rows.length;
  let i=0;
  while(i<n-1&&rows[i+1][0]<u)i++;
  const a=rows[(i+n-1)%n],b=rows[i],c=rows[(i+1)%n],d=rows[(i+2)%n];
  const t=(u-b[0])/((c[0]||1)-b[0]);
  return b[k]+.5*t*(c[k]-a[k]+t*(2*a[k]-5*b[k]+4*c[k]-d[k]+t*(3*(b[k]-c[k])+d[k]-a[k])));
}
function motion(action,time,side,p,moving){
  const phase=side<0?.5:0;
  let u;
  switch(action){
    case 'wet': {
      u=time*(moving?8.2:2.3)+phase*TAU;
      const swing=sin(u)*(moving?1:.12);
      return [.242+.017*swing,-.152+.018*swing,.43+.045*swing,-.30,.31,.57,0];
    }
    case 'climb': {
      u=ease(clamp((p-.08-.12*phase)/.88));
      const hold=sin(u*Math.PI);
      return [.174+.05*u,-.088-.20*u+.057*hold,.50-.19*u,-.33+.74*hold,.18-.3*hold,.15,0];
    }
    case 'dive':
    case 'breast':
    case 'free': {
      const free=action==='free',deep=action==='dive';
      u=cycle(time*(free?.74:deep?.59:.54)+(free?phase:0));
      const track=free?crawl:breast;
      const [x,y,z,rx,ry,rz]=[1,2,3,4,5,6].map(k=>spline(track,u,k));
      return [x,y+(deep?.018:0),z,rx,ry,rz,u];
    }
    default:
      u=TAU*(time*.42+phase*.23);
      return [.220+.056*sin(u),-.143+.011*cos(2*u),.414+.040*cos(u),
        -.08+.13*sin(u),.31-.38*cos(u),.40*cos(u),u/TAU%1];
  }
}

// Water displaced by both hands, including the wake, drips after climbing,
// and little air bubbles that trail the forearms during a dive.
function spray(scene){
  const blank=new T.Object3D();
  const waves=new T.InstancedMesh(new T.PlaneGeometry(2,2),new T.ShaderMaterial({
    transparent:true,depthWrite:false,
    vertexShader:`
      varying vec2 p;
      void main(){
        p=position.xy;
        gl_Position=projectionMatrix*modelViewMatrix*instanceMatrix*vec4(position,1.);
      }`,
    fragmentShader:`
      varying vec2 p;
      uniform float time,strength;
      void main(){
        float r=length(p)+.028*sin(p.y*19.+time*3.)+.021*sin(p.x*14.-time*6.);
        float d=min(abs(r-.66),min(abs(r-.9)*1.4,abs(r-.45)*1.6));
        float a=(1.-smoothstep(.008,.043,d))*(.36+.25*cos(p.x*11.+time*7.)+.28*sin(p.y*18.-time*9.));
        gl_FragColor=vec4(.75,.96,1.,max(0.,a)*strength);
        #include <colorspace_fragment>
      }`,
    uniforms:{time:{value:0},strength:{value:1}}
  }),4);
  const drops=new T.InstancedMesh(new T.SphereGeometry(1,7,5),new T.ShaderMaterial({
    transparent:true,depthWrite:false,
    vertexShader:`
      varying vec3 n;
      void main(){
        n=normal;
        gl_Position=projectionMatrix*modelViewMatrix*instanceMatrix*vec4(position,1.);
      }`,
    fragmentShader:`
      uniform float strength;
      varying vec3 n;
      void main(){
        float rim=pow(1.-clamp(n.z,0.,1.),1.6);
        float shine=smoothstep(.76,.91,dot(n,vec3(-.55,.58,.60)));
        gl_FragColor=vec4(mix(vec3(.29,.72,.87),vec3(1.),rim+shine),(.22+.64*rim+.56*shine)*strength);
        #include <colorspace_fragment>
      }`,
    uniforms:{strength:{value:1}}
  }),72);
  scene.add(waves,drops);
  waves.frustumCulled=drops.frustumCulled=false;
  waves.renderOrder=1;
  drops.renderOrder=2;
  function instance(mesh,x,y,z,w,h,d,angle=0){
    blank.position.set(x,y,z);
    blank.scale.set(w,h,d);
    blank.rotation.set(angle,0,0);
    blank.updateMatrix();
    mesh.setMatrixAt(mesh.count++,blank.matrix);
  }
  return function update(hands,t,state,water,reduced){
    const {action,night,underwater,wet=1}=state;
    const dry=action==='wet', climb=action==='climb',quiet=action==='tread';
    waves.count=drops.count=0;
    waves.material.uniforms.time.value=t;
    waves.material.uniforms.strength.value=(night?.38:1)*(quiet?.45:.76);
    drops.material.uniforms.strength.value=(night?.58:1)*(dry?wet:1);
    for(const {side,wrist,phase,hand,sleeve} of hands){
      const {x,y,z}=wrist;
      if(!underwater&&!dry&&!climb){
        for(let i=0;i<2;i++){
          const r=cycle(t*(quiet?.63:1.43)+i*.5);
          const radius=.094+.129*r;
          instance(waves,x*(1+.32*r),water-.015*r,z+.06*r,radius,radius*.92,1,-Math.PI/2);
        }
      }
      const hit=action==='free'?pow(.5+.5*cos(TAU*(phase-.965)),8):action==='breast'?wave(phase):.52;
      const count=quiet?8:dry?6:underwater?18:17;
      if(!reduced)for(let i=0;i<count;i++){
        const seed=i*8.14+side*4.1+i*i*.83,angle=seed*1.86;
        const life=cycle(t*(dry?1.74:underwater?.76:2.61)+seed);
        const dist=.03+(.036+.067*life);
        const radius=(.0039+.0024*sin(seed))*sin(life*Math.PI);
        let cy,rx,ry;
        if(dry){
          cy=y+.008-.145*life*life; rx=radius*.6;ry=radius*1.31;
        } else if(underwater){
          cy=y-.036+.328*life; rx=ry=radius*1.26;
        } else {
          const height=(quiet?.029:.062+.054*hit)*(.54+.43*sin(seed));
          cy=water+height*4*life*(1-life);
          rx=radius*(quiet?.42:.37+hit*.71);
          ry=rx*(1+.78*Math.abs(1-2*life));
        }
        instance(drops,x+cos(angle)*dist,cy,min(-.15,z+sin(angle)*dist+.04),rx,ry,rx);
      }
      // Small beads cling to the wet upper face of the hand after a stroke.
      if(!underwater&&wet>0&&y>water-.055)for(let i=0;i<8;i++){
        const v=vec(.022*cos(i*3.37),.0175,-.052+.023*sin(i*2.62));
        v.applyMatrix4(hand.matrix);
        const r=wet*(.0014+.00072*cos(i*2.1));
        instance(drops,v.x,v.y,v.z,r,r*.64,r);
      }
      if(dry&&wet>0)for(let i=0;i<14;i++){
        const u=.58+.393*cycle(i*.728),angle=.997*sin(8.7*i+side);
        const width=.0335+.024*(1-u);
        const bead=vec(width*sin(angle),.807*width*cos(angle),-u).applyMatrix4(sleeve.matrix);
        const sz=wet*(.0017+.00076*sin(i*3.59));
        instance(drops,bead.x,bead.y,bead.z,sz,sz*.71,sz*1.21);
      }
    }
    for(const mesh of [waves,drops]){
      mesh.visible=mesh.count>0;
      mesh.instanceMatrix.needsUpdate=true;
    }
  };
}

export function createSwimmer(){
  const overlay=new T.Scene(),lens=new T.PerspectiveCamera(62,1,.033,1.55);
  const cloth=jersey(),handGeo=palm(),surface=finishMaterial();
  const hands=[-1,1].map(side=>{
    const hand=new T.Mesh(handGeo,surface),sleeve=new T.Mesh(cloth,surface);
    hand.scale.x=side;
    overlay.add(hand,sleeve);
    return {side,hand,sleeve,wrist:hand.position,pose:null,phase:0};
  });
  const mist=spray(overlay);
  const motionPreference=typeof matchMedia==='function'&&matchMedia('(prefers-reduced-motion: reduce)');
  const uniforms=surface.uniforms;
  const axis=vec(0,0,-1),forearm=vec(0,0,0);
  let last=-1,clock=0;
  function draw(renderer,camera,t,params){
    const {action,wet=1,night=false,underwater=false,level=-.14,
      progress=0,moving=false}=params;
    if(!action||action==='wet'&&wet<=0)return;
    // A dedicated hand lens keeps the near plane, depth scale and outdoor FOV
    // independent of the avatar. Compact screens use a wider vertical lens.
    const aspect=camera.aspect;
    if(lens.aspect!==aspect){
      lens.aspect=aspect;
      lens.fov=aspect<1?92:62;
      lens.updateProjectionMatrix();
    }
    const reduced=!!motionPreference?.matches;
    const reset=last<0||t<last||t-last>3200;
    const dt=reset?0:min(.22,(t-last)/1000);
    last=t;
    if(!reduced)clock+=dt;
    const water=Number.isFinite(level)?min(-.078,max(-.215,level)):-.14;
    const dry=action==='wet';
    uniforms.time.value=clock;
    uniforms.water.value=dry?-1:water;
    uniforms.wet.value=wet;
    uniforms.night.value=night?1:0;
    uniforms.immersed.value=underwater?1:0;
    uniforms.inWater.value=dry||action==='climb'?0:1;
    for(const h of hands){
      const {side,hand,sleeve,wrist}=h;
      const target=motion(action,clock,side,progress,moving);
      h.phase=target[6];
      if(reset||!h.pose)h.pose=target;
      else for(let i=0;i<6;i++)h.pose[i]=mix(h.pose[i],target[i],1-Math.exp(-dt*24));
      const [reach,height,d,rx,ry,rz]=h.pose;
      const compact=min(1,.12+1.14*aspect);
      // Each forearm tracks its wrist, with the elbow rising on crawl recovery.
      const roll=action==='free'?.036*cos(clock*TAU*.74):0;
      const lift=action==='free'?.082*pow(1-wave(h.phase+.22),8):0;
      const lower=dry?.27*pow(1-wet,3):0;
      // Leave space between the thumbs during the glide even on narrow screens.
      const span=max(reach*compact,.086+.114*max(0,sin(ry)));
      wrist.set(side*span,height+roll*side-lower,-d);
      hand.rotation.set(rx,side*ry,side*rz,'YXZ');
      hand.updateMatrix();
      const elbow=sleeve.position;
      elbow.set(side*(.290+.24*reach)*compact,-.241+lift+side*roll-lower,-max(.04,d-.283));
      forearm.subVectors(wrist,elbow);
      sleeve.scale.z=forearm.length();
      sleeve.quaternion.setFromUnitVectors(axis,forearm.normalize());
      sleeve.updateMatrix();
    }
    mist(hands,clock,params,dry?-1:water,reduced);
    const clear=renderer.autoClear;
    try{
      renderer.autoClear=false;
      renderer.clearDepth();
      renderer.render(overlay,lens);
    }finally{renderer.autoClear=clear;}
  }
  function dispose(){
    for(const resource of new Set(overlay.children.flatMap(mesh=>[mesh.material,mesh.geometry,...(mesh.isInstancedMesh?[mesh]:[])])))
      resource.dispose();
  }
  return {draw,dispose};
}
