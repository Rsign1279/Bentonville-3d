// A local probe captures the room once. Box projection keeps the beams,
// clerestory and wall lettering anchored as the swimmer moves past them.
// Refract into the actual rectangular basin, so there is no missing scenery
// around the viewport boundaries and no full-size render target per frame.
import * as T from 'three';
import {X,Z,surface,bed} from './basin.js';

const vertex=`
varying vec3 poolP;
void main(){
  poolP=(modelMatrix*vec4(position,1.)).xyz;
  gl_Position=projectionMatrix*viewMatrix*vec4(poolP,1.);
}
`;

const waveVertex=vertex.replace('void main(){', 'uniform float clock;\nvoid main(){')
  .replace('gl_Position=',`
    vec2 uv=poolP.xz;
    float edge=min(${X}-abs(uv.x),${Z}-abs(uv.y));
    float swell=.009*sin(dot(uv,vec2(1.8,3.4))+1.3*clock)
               +.005*sin(dot(uv,vec2(-4.3,2.5))-1.8*clock);
    poolP.y+=swell*smoothstep(0.,.38,edge);
    gl_Position=`);

const tiles=`
varying vec3 poolP;
uniform float clock;
uniform vec3 light;
const vec2 span=vec2(${X},${Z});
const float topY=${surface};
const float floorY=${bed};
float cell(vec2 v) {
  vec3 p=fract(v.xyx*vec3(.1031,.11369,.13787));
  p+=dot(p,p.yzx+19.19);
  return fract((p.x+p.y)*p.z);
}
float stripe(float x,float a) {
  float s=min(.11,.5*fwidth(x)+.001);
  return 1.-smoothstep(a-s,a+s,abs(x));
}
float caustic(vec2 uv) {
  vec2 a=uv*3.55;
  float t=clock*.67;
  a+=.32*sin(a.yx*1.81+t)+.17*sin(a.xy*2.43-t*1.4);
  const mat2 spin=mat2(.8,-.6,.6,.8);
  float v=1.;
  for(int i=0;i<3;i++){
    a=spin*a*1.32;
    float y=sin(a.x+t)+cos(a.y-t*.8)+sin(.76*a.x-.82*a.y+.54*t);
    v=min(v,abs(y));
    t+=.61;
  }
  return exp(-18.*v)+.34*exp(-4.*v);
}
vec3 mist(vec3 col,float travel,float depth) {
  vec3 transmitted=exp(-vec3(.305,.100,.067)*travel);
  return mix(vec3(.012,.34,.405)*exp(-.085*depth),col,transmitted);
}
vec3 pottery(vec3 p,float travel) {
  bool base=p.y<floorY+.001;
  bool side=abs(p.x)>span.x-.001;
  vec2 uv=base?p.xz:vec2(side?p.z:p.x,p.y);
  vec2 st=uv*8.;
  vec2 g=abs(fract(st)-.5);
  float fade=1.-smoothstep(.34,.85,length(fwidth(st)));
  float border=fade*smoothstep(.448,.50,max(g.x,g.y));
  float depth=max(0.,topY-p.y);
  float lane=mod(p.x,2.10)-1.05;
  float toEnd=span.y-abs(p.z);
  float ink=0.;
  if(base){
    ink=max(stripe(lane,.108)*smoothstep(1.82,1.91,toEnd),
      stripe(toEnd-1.90,.098)*stripe(lane,.52));
    for(int k=0;k<2;k++){
      float sideX=float(k)*12.-6.;
      float y=abs(p.x-sideX);
      if(y<.17 && abs(p.z)<.73){
        ink=max(ink,.56+.34*sin(p.z*191.));
      }
    }
  }else{
    ink=side?0.:max(stripe(lane,.10),stripe(depth-.53,.103)*stripe(lane,.52));
    if(depth<.14)ink=.91;
  }
  vec3 glaze=mix(vec3(.665,.859,.902),vec3(.01,.075,.162),ink);
  glaze*=1.-.18*border+.094*fade*(cell(floor(st))-.5);
  float edge=base?min(span.x-abs(p.x),toEnd):p.y-floorY;
  float caust=caustic(uv+p.y*vec2(.19,.29));
  float lum=.75+.19*cos(uv.x*.8+.3*sin(uv.y))+.65*caust;
  lum*=.65+.35*smoothstep(0.,.98,edge);
  if(base){
    // Diffuse shadows from the ropes and submerged ladder frames.
    float rope=mod(p.x+.68+1.05,2.10)-1.05;
    lum*=1.-.19*exp(-28.*rope*rope)*smoothstep(.6,1.,span.x-abs(p.x+.68));
    float rail=abs(abs(p.x+.22)-5.25)-.36;
    lum*=1.-.22*exp(-86.*rail*rail)*smoothstep(10.21,10.87,p.z);
  }
  // Recessed tile lights on the two long walls.
  if(side&&!base){
    vec2 d=vec2(mod(p.z+2.3,4.6)-2.3,p.y+.72);
    glaze+=vec3(.64,.87,1.16)*exp(-6.*dot(d,d))+
      vec3(1.9,2.4,2.5)*(1.-smoothstep(.117,.132,length(d)));
  }
  return mist(glaze*lum*light,travel,depth);
}
vec3 sunRays(vec3 ray,vec3 p,float travel){
  // Integrate a moving window pattern along the visible submerged segment.
  float shafts=0.;
  for(int i=0;i<6;i++){
    vec3 s=p-ray*min(travel,10.)*((float(i)+.5)/6.);
    vec2 h=s.xz+vec2(-.42,.29)*(topY-s.y);
    float beam=sin(h.x*8.1+sin(h.y*.8+clock*.31))*.34+
               sin(h.x*4.9+h.y*2.2+clock*.19)*.42+
               sin(h.x*13.1-h.y*3.5+clock*.37)*.24;
    shafts+=smoothstep(.28,.92,beam)*smoothstep(-2.3,.2,s.y);
  }
  return light*vec3(.026,.051,.067)*shafts*smoothstep(0.,4.,travel);
}
`;
const finish=`
#include <tonemapping_fragment>
#include <colorspace_fragment>
`;
const basin=tiles+`
void main(){
  vec3 p=poolP;
  float d=length(p-cameraPosition);
  vec3 c=pottery(p,d);
  if(cameraPosition.y<topY)c+=sunRays(normalize(p-cameraPosition),p,d);
  gl_FragColor=vec4(c,1.);
  ${finish}
}
`;
const polish=tiles+`
  varying vec3 steelN;
  void main(){
    vec3 n=normalize(steelN),v=normalize(poolP-cameraPosition);
    vec3 r=reflect(v,n);
    float sheen=.45+.31*cos(16.*r.y+.9*sin(r.x*7.));
    float lobe=pow(max(0.,dot(r,normalize(vec3(.39,.71,.24)))),22.);
    float keyed=pow(max(0.,n.x*.45+n.z*.35+.22),8.);
    vec3 steel=vec3(.43,.55,.61)*sheen+.09+vec3(.64,.81,1.)*(lobe+keyed);
    if(poolP.y<topY){
      steel*=.82+.66*caustic(poolP.xy);
      steel=mist(steel,distance(cameraPosition,poolP),topY-poolP.y);
    }
    gl_FragColor=vec4(steel*light,1.);
    ${finish}
  }
`;
const water=tiles+`
uniform samplerCube hall;
vec3 walls(vec3 p,vec3 r){
  vec3 bounds=vec3(sign(r.x)*10.38,6.38,sign(r.z)*14.38);
  vec3 t=(bounds-p)/(sign(r)*max(abs(r),vec3(.0001))+vec3(1e-7));
  float hit=min(min(t.x,t.z),t.y);
  return textureCube(hall,p+r*hit-vec3(0.,.28,0.)).rgb;
}
vec3 bedHit(vec3 p,vec3 r,float eye){
  vec3 bounds=vec3(sign(r.x)*span.x,floorY,sign(r.z)*span.y);
  vec3 t=(bounds-p)/(sign(r)*max(abs(r),vec3(.0001))+vec3(1e-7));
  float hit=max(0.,min(min(t.x,t.z),t.y));
  return pottery(p+r*hit,hit+eye);
}
vec3 slope(vec2 p) {
  float t=clock;
  vec2 a=vec2(.008,-.027)*sin(dot(vec2(3.1,5.2),p)+t*1.9);
  a+=vec2(.019,.012)*sin(dot(vec2(6.2,-4.6),p)-t*2.1);
  a+=vec2(-.014,.011)*sin(dot(vec2(5.45,10.45),p)+t*1.6);
  a+=vec2(.016,.009)*sin(dot(vec2(13.7,-9.8),p)+sin(6.*p.x+t)-t*1.91);
  a+=vec2(.011,.008)*sin(dot(vec2(18.4,21.9),p)+sin(11.*p.y-t)+t*2.4);
  float d=distance(p,cameraPosition.xz);
  a+=.042*sin(25.*d-t*5.)*exp(-1.9*d)*normalize(p-cameraPosition.xz+.001)*
     (1.-smoothstep(.3,1.,abs(cameraPosition.y-topY)));
  return normalize(vec3(a.x,1.,a.y));
}
void main(){
  vec3 p=poolP,ray=normalize(p-cameraPosition),n=slope(p.xz);
  bool wet=cameraPosition.y<topY;
  float distanceToEye=distance(p,cameraPosition);
  float cosine=clamp(abs(dot(ray,n)),0.,1.);
  float reflectance=.021+.979*pow(1.-cosine,5.);
  vec3 c;
  if(!wet){
    vec3 incidence=refract(ray,n,.75019);
    vec3 reflected=reflect(ray,n);
    reflected.y=max(.012,reflected.y);
    vec3 clear=bedHit(p,incidence,0.);
    vec3 room=walls(p,reflected);
    float sheen=smoothstep(.82,1.,max(room.r,max(room.g,room.b)));
    c=mix(clear,room,clamp(reflectance*.77+.091,0.,.85));
    c+=vec3(.47,.61,.68)*sheen*(.12+.44*reflectance);
    c=mix(c,vec3(.038,.44,.52)*light,.099);
  }else{
    vec3 r=reflect(ray,n);r.y=min(-.012,r.y);
    vec3 ceiling=refract(ray,-n,1.333);
    vec3 reflected=bedHit(p,r,distanceToEye);
    if(dot(ceiling,ceiling)<.01)c=reflected;
    else c=mix(mist(walls(p,ceiling),distanceToEye,.08),reflected,reflectance);
    c+=sunRays(ray,p,distanceToEye);
  }
  float ladder=(1.-smoothstep(.40,.59,abs(abs(p.x)-5.25)))*smoothstep(10.58,11.16,p.z);
  gl_FragColor=vec4(c,wet?.978:mix(.94,.49,ladder));
  ${finish}
}
`;

