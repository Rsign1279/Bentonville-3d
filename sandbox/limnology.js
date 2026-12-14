// Original procedural lake materials. Colors below are display-space values.
// Capture the opaque pass once, just before drawing the transparent surface.
// Refract that image and reflect the opposite hemisphere with an analytic sky
// fallback where the camera has no matching pixels above the horizon.
import * as T from 'three';

const common=`
 uniform float time,night,under;
 uniform bool hdr;
 vec3 displayColor(vec3 c){return hdr?pow(max(c,vec3(0.)),vec3(2.2)):c;}
 float hash(vec2 p){
   vec3 u=fract(p.xyx*vec3(.1031,.103,.0973));
   u+=dot(u,u.yzx+33.33);
   return fract((u.x+u.y)*u.z);
 }
 float noise(vec2 p){
   vec2 f=fract(p),i=floor(p);
   f=f*f*(3.-2.*f);
   return mix(mix(hash(i),hash(i+vec2(1.,0.)),f.x),
              mix(hash(i+vec2(0.,1.)),hash(i+1.),f.x),f.y);
 }
 // Three rotated interference fields trace moving dappled highlights.
 float lace(vec2 v){
   vec2 p=mod(v,2000.)*4.4;
   float a=time*.72;
   p=vec2(.83*p.x+.55*p.y,.83*p.y-.55*p.x);
   vec2 q=p+.83*sin(p.yx*.9-a)+.64*cos(p*.91+a);
   float k=abs(.36*cos(q.x+a*.5)+.37*cos(q.y-a)+.29*sin(dot(q,vec2(1.,-.83))+.6*a));
   return (.64*exp(-22.*k)+.36*exp(-5.*k))*(.38+.62*sin(q.x*.35)*sin(q.y*.45));
 }
 vec3 haze(vec3 c,float d){
   return mix(c,vec3(.055,.425,.463)*mix(1.,.34,night),smoothstep(0.,1.,under*7.)*(1.-exp(-.061*d)));
 }
`;

