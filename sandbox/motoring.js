// Pass 5 · Original compact coupe, road-aligned suspension and collision-aware camera.
// The driver's logical point remains inside the car even during a chase shot.
import * as T from 'three';

const clamp=(x,a,b)=>Math.min(b,Math.max(a,x));
const angle=x=>Math.atan2(Math.sin(x),Math.cos(x));
const up=new T.Vector3(0,1,0);
const tau=2*Math.PI;
const states=new WeakMap(), cache=new Map();

// The base graph stores a pair of directions on the same centerline. Split
// them for the live driver only, retaining the shared original junctions.
// Coordinates stay centimetre-quantized so adjacency is exact at graph seams.
export function laneGuide(cfg) {
  const widths=cfg.traffic?.widths;
  if(!widths)return cfg;
  const vertices=new Map(),ways=[];
  for(const row of cfg.drive.ways){
    const w=row[2]?0:widths[row[0]]||0;
    for(let i=4;i<row.length;i+=2){
      const key=row[i]+','+row[i+1];
      if(!vertices.has(key))vertices.set(key,{size:w,count:0});
      const node=vertices.get(key);
      node.size=Math.min(w,node.size);
      node.count+=(i>4)+(i+2<row.length);
    }
  }
  function offset(row,reverse){
    const path=[row[0],row[1],1,row[3]],points=[];
    for(let i=4;i<row.length;i+=2){
      const x=row[i],z=row[i+1];
      const {size,count}=vertices.get(x+','+z);
      const d=i===4||i+2===row.length||count!==2||size<500 ? 0 : Math.min(182,size*.25);
      points.push({x,z,d});
    }
    if(reverse)points.reverse();
    let prev=null;
    function put(x,z){
      x=Math.round(x);z=Math.round(z);
      if(path.length===4||path.at(-2)!==x||path.at(-1)!==z)path.push(x,z);
    }
    const width=Math.min(182,widths[row[0]]*.25);
    for(let i=0;i<points.length;i++){
      const a=points[i],b=points[i+1];
      if(!b){put(a.x,a.z);continue;}
      const dx=b.x-a.x,dz=b.z-a.z,len=Math.hypot(dx,dz);
      if(len<1)continue;
      const right={x:-dz/len,z:dx/len};
      const x=prev?prev.x+right.x:right.x,z=prev?prev.z+right.z:right.z;
      const d=a.d/Math.max(1,Math.hypot(x,z));
      put(a.x+d*x,a.z+d*z);
      // Leave a generous alignment taper near turns. Long straight sections
      // continue at a constant offset even when the way has no internal node.
      const taper=Math.min(1200,len*.5);
      if(!a.d&&len>1400)put(a.x+taper*dx/len+width*right.x,a.z+taper*dz/len+width*right.z);
      if(!b.d&&len>1400)put(b.x-taper*dx/len+width*right.x,b.z-taper*dz/len+width*right.z);
      prev=right;
    }
    if(path.length>=8)ways.push(path);
  }
  for(const row of cfg.drive.ways){
    if(row[2]||!(widths[row[0]]>=500))ways.push(row);
    else {offset(row,false);offset(row,true);}
  }
  return {...cfg,drive:{...cfg.drive,ways}};
}

const ink=0x101518,steel=0x989da1,silver=0xdce2e1,glass=0x263941,white=0xffffff;
const rubber=0x171b1d,shadow=0x202328;
const color=value=>new T.Color(value);
const pi=Math.PI;