export function lapWater(scene,asset,mobile) {
  const probe=new T.WebGLCubeRenderTarget(mobile?96:192,{generateMipmaps:true,minFilter:T.LinearMipMapLinearFilter});
  const cube=new T.CubeCamera(.038,75,probe);
  cube.position.set(0,.28,0);
  const uniforms={clock:{value:0},light:{value:new T.Vector3(1,1,1)},hall:{value:probe.texture}};
  const solid=new T.ShaderMaterial({uniforms,vertexShader:vertex,fragmentShader:basin});
  const liner=asset.root.getObjectByName('basin');
  liner.material=solid;
  const steel=new T.ShaderMaterial({uniforms,fragmentShader:polish,
    vertexShader:vertex.replace('void main(){','varying vec3 steelN;\nvoid main(){steelN=normal;')});
  asset.root.getObjectByName('ladder').material=steel;
  const liquid=new T.ShaderMaterial({uniforms,vertexShader:waveVertex,fragmentShader:water,
    transparent:true,side:T.DoubleSide,depthWrite:false,forceSinglePass:true});
  const surfaceMesh=new T.Mesh(new T.PlaneGeometry(X*2,Z*2,mobile?32:64,mobile?44:88),liquid);
  surfaceMesh.rotation.x=-Math.PI*.5;
  surfaceMesh.position.y=surface;
  scene.add(surfaceMesh);
  let captured=null;
  function update(renderer,time,night) {
    uniforms.clock.value=time*.001;
    uniforms.light.value.set(...(night?[.60,.77,.86]:[1,1,1]));
    if(captured===night)return;
    // Exclude the water itself from the probe to avoid texture feedback.
    surfaceMesh.visible=false;
    try {cube.update(renderer,scene);captured=night;}
    finally {surfaceMesh.visible=true;}
  }
  function dispose(){
    probe.dispose();liquid.dispose();solid.dispose();steel.dispose();
    surfaceMesh.geometry.dispose();
  }
  return {update,dispose};
}