const vertex=`
 attribute float waterDepth,chlorine;
 varying float h,pool;
 varying vec3 at;
 void main(){
   h=waterDepth;pool=chlorine;at=position;
   gl_Position=projectionMatrix*viewMatrix*vec4(at,1.);
 }
`;
const lakeSurface=common+`
 uniform sampler2D frame;
 uniform mat4 projectionMatrix;
 uniform vec2 screen;
 uniform float capture;
 varying float h,pool;
 varying vec3 at;
 void main(){
   vec3 v=cameraPosition-at;
   float dist=length(v);
   v=normalize(v);
   float c=clamp(abs(v.y),0.,1.);
   float near=1.-smoothstep(24.,42.,dist);
   vec3 sky=mix(vec3(.79,.877,.915),vec3(.32,.63,.85),sqrt(c));
   vec3 deep=mix(vec3(.095,.376,.394),vec3(.139,.622,.754),pool);
   float dusk=1.-night*.68;
   vec3 water=mix(deep,sky,.07+.38*pow(1.-c,3.0));
   water=mix(water,vec3(.787,.87,.908),smoothstep(120.,1650.,dist)*.69)*dusk;
   // Distant ravine water reflects shade from the high banks. Leave
   // the near-field refraction pass and all other basins unchanged.
   float valley=1.-smoothstep(110.,175.,length((at.xz-vec2(1048.,-2088.))*vec2(1.55,1.)));
   if(valley>0.&&near<1.){
     float glint=noise(at.xz*vec2(.67,5.)+time*.23);
     vec3 canopy=mix(vec3(.098,.153,.155),vec3(.253,.327,.333),.31+.55*c+.14*glint);
     canopy*=1.-.48*night;
     float band=1.-smoothstep(1.,17.,abs(abs(at.z+2059.)-44.+3.*(glint-.5)));
     canopy+=vec3(.49,.31,.10)*night*band*glint*glint;
     water=mix(water,canopy,valley*(1.-near));
   }
   if(capture>.5&&near>.001){
     vec2 w=at.xz*vec2(1.,.68);
     // Capillary ripples oriented along two crossing wave trains.
     float a=sin(dot(w,vec2(1.16,3.8))+time*.92+1.5*noise(w));
     float b=cos(dot(w,vec2(3.51,-2.53))-time*1.14);
     float r=sin(dot(w,vec2(6.72,12.1))+1.7*time+2.*a+1.6*b);
     vec2 rip=vec2(a+.56*b+.73*r,b+.73*a+.54*r)*.042;
     rip+=.043*vec2(noise(w*6.81+time*.58),noise(w*4.43-time*.47))-.021;
     vec3 n=normalize(vec3(rip.x,1.,rip.y));
     float f=clamp(abs(dot(v,n)),0.,1.);
     vec3 reflected=reflect(-v,n);
     vec2 uv=gl_FragCoord.xy/screen;
     vec3 axis=mat3(viewMatrix)*reflected;
     vec4 clip=projectionMatrix*vec4(axis,1.);
     vec2 mirror=clip.xy/max(.001,clip.w)*.5+.5;
     vec3 env=sky*dusk;
     float m=min(min(mirror.x,mirror.y),min(1.-mirror.x,1.-mirror.y));
     env=mix(env,texture2D(frame,clamp(mirror,.002,.998)).rgb,.81*smoothstep(.0,.09,m)*smoothstep(.025,.125,reflected.y));
     vec3 light=normalize(vec3(.355,.753,.735));
     float sun0=max(0.,dot(light,reflected));
     float sparkle=pow(sun0,384.)+pow(sun0,60.)*.25;
     vec3 refracted=refract(-v,n,.75);
     vec2 bend=mat3(viewMatrix)[0].xy*rip.x+mat3(viewMatrix)[2].xy*rip.y;
     vec2 delta=bend*mix(.17,.048,smoothstep(.5,15.,dist))+
       (mat3(viewMatrix)*vec3(refracted.x,0.,refracted.z)).xy*.005;
     vec3 below=texture2D(frame,clamp(uv+delta,.002,.998)).rgb;
     if(hdr)below=pow(max(below,vec3(0.)),vec3(1./2.2));
     vec3 absorption=mix(vec3(.075,.465,.497),vec3(.074,.69,.799),pool)*dusk;
     below=mix(below,absorption,vec3(.30,.14,.085)*min(2.6,.44*h/max(.38,c)));
     float reflectance=.047+.89*pow(1.-f,3.95);
     vec3 detail=mix(below,env,reflectance);
     detail+=dusk*vec3(1.,.93,.65)*sparkle;
     detail+=vec3(.039,.055,.051)*r*dusk;
     if(under>0.){
       // Snell window, with a darker rim beyond the critical angle.
       float opening=smoothstep(.59,.76,f);
       vec3 outside=texture2D(frame,clamp(uv+delta,.002,.998)).rgb;
       detail=mix(vec3(.083,.43,.459)*dusk,mix(outside,vec3(.68,.939,.921)*dusk,.33),opening);
       detail+=dusk*(.22*pow(max(0.,r),3.)+.04*a+.035*b);
       detail=mix(detail,vec3(.14,.67,.665)*dusk,.24);
     }
     water=mix(water,detail,near);
   }
   gl_FragColor=vec4(displayColor(haze(water,dist)),1.);
 }`;

const sand=common+`
 varying float h,pool;
 varying vec3 at;
 void main(){
   vec2 p=at.xz+at.y*vec2(.11,.78);
   float d=distance(cameraPosition,at);
   float shelves=noise(p*.32)*.57+.31*noise(p*1.4)+.12*noise(p*6.1);
   float grain=(noise(p*136.)-.5)*.091;
   float speck=noise(p*12.);
   float ridge=sin(p.y*34.+1.7*sin(p.x*4.)+sin(p.x*8.+p.y*7.))*.022;
   vec3 base=mix(vec3(.274,.43,.316),vec3(.88,.789,.536),smoothstep(.23,.66,shelves));
   base+=ridge+grain+(speck-.5)*.12;
   base*=.71+.29*smoothstep(.1,.38,speck);
   if(pool>.5){
     vec2 seam=abs(fract(p*3.)-.5);
     float tile=1.-smoothstep(.45,.49,max(seam.x,seam.y));
     base=mix(vec3(.48,.72,.72),vec3(.74,.935,.959),tile);
   }
   float caustic=lace(at.xz+at.y*.56)+lace(at.xz*1.35+at.y*.36)*.54;
   vec3 attenuation=exp(-h*mix(vec3(.16,.063,.041),vec3(.22,.047,.01),pool));
   base=(base+caustic*vec3(.82,.93,.66))*attenuation+vec3(.0,.065,.138);
   base*=1.-night*.7;
   gl_FragColor=vec4(displayColor(haze(base,d)),1.);
 }`;