// Indexed geometry is merged by finish, not by individual detail. Closed
// sections run in local +Z and are traced counterclockwise from the rear.
function parts(){
  const batches=new Map();
  function batch(k){
    if(!batches.has(k))batches.set(k,{p:[],f:[],c:[]});
    return batches.get(k);
  }
  function section(k,tint,rings){
    const {p,f,c}=batch(k),start=p.length/3,n=rings[0].length;
    const rgb=color(tint).toArray();
    for(const ring of rings){
      for(const xyz of ring){p.push(...xyz);c.push(...rgb);}
    }
    for(let i=0;i<rings.length-1;i++)for(let j=0;j<n;j++){
      const a=start+i*n+j,b=start+i*n+(j+1)%n;
      f.push(a,b,b+n,b+n,a+n,a);
    }
    const last=start+(rings.length-1)*n;
    for(let i=1;i<n-1;i++)f.push(start,start+i+1,start+i,last,last+i,last+i+1);
  }
  function shape(k,tint,g,x,y,z,ax=0,ay=0,az=0){
    const {p,f,c}=batch(k),start=p.length/3,rgb=color(tint).toArray();
    if(ax||ay||az)g.applyMatrix4(new T.Matrix4().makeRotationFromEuler(new T.Euler(ax,ay,az,'YXZ')));
    g.translate(x,y,z);
    const a=g.attributes.position.array;
    p.push(...a);for(let i=0;i<a.length;i+=3)c.push(...rgb);
    for(const j of g.index.array)f.push(start+j);
  }
  function box(k,tint,x,y,z,w,h,d,ax,ay,az){
    shape(k,tint,new T.BoxGeometry(w,h,d),x,y,z,ax,ay,az);
  }
  function tube(k,tint,a,b,r,n=6){
    const p=new T.Vector3(...a),q=new T.Vector3(...b),v=q.clone().sub(p);
    const g=new T.CylinderGeometry(r,r,v.length(),n);
    g.applyQuaternion(new T.Quaternion().setFromUnitVectors(up,v.normalize()));
    shape(k,tint,g,...p.lerp(q,.5).toArray());
  }
  function pill(k,tint,x,y,z,w,h,d,b=.2){
    const rim=(z,s)=>[[1-b,-1],[1,-1+b],[1,1-b],[1-b,1],[b-1,1],[-1,1-b],[-1,b-1],[b-1,-1]]
      .map(([u,v])=>[x+w*s*u/2,y+h*s*v/2,z]);
    section(k,tint,[rim(z-d/2,.95),rim(z-d*.32,1),rim(z+d*.32,1),rim(z+d/2,.95)]);
  }
  function finish(){
    const rows=[];
    for(const [k,{p,f,c}] of batches){
      const g=new T.BufferGeometry();
      g.setIndex(f);
      g.setAttribute('position',new T.Float32BufferAttribute(p,3));
      g.setAttribute('color',new T.Float32BufferAttribute(c,3));
      g.computeVertexNormals();g.computeBoundingSphere();
      rows.push([k,g]);
    }
    return rows;
  }
  return {section,shape,box,tube,pill,finish};
}

