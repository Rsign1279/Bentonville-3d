import * as T from 'three';
import {ridge} from './ridge.js';

const profiles=['low','medium','high','ultra'];
// Latitude, seasonal declination and solar hour angle. East / up / south.
function solar(hour){
  const rad=Math.PI/180,lat=36.37*rad,d=-4*rad,a=15*(hour-12)*rad;
  return new T.Vector3(-Math.cos(d)*Math.sin(a),
    Math.sin(lat)*Math.sin(d)+Math.cos(lat)*Math.cos(d)*Math.cos(a),
    Math.sin(lat)*Math.cos(d)*Math.cos(a)-Math.cos(lat)*Math.sin(d)).normalize();
}

// Stable, nested orthographic cascades allow reusing static shadow maps
// while turning. Blend across the overlap, keeping sun irradiance constant.
function cascadeShader(){
  // GLTFLoader uses fragment derivatives for primitives without vertex normals.
  // A zero vector normalized for shadow bias can otherwise yield NaN on WebGL.
  T.ShaderChunk.shadowmap_vertex=T.ShaderChunk.shadowmap_vertex.replace(
    'inverseTransformDirection( transformedNormal, viewMatrix )',
    '(dot(transformedNormal,transformedNormal)>.00001?inverseTransformDirection( transformedNormal, viewMatrix ):vec3(0.,1.,0.))');
  const k='lights_fragment_begin',hook='getDirectionalLightInfo( directionalLight, directLight );';
  if(!T.ShaderChunk[k].includes(hook))throw Error('Directional shader changed');
  T.ShaderChunk[k]=T.ShaderChunk[k].replace(hook,hook+`
    #if defined( USE_SHADOWMAP ) && NUM_DIR_LIGHT_SHADOWS == 2
      #if UNROLLED_LOOP_INDEX == 0
        directLight.color *= smoothstep(31.,48.,length(geometryPosition));
      #else
        directLight.color *= 1.-smoothstep(31.,48.,length(geometryPosition));
      #endif
    #elif defined( USE_SHADOWMAP ) && NUM_DIR_LIGHT_SHADOWS == 3
      #if UNROLLED_LOOP_INDEX == 0
        directLight.color *= smoothstep(105.,140.,length(geometryPosition));
      #elif UNROLLED_LOOP_INDEX == 1
        directLight.color *= 1.-smoothstep(31.,48.,length(geometryPosition));
      #else
        directLight.color *= smoothstep(31.,48.,length(geometryPosition))-smoothstep(105.,140.,length(geometryPosition));
      #endif
    #endif`);
}

function reflection(dir){
  const w=128,h=64,pixels=new Uint16Array(w*h*4),v=new T.Vector3();
  for(let j=0;j<h;j++)for(let i=0;i<w;i++){
    const a=((i+.5)/w-.5)*Math.PI*2,b=((j+.5)/h-.5)*Math.PI;
    v.set(Math.cos(a)*Math.cos(b),Math.sin(b),Math.sin(a)*Math.cos(b));
    const y=Math.max(0,v.y),sun=18*Math.pow(Math.max(0,v.dot(dir)),255);
    const c=v.y<.07*Math.sin(a*7)+.04*Math.cos(a*19)?[.19,.22,.15]:[1.1-.74*y+sun,1.21-.59*y+.91*sun,1.28-.16*y+.79*sun];
    pixels.set([...c,1].map(x=>T.DataUtils.toHalfFloat(x)),(j*w+i)*4);
  }
  const env=new T.DataTexture(pixels,w,h,T.RGBAFormat,T.HalfFloatType);
  env.mapping=T.EquirectangularReflectionMapping;env.needsUpdate=true;
  return env;
}