const veil=common+`
 varying vec3 ray;
 void main(){
   vec3 r=normalize(ray);
   vec3 l=normalize(vec3(.32,.86,.59));
   float facing=max(.0,dot(l,r));
   vec2 axes=vec2(dot(r,vec3(l.z,0.,-l.x)),dot(r,cross(l,vec3(l.z,0.,-l.x))));
   float slice=atan(axes.x,axes.y);
   float s=.65*noise(vec2(slice*9.,time*.13))+.35*noise(vec2(slice*34.,time*.195));
   float beams=pow(max(0.,s),3.)*(.16+.59*facing)*smoothstep(-.74,.97,r.y);
   float sun=pow(facing,11.);
   vec3 glow=mix(vec3(.03,.316,.4),vec3(.38,.888,.871),.5+r.y*.5);
   glow+=vec3(.6,.57,.31)*(beams+sun);
   float alpha=.08+.12*smoothstep(-.67,.03,r.y)+.24*sun+beams*.33;
   gl_FragColor=vec4(glow*(1.-night*.73),alpha*smoothstep(.005,.29,under));
 }`;

export function waterArt(scene,g){
 const uniforms={
   time:{value:0},under:{value:0},night:{value:0},capture:{value:0},
   hdr:{value:false},frame:{value:null},screen:{value:new T.Vector2()}
 };
 const surface=new T.Mesh(g,new T.ShaderMaterial({uniforms,vertexShader:vertex,fragmentShader:lakeSurface,
   transparent:true,side:T.DoubleSide,forceSinglePass:true,depthWrite:true}));
 const bed=new T.Mesh(new T.BufferGeometry(),new T.ShaderMaterial({uniforms,vertexShader:vertex,fragmentShader:sand,side:T.DoubleSide}));
 const mist=new T.Mesh(new T.PlaneGeometry(2,2),new T.ShaderMaterial({uniforms,
   vertexShader:`varying vec3 ray;
     void main(){
       ray=transpose(mat3(viewMatrix))*vec3(position.xy/vec2(projectionMatrix[0][0],projectionMatrix[1][1]),-1.);
       gl_Position=vec4(position.xy,0.,1.);
     }`,fragmentShader:veil,
   transparent:true,depthTest:false,depthWrite:false}));
 // The finite visibility of lake water obscures distant shores. Draw a
 // depth-tested background, so fish at eye level retain their silhouettes.
 const limit=new T.Mesh(new T.SphereGeometry(26,24,16),new T.ShaderMaterial({
   uniforms,side:T.BackSide,
   vertexShader:`varying float v;void main(){
     v=normalize(position).y;
     gl_Position=projectionMatrix*vec4(mat3(viewMatrix)*position,1.);
   }`,
   fragmentShader:`uniform bool hdr; uniform float night; varying float v; void main(){
     vec3 c=mix(vec3(.09,.409,.426),vec3(.277,.74,.73),smoothstep(-.17,.85,v));
     c*=1.-night*.65;gl_FragColor=vec4(hdr?pow(c,vec3(2.2)):c,1.);
   }`
 }));
 limit.frustumCulled=false;
 mist.frustumCulled=false;
 mist.renderOrder=11;
 surface.renderOrder=-5;
 surface.name='Clear water · mapped shores';
 bed.name='Shoal · illustrative depth';
 mist.name='Submerged light';
 surface.onBeforeRender=renderer=>{
   if(!uniforms.capture.value)return;
   const scr=renderer.getDrawingBufferSize(uniforms.screen.value);
   const type=renderer.getRenderTarget()?.texture.type??T.UnsignedByteType;
   let tex=uniforms.frame.value;
   if(!tex||tex.type!==type||tex.image.width!==scr.x||tex.image.height!==scr.y){
     tex?.dispose();
     tex=uniforms.frame.value=new T.FramebufferTexture(scr.x,scr.y);
     tex.type=type;tex.magFilter=tex.minFilter=T.LinearFilter;
   }
   renderer.copyFramebufferToTexture(tex);
 };
 scene.add(surface,bed,mist,limit);
 function update(near,t,night,submersion){
   uniforms.time.value=(t%10000000)*.001;
   uniforms.under.value=submersion;
   uniforms.night.value=+night;
   uniforms.capture.value=+near;
   bed.visible=near;
   mist.visible=submersion>0;limit.visible=submersion>.016;
 }
 return {bed,uniforms,update};
}