function shell(type,heatedGlass){
  const hero=type==='hero',far=type==='far',trim=hero?'trim':'dark';
  const {section,box,tube,pill,finish}=parts();
  // The rear-wheel shoulders flare above the sill. Small changes in cross
  // section define the front lip, rounded haunches and boot taper.
  const lines=far?[
    [-2.14,.75,.67],[-1.4,.89,.82],[1.25,.9,.88],[2.14,.8,.81]
  ]:[
    [-2.17,.68,.48],[-2.145,.765,.58],[-2.06,.835,.67],[-1.91,.865,.738],
    [-1.65,.89,.789],[-1.38,.9,.803],[-.99,.88,.813],[-.73,.864,.82],
    [.01,.85,.825],[.61,.87,.85],[1.03,.89,.871],[1.38,.901,.898],
    [1.685,.894,.909],[1.936,.867,.904],[2.068,.836,.876],[2.144,.794,.838],[2.165,.719,.792]
  ];
  const contour=lines.map(([z,w,h])=>{
    const ends=Math.abs(z)>1.89;
    const y=ends?.219:.174;
    if(far)return [[.89*w,y],[w,h*.72],[.89*w,h],[-.89*w,h],[-w,h*.72],[-.89*w,y]].map(([x,v])=>[x,v,z]);
    const arch=Math.exp(-(((Math.abs(z)-1.377)/.33)**4));
    const side=[[.75*w,y],[w*(.946-.197*arch),y+.045],
      [w*(.966-.193*arch),Math.min(.39,h*.672)],[w*(.98-.161*arch),h*.77],
      [w,h-.083],[w*.967,h-.036],[w*.846,h-.008],[w*.655,h]];
    return [...side,...[...side].reverse().map(([x,y])=>[-x,y])].map(([x,v])=>[x,v,z]);
  });
  section('paint',white,contour);
  const windows=far?[
    [-1.14,.79,.742,.84],[-.415,.77,.633,1.404],[.65,.792,.666,1.405],[1.55,.81,.76,.905]
  ]:[
    [-1.166,.763,.73,.844],[-.987,.789,.706,1.015],[-.67,.797,.669,1.274],
    [-.46,.803,.65,1.374],[-.25,.807,.634,1.412],[.36,.81,.634,1.428],
    [.558,.812,.641,1.393],[.925,.818,.682,1.237],[1.342,.82,.703,1.005],[1.56,.812,.72,.902]
  ];
  section('glass',glass,windows.map(([z,w,t,h])=>{
    const y=.748+Math.max(z,0)*.046;
    const side=far?[[w-.046,y],[w,y+.028],[t,h]]:[[w-.018,y],[w,y+.03],[t,h-.036],[t*.855,h-.002],[t*.47,h+.008]];
    return [...side,...[...side].reverse().map(([x,v])=>[-x,v])].map(([x,v])=>[x,v,z]);
  }));
  if(far){
    box('paint',white,0,1.402,.107,1.265,.048,1.01);
    for(const s of [-1,1]){
      box('glass',0xa81719,.524*s,.641,2.14,.402,.07,.021);
      box('glass',0xf4f4e6,.533*s,.564,-2.132,.405,.09,.05);
    }
    return finish();
  }
  section('paint',white,[[-.535,.657,1.37],[-.313,.665,1.432],[.298,.671,1.46],[.574,.652,1.412],[.722,.657,1.345]]
    .map(([z,w,h])=>[[.947*w,h-.093],[w,h-.039],[.926*w,h-.023],[.511*w,h],[-.511*w,h],[-.926*w,h-.023],[-w,h-.039],[-.947*w,h-.093]].map(([x,y])=>[x,y,z])));
  // Trim and glazing frames are independent of the paint and road color.
  for(const s of [-1,1]){
    tube('paint',white,[s*.783,.814,-1.105],[s*.626,1.337,-.464],.045);
    tube('paint',white,[s*.788,.867,1.496],[s*.629,1.316,.628],.071);
    tube('dark',ink,[s*.797,.822,.281],[s*.642,1.38,.245],.041);
    box('dark',ink,.825*s,.827,.051,.028,.038,2.092,-.021);
    box('dark',ink,.833*s,.197,0,.047,.078,1.981);
    box('paint',white,.859*s,.92,-.81,.118,.087,.195);
    box('glass',glass,.859*s,.927,-.711,.094,.059,.015);
    box(trim,steel,.868*s,.746,.31,.03,.028,.182);
    box('dark',ink,.541*s,.682,2.131,.481,.155,.069);
    box('dark',ink,.506*s,.554,-2.113,.492,.166,.083);
    const lamp=hero?pill:box;
    lamp('head',0xd8eaff,.508*s,.564,-2.156,.411,.089,.044);
    lamp('tail',0xaa1915,.531*s,.715,2.162,.432,.044,.029);
    lamp('tail',0xc41e15,.702*s,.673,2.157,.104,.066,.032);
    lamp('head',0xe5f6ff,.543*s,.616,-2.146,.404,.025,.053);
  }
  box('dark',ink,0,.565,2.163,.546,.225,.023);
  box(trim,0xd1dace,0,.559,2.176,.435,.133,.014);
  box('dark',ink,0,.337,2.134,1.304,.168,.095);
  box('dark',ink,0,.361,-2.139,1.228,.173,.093);
  box('dark',shadow,0,.223,-2.046,1.546,.075,.184);
  box('tail',0x981611,0,.95,1.481,.476,.029,.052);
  if(!hero)return finish();
  pill('paint',white,0,.883,1.994,1.511,.067,.163);
  pill('dark',ink,0,.834,2.082,1.427,.013,.043);
  pill('dark',ink,0,.25,2.064,1.564,.069,.196);
  pill('dark',ink,0,.454,-2.156,.82,.043,.063);
  for(const s of [-1,1]){
    // Bumper highlights, rear valence and twin rolled exhaust tips.
    pill('paint',white,.649*s,.451,2.114,.401,.102,.099);
    pill('reverse',0xe8d8bd,.448*s,.656,2.165,.179,.032,.022);
    pill(s>0?'right':'left',0xbf701e,.613*s,.658,2.17,.134,.025,.023);
    pill(s>0?'right':'left',0xbf701e,.731*s,.522,-2.146,.117,.028,.027);
    pill('dark',ink,.46*s,.348,2.169,.25,.159,.03);
    for(const dx of [-.058,.058]){
      const x=(.47+dx)*s;
      tube(trim,silver,[x,.348,2.125],[x,.348,2.187],.054,15);
      tube('dark',0x07090c,[x,.348,2.187],[x,.348,2.19],.043,15);
    }
    for(let j=0;j<4;j++)box('dark',0x161b1e,(.066+j*.081)*s,.279,2.128,.017,.094,.119);
    pill('dark',ink,.611*s,.367,-2.109,.266,.142,.093);
    for(let i=0;i<3;i++)box(trim,steel,.611*s,.308+i*.042,-2.157,.204,.011,.012);
    for(let i=0;i<4;i++)pill('tail',0xd31d17,(.281+i*.018)*s,.676,2.163,.012,.06,.032);
    tube(trim,steel,[.782*s,.846,-.99],[.822*s,.88,1.091],.01);
    box('dark',shadow,s*.865,.21,.15,.037,.052,1.54);
    box(trim,steel,s*.865,.25,.136,.021,.011,1.375);
    for(const x of [-1.377,1.377]){
      for(let i=0;i<11;i++){
        const point=k=>[s*.879,.331+.374*Math.sin(k*pi/11),x+.378*Math.cos(k*pi/11)];
        tube('dark',ink,point(i),point(i+1),.017);
      }
    }
    tube('dark',ink,[.277*s,.904,-1.071],[.58*s,.921,-1.054],.008);
    pill('dark',0x172126,.405*s,.794,-1.574,.209,.025,.175);
    for(let i=0;i<4;i++)box(trim,steel,.405*s,.81,-1.62+i*.031,.166,.009,.009);
    tube('dark',ink,[s*.88,.92,-.842],[s*.806,.867,-.752],.022);
    tube('dark',shadow,[s*.845,.703,.615],[s*.858,.303,.656],.007);
  }
  // Original miniature lettering. It is scenery, not a vehicle registration.
  const glyphs=['101111111111101','101101111111101','010101111101101','000000111000000','111001111100111','111100111001111'];
  glyphs.forEach((glyph,j)=>{
    for(let i=0;i<15;i++)if(glyph[i]==='1')
      box('dark',0x273c48,(j-2.5)*.057+(i%3-1)*.013,.561+(.5-Math.floor(i/3)/4)*.069,2.185,.0133,.0175,.005);
  });
  box('dark',0x476168,0,.606,2.185,.411,.008,.005);
  // The static file uses wire elements. At driving distances these are
  // narrower than one pixel, so the live car filters them on the rear glass.
  if(!heatedGlass)for(let i=0;i<10;i++){
    const t=i/10,z=.777+t*.622,y=1.327-t*.334;
    tube('dark',0x393834,[-.553,y,z],[.553,y,z],.0027,5);
  }
  return finish();
}