function optics(renderer){
  const target=new T.WebGLRenderTarget(1,1,{type:renderer.extensions.has('EXT_color_buffer_float')?T.HalfFloatType:T.UnsignedByteType});
  target.depthTexture=new T.DepthTexture(1,1,T.UnsignedIntType);
  const scene=new T.Scene(),eye=new T.OrthographicCamera(-1,1,1,-1,0,2);
  const size=new T.Vector2(),clip=new T.Vector2();
  const m=new T.ShaderMaterial({depthTest:false,depthWrite:false,
    uniforms:{photo:{value:target.texture},depthMap:{value:target.depthTexture},size:{value:size},clipRange:{value:clip}},
    vertexShader:'varying vec2 st;void main(){st=uv;gl_Position=vec4(position.xy,0.,1.);}',
    fragmentShader:`uniform sampler2D photo,depthMap; uniform vec2 size,clipRange; varying vec2 st;
    float distanceAt(vec2 uv){
      float z=texture2D(depthMap,uv).r;
      return clipRange.x/(1.-z+z*clipRange.x/clipRange.y);
    }
    void main(){
      float d=distanceAt(st),ao=0.;
      vec3 c=texture2D(photo,st).rgb,soft=c,bloom=vec3(0.);
      float r=clamp(75./d,1.8,8.);
      vec2 dir=vec2(.913,.407);
      for(int i=0;i<8;i++){
        dir=mat2(-.737,.676,-.676,-.737)*dir;
        vec2 off=dir/size;
        float gap=d-distanceAt(st+off*r*(.3+float(i)*.1));
        ao+=smoothstep(.012,.16,gap)*(1.-smoothstep(.32,1.6,gap));
        vec3 lit=texture2D(photo,st+off*(2.+float(i)*1.42)).rgb;
        bloom+=max(lit-vec3(.94),vec3(0.));
        soft+=texture2D(photo,st+off*1.25).rgb;
      }
      c=mix(c,soft/9.,.16*smoothstep(85.,360.,d)+.44*(1.-smoothstep(.1,1.2,d)));
      c=c*(1.-ao*.054)+bloom*.032;
      // Gentle highlight shoulder, warm midtones and cooler shadows.
      c*=vec3(1.06,1.014,.976);
      c+=vec3(.001,.003,.006)*(1.-smoothstep(0.,.25,dot(c,vec3(.333))));
      c=1.18*c/(1.+.55*c);
      c*=1.-.24*dot(st-.5,st-.5);
      gl_FragColor=vec4(c,1.);
      #include <colorspace_fragment>
    }`});
  scene.add(new T.Mesh(new T.PlaneGeometry(2,2),m));
  return (world,camera)=>{
    renderer.getDrawingBufferSize(size);
    target.setSize(size.x,size.y);clip.set(camera.near,camera.far);
    renderer.setRenderTarget(target);renderer.render(world,camera);
    renderer.setRenderTarget(null);renderer.render(scene,eye);
  };
}

export function graphics(renderer,scene,sun,sky,cfg,mobile){
  cascadeShader();
  const gl=renderer.getContext(),ext=gl.getExtension('WEBGL_debug_renderer_info');
  const device=ext?gl.getParameter(ext.UNMASKED_RENDERER_WEBGL):gl.getParameter(gl.RENDERER);
  const soft=/swiftshader|llvmpipe|softpipe|software|basic render/i.test(device);
  const auto=soft||navigator.deviceMemory<4?0:mobile||navigator.hardwareConcurrency<=4||gl.getParameter(gl.MAX_TEXTURE_SIZE)<8192?1:2;
  const post=optics(renderer),suns=[sun,new T.DirectionalLight(),new T.DirectionalLight()];
  const direction=solar(9.05),env=reflection(direction),mountains=[ridge(cfg,2),ridge(cfg)];
  scene.add(...mountains);
  sky.material.uniforms.solarDir={value:direction};
  sky.material.uniforms.linearSky={value:false};
  let level=-1,shade=-1;
  function select(name){
    const q=profiles.includes(name)?profiles.indexOf(name):auto;
    if(q===level)return;
    level=q;shade=-1;
    const n=[0,1,2,3][q];
    renderer.shadowMap.enabled=n>0;
    renderer.shadowMap.needsUpdate=true;
    for(const [i,l] of suns.entries()){
      if(i>0){scene.remove(l,l.target);if(i<n)scene.add(l,l.target);}
      if(l.shadow.map){l.shadow.map.dispose();l.shadow.map=null;}
      l.castShadow=i<n;
      const b=i===0?(q===1?166:335):i===1?58:172;
      Object.assign(l.shadow.camera,{left:-b,right:b,top:b,bottom:-b,near:12,far:2400});
      l.shadow.camera.updateProjectionMatrix();
      l.shadow.mapSize.setScalar(q===3?2048:q===2?(i===1?1536:2048):1024);
      l.shadow.bias=i===1?-.000009:-.000038;l.shadow.normalBias=i===1?.018:.11;
    }
    mountains[0].visible=q<2;mountains[1].visible=q>=2;
    scene.environment=q>0?env:null;
    renderer.domElement.dataset.quality=profiles[q];
    renderer.domElement.dataset.cascades=n;
    sky.material.uniforms.linearSky.value=q>=2;
  }
  function update(pos,y,dark){
    scene.environmentIntensity=.25-.21*dark;
    if(dark!==shade)direction.copy(solar(dark===.73?17.43:9.05));
    for(let i=0;i<Math.max(level,1);i++){
      const l=suns[i],c=l.target.position;
      if(i){l.intensity=sun.intensity;l.color.copy(sun.color);}
      const radius=[92,9,27][i];
      if(shade!==dark||Math.hypot(c.x-pos.x,c.z-pos.z)>radius){
        c.set(pos.x,y,pos.z);l.position.copy(c).addScaledVector(direction,1100);
        renderer.shadowMap.needsUpdate=level>0;
      }
    }
    shade=dark;
  }
  function ratio(){
    return Math.min(devicePixelRatio,[mobile?.75:.60,1,1.5,2][level],
      Math.sqrt([520000,1240000,2350000,5200000][level]/(innerWidth*innerHeight)));
  }
  return {select,update,ratio,soft,get level(){return level;},get name(){return profiles[level];},
    draw(camera){if(level>1)post(scene,camera);else renderer.render(scene,camera);}};
}