// Original North American freshwater types. A single instance carries every
// patch of coloration. Tail flexion and paddle motion are per-vertex.
const livingVertex=`
  attribute vec3 tint;
  attribute float bend;
  uniform float time;
  varying vec3 at,shade,norm;
  void main(){
    vec3 p=position;
    vec4 anchor=instanceMatrix[3];
    float period=anchor.x*.65+anchor.z*.72;
    if(bend>0.)p.z+=bend*sin(8.6*time+period+p.x*9.);
    if(bend<0.)p.y+=bend*sin(3.3*time+period+p.x*7.2);
    norm=normalize(mat3(instanceMatrix)*normal);
    shade=tint;
    at=(instanceMatrix*vec4(p,1.)).xyz;
    gl_Position=projectionMatrix*viewMatrix*vec4(at,1.);
  }`;
const livingFragment=common+`
 varying vec3 at,shade,norm;
 void main(){
   vec3 n=normalize(norm);
   float light=max(dot(normalize(vec3(.34,.88,.54)),n),0.);
   vec3 c=shade*(.59+.53*light);
   float d=distance(cameraPosition,at);
   float waves=lace(at.xz+at.y*.56);
   c+=vec3(.93,1.,.69)*waves*(.31+.43*light);
   c+=vec3(.12,.18,.17)*pow(1.-abs(dot(n,normalize(cameraPosition-at))),4.);
   c*=vec3(.87,.96,1.);
   c+=vec3(.012,.055,.084);
   c=mix(c,vec3(.23,.487,.436),smoothstep(4.,33.,d)*.52);
   gl_FragColor=vec4(displayColor(haze(c*(1.-night*.7),d)),1.);
 }`;