function rims(type){
  const {box,tube,shape,finish}=parts();
  const hero=type==='hero',far=type==='far',n=far?6:hero?26:12;
  tube('wheel',rubber,[-.105,0,0],[.105,0,0],.327,n);
  tube('wheel',steel,[.104,0,0],[.114,0,0],.223,n);
  if(!far){
    tube('wheel',shadow,[.114,0,0],[.116,0,0],.198,n);
    for(let i=0;i<5;i++){
      const a=i*tau/5;
      box('wheel',silver,.118,.119*Math.cos(a),.119*Math.sin(a),.012,.166,.036,a);
    }
    tube('wheel',steel,[.116,0,0],[.127,0,0],.061,9);
  }
  if(hero){
    shape('wheel',silver,new T.TorusGeometry(.217,.008,6,24),.115,0,0,0,pi/2);
    shape('wheel',0x2a2d31,new T.TorusGeometry(.293,.016,6,24),.097,0,0,0,pi/2);
    for(let i=0;i<5;i++){
      const a=i*tau/5;
      tube('wheel',ink,[.12,.039*Math.cos(a),.039*Math.sin(a)],[.13,.039*Math.cos(a),.039*Math.sin(a)],.009,6);
      box('wheel',steel,.118,.119*Math.cos(a+.26),.119*Math.sin(a+.26),.012,.174,.019,a+.49);
    }
  }
  return finish()[0][1];
}