function prototype(name){
 const acc={position:[],normal:[],tint:[],bend:[]};
 function oval(color,x,y,z,rx,ry,rz,angle=0,yaw=0,wave=0,tier=0){
   const v=tier<0?new T.IcosahedronGeometry(1,0):new T.SphereGeometry(1, tier>0?10:5,tier>0?6:3);
   v.scale(rx,ry,rz).rotateZ(angle).rotateY(yaw).translate(x,y,z);
   const rgb=new T.Color(color).convertLinearToSRGB();
   const {position:p,normal:n}=v.attributes;
   const base=acc.bend.length;
   for(let i=0;i<p.count;i++){
     acc.position.push(p.getX(i),p.getY(i),p.getZ(i));
     acc.normal.push(n.getX(i),n.getY(i),n.getZ(i));
     acc.tint.push(rgb.r,rgb.g,rgb.b);
     let flex=wave;
     if(name==='sunfish'||name==='bass')flex=Math.max(-p.getX(i)-.05,0)*.29;
     if(name==='weed')flex=.17*Math.max(0,p.getY(i))**2;
     acc.bend.push(flex);
   }
   if(v.index)for(const i of v.index.array)indices.push(base+i);
   else for(let i=0;i<p.count;i++)indices.push(base+i);
   v.dispose();
 }
 const indices=[];
 const sides=[-1,1];
 if(name==='sunfish'||name==='bass'){
   const blue=name==='sunfish',fin=blue?0xd39b4f:0x80886a;
   oval(fin,-.044,.081,0,.125,.043,.009,.16,0,0,-1);
   for(const s of sides)oval(fin,-.238,s*.029,0,.069,.029,.008,-s*.59);
   const sy=blue?.107:.081;
   oval(blue?0x6f9347:0x8b9f83,0,0,0,.208,sy,.052,0,0,0,1);
   oval(blue?0xf2b738:0xe4daae,.027,-sy*.51,0,.139,sy*.55,.044,0,0,0,1);
   oval(blue?0x49652c:0x4d6a53,-.017,sy*.47,0,.163,sy*.48,.045);
   for(const s of sides){
     if(blue){
       for(let j=-2;j<=1;j++){
         const x=j*.036-.025;
         oval(0x3f6036,x,.025,s*(.048-x*x*.66),.008,.046,.005,-.12);
       }
       oval(0x112c2b,.073,.02,s*.048,.024,.021,.006);
       oval(0x61c2d2,.114,-.012,s*.042,.036,.008,.005,.21,.21*s);
     }else oval(0x394f36,-.007,.003,s*.044,.155,.014,.011);
     oval(fin,.039,-.025,s*.053,.063,.019,.005,.33,-s*.16);
     oval(0xffde6c,.144,.021,s*.038,.019,.019,.007);
     oval(0x0d1c23,.147,.021,s*.043,.013,.013,.006);
     oval(0xf2f7e8,.153,.026,s*.049,.004,.004,.002);
   }
   oval(0x432c1b,.201,-.014,0,.009,.004,.018);
 }else if(name==='slider'){
   oval(0xb1a057,0,-.04,0,.185,.053,.153,0,0,0,1);
   oval(0x5c552c,-.01,0,0,.197,.107,.151,0,0,0,1);
   for(let i=-1;i<=1;i++){
     oval(0x797434,i*.092,.092-.015*Math.abs(i),0,.056,.025,.061,-.26*i,0,0,-1);
     for(const s of sides)
       oval(0x847943,i*.095,.055-.015*Math.abs(i),s*.095,.058,.037,.043,-.26*i,0,0,-1);
   }
   oval(0x535d2e,.198,.013,0,.112,.039,.039,.19);
   oval(0x728245,.278,.041,0,.072,.052,.057,.16,0,0,1);
   for(const s of sides){
     oval(0xeac643,.25,.024,s*.046,.076,.008,.005,.23);
     oval(0xd74b24,.243,.05,s*.051,.027,.009,.005,.31);
     oval(0xeec656,.296,.056,s*.051,.013,.013,.008);
     oval(0x192117,.299,.056,s*.057,.007,.01,.004);
     oval(0x717d49,.133,-.032,s*.155,.112,.023,.036,.03,s*.81,-.032);
     oval(0x525f2e,-.154,-.035,s*.112,.08,.031,.041,.09,s*.39,-.026);
   }
   oval(0x686b3b,-.197,-.038,0,.063,.018,.019,.12);
 }else if(name==='weed'){
   for(let i=0;i<6;i++){
     const t=i*2.4,h=.11+.13*(.5+.5*Math.sin(i*13.));
     oval([0x718c21,0x88a536,0x4f731f][i%3],.064*Math.cos(t),h-.024,-.064*Math.sin(t),
       .044,h+.044,.022,-.47+(i%3)*.17,t);
   }
 }else if(name==='wood'){
   oval(0x594331,0,.055,0,1.1,.145,.13,.049,0,0,-1);
   oval(0x7f6040,.22,.165,0,.44,.062,.074,.38,.56,0,-1);
   oval(0x677c38,-.42,.162,.057,.39,.039,.101,.012,0,0,-1);
   oval(0x986942,-1.031,.008,.02,.05,.101,.105,0,0,0,-1);
 }else{
   const warm=name==='ochre';
   oval(warm?0x927c5d:0x606663,0,.045,0,.46,.246,.351,.25,0,0,-1);
   oval(warm?0x6e6b54:0x465657,.36,.035,.18,.21,.169,.169,.17,0,0,-1);
   oval(warm?0xc1a16e:0x86867b,-.24,.025,.29,.113,.088,.104,.12,0,0,-1);
 }
 const g=new T.BufferGeometry();
 for(const [key,arr] of Object.entries(acc))g.setAttribute(key,new T.Float32BufferAttribute(arr,key==='bend'?1:3));
 g.setIndex(indices);
 return g;
}