function varnish(m,glass,dark,heatedGlass=false){
  m.customProgramCacheKey=()=>heatedGlass?'coupeRear':glass?'coupeGlass':'coupeClearcoat';
  m.onBeforeCompile=shader=>{
    shader.uniforms.motorDim=dark;
    if(heatedGlass){
      shader.vertexShader='varying vec3 coupeLocal;\n'+shader.vertexShader.replace(
        '#include <begin_vertex>','#include <begin_vertex>\n coupeLocal=position;');
      shader.fragmentShader='varying vec3 coupeLocal;\n'+shader.fragmentShader;
    }
    shader.fragmentShader='uniform float motorDim;\n'+shader.fragmentShader.replace('#include <opaque_fragment>',`
      vec3 eyeRay=normalize(vViewPosition);
      vec3 horizon=inverseTransformDirection(reflect(-eyeRay,normal),viewMatrix);
      float ridge=.12+.06*sin(horizon.x*37.)+.035*sin(horizon.z*85.);
      float spec=pow(max(0.,dot(horizon,normalize(vec3(.355,.753,.735)))),240.);
      float edge=pow(1.-abs(dot(eyeRay,normal)),4.);
      vec3 env=mix(vec3(.031,.049,.034),mix(vec3(.96,.988,1.),vec3(.28,.56,.93),max(0.,horizon.y)),
        smoothstep(ridge-.09,ridge+.09,horizon.y));
      outgoingLight+=(env*(${glass?'.31+.62*edge':'.055+.52*edge'})+
        vec3(1.,.89,.63)*spec*1.44)*(1.-.845*motorDim);
      ${heatedGlass?`
        float wire=(coupeLocal.z-.777)/.0622;
        float footprint=max(.01,fwidth(wire));
        float line=abs(fract(wire+.5)-.5);
        float heat=1.-smoothstep(.045-.5*footprint,.045+.5*footprint,line);
        float rear=step(-.5,wire)*step(wire,9.5)*step(.93,coupeLocal.y)*step(abs(coupeLocal.x),.555);
        outgoingLight*=1.-heat*.36*rear*(1.-smoothstep(.32,.8,footprint));`:''}
      #include <opaque_fragment>`);
  };
}

function paint(key,value,dark,heatedGlass=false){
  const m=new T.MeshStandardMaterial({vertexColors:true,roughness:.44,metalness:.22});
  m.name='Coupe '+key;
  if(key==='paint'){
    m.roughness=.215;m.metalness=.41;m.color.set(value);
    varnish(m,false,dark);
  }
  if(key==='glass'){
    m.roughness=.11;m.metalness=.5;
    varnish(m,true,dark,heatedGlass);
  }
  if(key==='trim'){m.metalness=.71;m.roughness=.27;}
  if(key==='wheel'){m.metalness=.37;m.roughness=.53;}
  return m;
}

// Visible geometry can be exported independently of the animation state.
export function createCar({color=0xe8e7dd,detail='hero',heatedGlass=false}={}){
  const root=new T.Group(),dark={value:0};
  const id=heatedGlass?detail+'-filtered':detail;
  if(!cache.has(id))cache.set(id,{panels:shell(detail,heatedGlass),tires:rims(detail)});
  const {panels,tires}=cache.get(id);
  const m={},far=detail==='far';
  root.name='Local road coupe';
  function add(o,name){
    o.name=name;
    o.castShadow=o.receiveShadow=detail!=='far';
    root.add(o);
  }
  for(const [k,g] of panels){
    add(new T.Mesh(g,m[k]=paint(k,color,dark,heatedGlass)),'Finish '+k);
  }
  const wheels=new T.InstancedMesh(tires,paint('wheel',color,dark),4);
  wheels.boundingSphere=new T.Sphere(new T.Vector3(0,.33,0),2);
  add(wheels,'Axles');
  states.set(root,{m,wheels,dark,phase:0,spin:0,far});
  animateCar(root,{},0);
  return root;
}

const wheelPos=new T.Vector3(),wheelSize=new T.Vector3(1,1,1),wheelQ=new T.Quaternion();
const wheelM=new T.Matrix4(),wheelEuler=new T.Euler(0,0,0,'YXZ');
export function animateCar(car,{speed=0,brake=false,signal=0,dark=0,steer=0}={},dt=0){
  const s=states.get(car);
  const {m,wheels}=s;
  s.phase=(s.phase+dt)%1;
  s.spin=(s.spin-speed*dt/.327)%tau;
  s.dark.value=dark;
  let i=0;
  for(const axle of [-1,1])for(const side of [-1,1]){
    wheelPos.set(side*.787,.327,axle*1.377);
    wheelEuler.set(s.spin*side,(side<0?pi:0)-(axle<0?steer:0),0,'YXZ');
    wheels.setMatrixAt(i++,wheelM.compose(wheelPos,wheelQ.setFromEuler(wheelEuler),wheelSize));
  }
  wheels.instanceMatrix.needsUpdate=true;
  if(m.head)m.head.emissive.setRGB(.79,.908,1).multiplyScalar(.24+2.34*dark);
  if(m.tail)m.tail.emissive.setRGB(1,.017,.003).multiplyScalar(brake?2.62:.082+.32*dark);
  if(m.reverse){
    m.reverse.emissive.setRGB(1,.85,.75).multiplyScalar(speed<-.08?1.23:0);
    m.left.emissive.setRGB(1,.29,.006).multiplyScalar(signal<0&&s.phase<.52?2:0);
    m.right.emissive.setRGB(1,.29,.006).multiplyScalar(signal>0&&s.phase<.52?2:0);
  }
}

const tangent=new T.Vector3(),rightAxis=new T.Vector3(),normal=new T.Vector3(),basis=new T.Matrix4();
export function poseCar(car,ground,{x,z,yaw}){
  const y=ground(x,z),c=Math.cos(yaw),s=Math.sin(yaw);
  function slope(u,v){
    const a=ground(x+u,z+v),b=ground(x-u,z-v);
    return Number.isFinite(a)&&Number.isFinite(b)?clamp((a-b)/(2*Math.hypot(u,v)),-.35,.35):0;
  }
  tangent.set(s,slope(s*1.8,-c*1.8),-c).normalize();
  rightAxis.set(c,slope(c*.8,s*.8),s);
  normal.crossVectors(rightAxis,tangent).normalize();
  rightAxis.crossVectors(tangent,normal).normalize();
  car.quaternion.setFromRotationMatrix(basis.makeBasis(rightAxis,normal,tangent.negate()));
  car.position.set(x,y,z);
  car.updateMatrix();
  return car;
}