export function ecosystem(scene,sample,uniforms){
 const material=new T.ShaderMaterial({uniforms,vertexShader:livingVertex,fragmentShader:livingFragment});
 const bank={},swimmers=[];
 const group=new T.Group();
 group.name='Underwater habitat';
 scene.add(group);
 for(const [name,max] of Object.entries({sunfish:17,bass:9,slider:4,weed:86,wood:9,ochre:72,stone:72})){
   const mesh=bank[name]=new T.InstancedMesh(prototype(name),material,max);
   mesh.frustumCulled=false;
   mesh.count=0;
   mesh.name=name;
   group.add(mesh);
 }
 const pivot=new T.Object3D();
 function set(name,i,x,y,z,r,scale){
   pivot.position.set(x,y,z);pivot.rotation.y=r;
   pivot.scale.setScalar(scale);
   pivot.updateMatrix();
   bank[name].setMatrixAt(i,pivot.matrix);
 }
 function reserve(name){
   const mesh=bank[name];
   return mesh.count<mesh.instanceMatrix.count?mesh.count++:-1;
 }
 function plant(cx,cz){
   swimmers.length=0;
   for(const obj of group.children)obj.count=0;
   let seed=0;
   function rand(){return (seed=(Math.imul(1664525,seed)+1013904223)>>>0)/4294967296;}
   function scatter(name,x,z,r,scale){
     const s=sample(x,z,true);
     if(!s||s.pool||s.depth<1.12)return;
     const i=reserve(name);
     if(i>=0)set(name,i,x,s.bed-.025,z,r,scale);
   }
   function shoal(name,x,z,sub,radius,phase,rate,scale){
     const s=sample(x,z,true);
     if(!s||s.pool||s.depth<sub+.64)return;
     for(let i=0;i<12;i++){
       const a=i*Math.PI/6;
       const t=sample(x+(radius+.36)*Math.cos(a),z+(radius+.36)*Math.sin(a),true);
       if(!t||t.pool||t.depth<sub+.59)return;
     }
     const i=reserve(name);
     if(i>=0)swimmers.push({name,x,z,sub,radius,phase,rate,i,scale});
   }
   // Open-water exhibit along the main swim bearing, in the natural lake.
   // These are illustrative animal positions, not wildlife observations.
   if(Math.hypot(cx+312,cz-1421)<24){
     for(let j=0;j<5;j++)shoal('sunfish',-312.95+j*.45,1416.96+(j%3)*.45,1.57+j*.13,1.12,j*.34,.38,.91+(j%3)*.16);
     shoal('slider',-313.56,1416.65,1.96,.81,1.2,.36,1.27);
     shoal('bass',-311.5,1415.15,1.28,1.42,3.1,-.33,1.64);
   }
   const spots=[];
   for(let i=Math.floor(cx/2)-10;i<=Math.floor(cx/2)+10;i++)
   for(let j=Math.floor(cz/2)-10;j<=Math.floor(cz/2)+10;j++){
     const d=(2*i-cx)**2+(2*j-cz)**2;
     if(d<380)spots.push({i,j,d});
   }
   spots.sort((a,b)=>a.d-b.d);
   for(const {i,j,d} of spots){
     seed=(Math.imul(i,17371617)^Math.imul(j,268582193))>>>0;
     const x=i*2+rand()*2,z=j*2+rand()*2;
     const s=sample(x,z,true);
     if(!s||s.pool)continue;
     if(rand()<.12)scatter('wood',x,z,rand()*6.28,.54+.56*rand());
     const stones=rand()<.37?3:1;
     for(let k=0;k<stones;k++){
       const scale=rand()**2;
       scatter(rand()>.41?'ochre':'stone',x+rand()-.5,z+rand()-.5,rand()*6.28,.17+scale*(k?.49:1.06));
     }
     if(rand()<.41){
       const n=d<85?4:1;
       for(let k=0;k<n;k++)scatter('weed',x+rand(),z+rand(),rand()*6.28,.52+rand()*.64);
     }
     if(rand()<.15){
       const name=rand()<.15?'slider':rand()<.47?'bass':'sunfish';
       const r=s.kind==='creek'?.37:.65+rand()*.74;
       const sub=.41+rand()*Math.max(.11,s.depth-1.35);
       shoal(name,x,z,sub,r,rand()*6.28,(rand()>.5?1:-1)*(.22+rand()*.26),.73+rand()*.71);
     }
   }
   for(const obj of group.children)obj.instanceMatrix.needsUpdate=true;
 }
 function update(near,t){
   group.visible=near;
   if(!near)return;
   for(const {x,z,name,phase,rate,radius,i,scale,sub} of swimmers){
     const a=t*.001*rate+phase;
     const u=x+radius*Math.cos(a),v=z+radius*Math.sin(a);
     const s=sample(u,v,true);
     const angle=(rate>0?-.5:.5)*Math.PI-a;
     if(!s||s.pool||s.depth<sub+.57){ set(name,i,x,-200,z,angle,.001);continue; }
     set(name,i,u,s.surface-sub+.084*Math.sin(3*a),v,angle,scale);
   }
   for(const name of ['sunfish','bass','slider'])bank[name].instanceMatrix.needsUpdate=true;
 }
 return {plant,update};
}