// Only the render camera follows this arm. The user position, steering,
// picking, speed, saved viewpoint and collision authority stay at the car.
export function chaseRig(scene,ground,physics){
  const body=new T.Group();
  body.name='Player vehicle';
  const full=createCar({heatedGlass:true}),lite=createCar({detail:'traffic'});
  body.add(full,lite);
  // Moving cars must not leave silhouettes in the cached sun maps.
  body.traverse(m=>{if(m.isMesh)m.castShadow=false;});
  // Ground contact remains legible between the far sun-shadow updates.
  const contact=new T.Mesh(new T.PlaneGeometry(3.06,6.08),new T.ShaderMaterial({
    vertexShader:`varying vec2 v;
      void main(){v=uv*2.-1.;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
    fragmentShader:`varying vec2 v;
      void main(){vec2 d=max(abs(v)-vec2(.54,.59),vec2(0.));
        gl_FragColor=vec4(.006,.007,.009,.82*(1.-smoothstep(0.,.41,length(d))));}`,
    transparent:true,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-1,polygonOffsetUnits:-1
  }));
  contact.rotation.x=-pi/2;
  contact.position.y=.043;
  contact.name='Chassis contact';
  body.add(contact);
  const beam=new T.SpotLight(0xfff4dc,0,46,.37,.78,1.84);
  beam.position.set(0,.637,-2.24);
  beam.target.position.set(0,-.45,-17);
  beam.name='Dipped beam';
  body.add(beam,beam.target);
  body.visible=false;
  scene.add(body);
  let active=true,driving=false,quality=2,s=null,prev=null,steerTime=0,signal=0;
  let bearing=0,kick=0,grade=0,displayFov=48,braking=false;
  let live=full;
  const pivot=new T.Vector3(),eye=new T.Vector3(),savedP=new T.Vector3(),savedR=new T.Euler();
  function show(value){
    driving=value;
    body.visible=value&&active;
    if(!value)prev=null;
  }
  function update(state,dt,{brake=false,steer=0,dark=0}={}){
    const reset=!s||!dt;
    const {x,z,yaw,speed}=state;
    const y=ground(x,z);
    const h=ground(x+7*Math.sin(yaw),z-7*Math.cos(yaw));
    const slope=Number.isFinite(h)?clamp(Math.atan2(h-y,7),-.18,.18):0;
    const turn=reset?0:angle(yaw-s.yaw)/dt;
    const stop=brake||(!reset&&Math.abs(s.speed)-Math.abs(speed)>dt*2.55)||!!state.impact;
    const desired=9*clamp(Math.abs(speed)/29,0,1);
    let redraw=reset||stop!==braking||Math.abs(kick-desired)>.015||Math.abs(angle(yaw-bearing))>.001;
    if(reset){
      bearing=yaw;grade=slope;kick=desired;prev=null;
      steerTime=0;
    }else{
      bearing+=angle(yaw-bearing)*(1-Math.exp(-dt*6.5));
      grade+=(slope-grade)*(1-Math.exp(-dt*7));
      kick+=(desired-kick)*(1-Math.exp(-dt*4));
    }
    if(Math.abs(steer)>.2){
      signal=Math.sign(steer);
      steerTime=1.55;
    }
    if(steerTime>0){steerTime-=dt;redraw=true;}
    braking=stop;
    s=state;
    poseCar(body,ground,state);
    live=quality>0?full:lite;
    full.visible=live===full;
    lite.visible=live===lite;
    animateCar(live,{speed,brake:stop,signal:steerTime>0?signal:0,dark,
      steer:clamp(Math.atan(2.754*turn/Math.max(3,Math.abs(speed))),-.5,.5)},dt);
    beam.visible=quality>0&&dark>.2;
    beam.intensity=105*dark;
    return active&&redraw;
  }
  function capture(camera){
    if(!s)return null;
    const {x,z,yaw}=s;
    // Keep a manual drag orbit around the vehicle. The pre-existing yaw
    // controller eases back towards the road when the vehicle moves again.
    const heading=bearing+(camera?angle(-camera.rotation.y-yaw):0);
    const pitch=clamp((camera?camera.rotation.x+.055:grade)-.128,-1.16,.34);
    const v=Math.cos(pitch),u=Math.sin(pitch);
    // Leave the lower touch controls clear of the bumper in portrait.
    const portrait=camera?.aspect<1;
    const distance=(portrait?8.05:6.45)+kick*.042;
    pivot.set(x,body.position.y+(portrait?1.18:1.356),z);
    eye.set(-Math.sin(heading)*v,-u,Math.cos(heading)*v).multiplyScalar(distance).add(pivot);
    // Cast the same 34 cm Rapier camera sphere as in flight. Do not place a
    // lens beyond an obstacle just because the final point tests clear.
    if(physics){
      const hit=physics.sweep(pivot,eye,'fly');
      if(hit)eye.lerp(pivot,clamp(1-hit.toi+.065/distance,0,1));
      if(prev&&prev.distanceToSquared(eye)<100&&physics.sweep(prev,eye,'fly')){
        // An obstacle passed through the camera's orbit. Fold straight to
        // the pivot before extending the newly tested sightline.
        prev=null;
        return null;
      }
    }
    if(eye.distanceTo(pivot)<2.77)return null;
    const fov=(portrait?62:48)+kick;
    return {eye:eye.toArray(),target:pivot.toArray(),fov,heading,pitch};
  }
  function render(camera,draw){
    const framed=active&&driving?capture(camera):null;
    if(!framed){
      body.visible=false;
      displayFov=camera.fov;
      return draw();
    }
    prev??=new T.Vector3();
    prev.copy(eye);
    body.visible=true;
    // The colour-pass instance culler runs before renderer.render(). It
    // must see the current axle transforms even after a viewpoint jump.
    body.updateWorldMatrix(true,true);
    savedP.copy(camera.position);
    savedR.copy(camera.rotation);
    const prior=camera.fov;
    camera.position.copy(eye);
    camera.rotation.set(framed.pitch,-framed.heading,0,'YXZ');
    camera.fov=displayFov=framed.fov;
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld();
    try{return draw();}
    finally{
      camera.position.copy(savedP);
      camera.rotation.copy(savedR);
      camera.fov=prior;
      camera.updateProjectionMatrix();
      camera.updateMatrixWorld();
    }
  }
  return {update,render,show,capture,
    get active(){return active;},
    get fov(){return displayFov;},
    toggle(){active=!active;prev=null;show(driving);return active;},
    quality(q){quality=q;}
  };
}

// The original parked cars are retained in the static scene and collision
// data. These inserts follow their measured position, yaw and original
// 2.75 m wheelbase. An instance adds details without duplicating the body.
function insert(){
  const {box,tube,finish}=parts();
  for(const side of [-1,1]){
    for(const wheel of [-1,1]){
      const point=[side*.918,.264,wheel*1.375];
      tube('insert',steel,point,[side*.925,.264,wheel*1.375],.186,9);
      tube('insert',shadow,[side*.925,.264,wheel*1.375],[side*.93,.264,wheel*1.375],.109,6);
    }
    const x=side*.765;
    box('insert',ink,x,1.117,.056,.038,.532,.058,0,0,side*.25);
    box('insert',0x44515a,side*.877,.966,-1.033,.154,.097,.19);
    box('insert',silver,side*.866,.783,.276,.049,.035,.176);
    box('insert',0xd7eaef,.54*side,.706,-2.172,.348,.052,.056);
    box('insert',0xbc0c0d,.54*side,.705,2.176,.412,.055,.062);
    box('insert',shadow,side*.496,.298,2.153,.142,.079,.104);
  }
  box('insert',ink,0,.471,-2.163,1.071,.177,.088);
  box('insert',0xd5dbc7,0,.524,2.18,.412,.161,.032);
  box('insert',0x242629,0,.318,2.155,1.217,.077,.041);
  return finish()[0][1];
}
export function parkedDetails(cfg,ground){
  const rows=cfg.parked??[],car=new T.Object3D();
  const batch=new T.InstancedMesh(insert(),paint('trim',white,{value:0}),rows.length);
  batch.name='Parked coupe details';
  const root=new T.Group();
  root.name='Observed parking';
  root.add(batch);
  for(let i=0;i<rows.length;i++){
    const [x,n,a]=rows[i];
    poseCar(car,ground,{x,z:-n,yaw:(90-a)*pi/180});
    batch.setMatrixAt(i,car.matrix);
  }
  batch.instanceMatrix.needsUpdate=true;
  batch.receiveShadow=true;
  batch.computeBoundingSphere();
  return root;
}

export function parkedCars(root,scene,cfg,ground){
  const details=parkedDetails(cfg,ground),batch=details.children[0];
  const rows=cfg.parked??[],all=batch.instanceMatrix.array.slice();
  const dim={value:0};
  const mats=new Set();
  root.traverse(o=>{
    if(!o.isMesh||mats.has(o.material))return;
    const name=o.material.name;
    if(!name.startsWith('Vehicle '))return;
    mats.add(o.material);
    varnish(o.material,name==='Vehicle glazing',dim);
    o.material.needsUpdate=true;
  });
  let quality=2,x=Infinity,z=Infinity;
  scene.add(details);
  function update(pos,dark=0){
    dim.value=dark;
    if((x-pos.x)**2+(z-pos.z)**2<3**2)return;
    x=pos.x;z=pos.z;
    const choices=[],limit=[34,54,84,130][quality];
    for(let i=0;i<rows.length;i++){
      const d=(rows[i][0]-x)**2+(rows[i][1]+z)**2;
      if(d<limit*limit)choices.push({i,d});
    }
    choices.sort((a,b)=>a.d-b.d);
    batch.count=Math.min(choices.length,[12,24,47,72][quality]);
    for(let j=0;j<batch.count;j++){
      const i=choices[j].i;
      batch.instanceMatrix.array.set(all.subarray(i*16,16*(i+1)),j*16);
    }
    batch.instanceMatrix.needsUpdate=true;
    batch.visible=batch.count>0;
  }
  return {update,quality(q){if(quality!==q){quality=q;x=Infinity;}}};
}
