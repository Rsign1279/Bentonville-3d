import * as T from 'three';

// Original sky gradient and a cloud field projected onto an elevated horizontal
// layer. All calculations here and in the water material use world coordinates.
const skySource=`
varying vec3 d;
uniform float dark;
uniform vec3 solarDir;
uniform bool linearSky;
float hash(vec2 p) {
 vec3 a=fract(vec3(p.xyx)*vec3(.1031,.11369,.13787));
 a+=dot(a,a.yzx+19.19);
 return fract((a.x+a.y)*a.z);
}
float noise(vec2 p){
 vec2 i=floor(p),f=fract(p); f=f*f*(3.-2.*f);
 return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1)),f.x),f.y);
}
void main(){
 vec3 v=normalize(d);
 float h=max(0.,v.y);
 vec2 p=v.xz/(.15+h)*vec2(3.4,5.4);
 float c=noise(p)*.58+noise(p*2.07)*.26+noise(p*4.14)*.11+noise(p*8.29)*.05;
 float clouds=smoothstep(.52,.73,c)*smoothstep(.02,.38,h);
 vec3 day=mix(vec3(.84,.89,.925),vec3(.22,.51,.79),pow(h,.58));
 day=mix(day,vec3(.99,.974,.922),clouds*.87);
 float glare=max(dot(v,solarDir),0.);
 // Approximate Rayleigh and forward-scattering aerosol phase functions.
 float g=.76;
 float phase=(1.-g*g)/pow(1.+g*g-2.*g*glare,1.5);
 float path=1./max(.09,h+.055);
 vec3 scatter=1.-exp(-vec3(.042,.081,.141)*path);
 day=mix(day,day*.86+scatter*(.64+.23*glare*glare),.48);
 day+=vec3(1.,.921,.79)*(.022*phase+1.9*smoothstep(.999971,.999992,glare))*(1.-.83*clouds);
 vec3 dusk=mix(vec3(.17,.217,.32),vec3(.022,.039,.092),pow(h,.48));
 dusk+=vec3(.13,.052,.014)*pow(glare,6.)*pow(1.-h,4.)+clouds*vec3(.04,.042,.06); dusk=mix(vec3(.216,.263,.345),dusk,smoothstep(0.,.15,h));
 day=mix(vec3(.84,.89,.925),day,smoothstep(.0,.095,h));
 vec3 sky=mix(day,dusk,dark);
 gl_FragColor=vec4(linearSky?pow(sky,vec3(2.2)):sky,1.);
}`;
export function lighting(scene,sun,sky,ambient,anchors) {
  const dark={value:0};
  sky.material.uniforms.dark=dark;
  sky.material.fragmentShader=skySource;
  const lamps=new T.Group();
  scene.add(lamps);
  const lampTex=new Uint8Array(64*64*4);
  for(let j=0;j<4096;j++) {
    const r=Math.hypot(j%64-31.5,(j>>6)-31.5)/32;
    lampTex.set([255,205,130,Math.round(255*Math.max(0,1-r)**3)],j*4);
  }
  const tex=new T.DataTexture(lampTex,64,64);
  tex.magFilter=T.LinearFilter;tex.needsUpdate=true;
  const glowMat=new T.SpriteMaterial({map:tex,blending:T.AdditiveBlending,depthWrite:false});
  for(const [x,n,h] of anchors) {
    const halo=new T.Sprite(glowMat);
    halo.position.set(x,h,-n);halo.scale.setScalar(6);
    lamps.add(halo);
    const light=new T.PointLight(0xffc37e,240,24,2);
    light.position.set(x,h-.24,-n);
    lamps.add(light);
  }
  function setNight(v){
    dark.value=v?1:0;
    ambient.color.set(v?0x8cabff:0xdce9ff);
    ambient.groundColor.set(v?0x6a779a:0xbab8ac);
    ambient.intensity=v?.35:.93;
    sun.color.set(v?0x98bdff:0xffedd6);
    sun.intensity=v?.46:3.76;
    lamps.visible=v;
    scene.fog.color.set(v?0x374358:0xd6e4ec);
  }
  function dusk(){
    dark.value=.73;
    ambient.color.set(0xb2d3ff);
    ambient.groundColor.set(0xa29082);
    ambient.intensity=.77;
    sun.color.set(0xffd2a1);
    sun.intensity=.78;
    lamps.visible=true;
    scene.fog.color.set(0x7898a6);
  }
  setNight(false);
  // One shader program per family. A ground photo never becomes a source of
  // emitted light. Only the roughness-masked glazing and authored lamp panes do.
  function decorate(m) {
    const name=m.name, ortho=name.startsWith('Ortho '), lake=/Water tone|Pool water/.test(name);
    const foliage=/^Broadleaf|^Needleleaf|^Leaf clusters|^Leaf green|^Shade green|^Tip green|^Topiary|^Grass bed|^Winter profile/.test(name);
    const wall=m.roughnessMap&&!ortho&&m.map;
    const pane=/glazing|Window glass|Entry glass/i.test(name)&&!name.includes('Vehicle');
    const bulb=name==='Lamp glass'||name==='Porcelain sign';
    if(!wall&&!pane&&!bulb&&!ortho&&!lake&&!foliage)return;
    const key=foliage?'foliage':ortho?'land':lake?'water':wall?'bay':bulb?'bulb':'glass';
    m.customProgramCacheKey=()=>key;
    m.onBeforeCompile=shader=>{
      shader.uniforms.dark=dark;
      shader.vertexShader='varying vec3 site;\n'+shader.vertexShader.replace('#include <project_vertex>',`
        vec4 localSite=vec4(transformed,1.);
        #ifdef USE_INSTANCING
          localSite=instanceMatrix*localSite;
        #endif
        site=(modelMatrix*localSite).xyz;
        #include <project_vertex>`);
      shader.fragmentShader=`
        varying vec3 site; uniform float dark;
        float siteHash(vec3 p) {
          p=fract(p*vec3(.1031,.1030,.0973)); p+=dot(p,p.yzx+33.33);
          return fract((p.x+p.y)*p.z);
        }
        float valueAt(vec2 p) {
          vec2 base=floor(p), u=fract(p); u=u*u*(3.-2.*u);
          return mix(mix(siteHash(vec3(base,1.)),siteHash(vec3(base+vec2(1,0),1.)),u.x),
            mix(siteHash(vec3(base+vec2(0,1),1.)),siteHash(vec3(base+1.,1.)),u.x),u.y);
        }
      `+shader.fragmentShader;
      const code=foliage?`
        vec2 p=site.xz+site.y*vec2(.77,-.93);
        float footprint=length(fwidth(p));
        float grain=(valueAt(p*22.)-.5)*(1.-smoothstep(.018,.095,footprint));
        float tuft=(valueAt(p*4.8)-.5)*(1.-smoothstep(.09,.48,footprint));
        float shade=valueAt(p*.74);
        diffuseColor.rgb*=.91+.3*shade+.75*tuft+1.2*grain;
        diffuseColor.rg+=vec2(.017,.014)*smoothstep(.28,.52,grain+tuft);
      `:ortho?`
        float nearField=1.-smoothstep(12.,95.,distance(cameraPosition,site));
        float excess=diffuseColor.g-dot(diffuseColor.rb,vec2(.54,.46));
        float moss=smoothstep(-.003,.025,excess);
        float grain=length(fwidth(site.xz));
        float fleck=(valueAt(site.xz*vec2(36.,21.))-.5)*(1.-smoothstep(.017,.097,grain));
        float clump=(valueAt(site.xz*4.8)-.5)*(1.-smoothstep(.09,.47,grain));
        float patchTone=valueAt(site.xz*vec2(.62,.49));
        vec3 turf=mix(vec3(.054,.108,.026),vec3(.203,.27,.065),patchTone);
        turf*=1.+fleck*.94+clump*.69+.069*sin(site.x*2.+site.z*1.65);
        diffuseColor.rgb=mix(diffuseColor.rgb*vec3(1.+.58*fleck+.30*clump),
            turf*(.53+min(.78,diffuseColor.g*2.)),nearField*moss*.85);
        diffuseColor.rgb*=mix(vec3(1.),vec3(.86,1.04,.77),moss*.54);
      `:lake?`
        float shore=sin(site.x*.76+site.z*.18)*sin(site.z*.83+1.4);
        vec3 look=normalize(cameraPosition-site);
        float fresnel=pow(1.-abs(look.y),3.);
        float wave=sin(site.z*8.4+1.5*sin(site.x*2.8)+shore*3.);
        float ripple=smoothstep(.85,.99,wave)*(.45+shore*.36)*(1.-smoothstep(.025,.38,fwidth(site.z)));
        diffuseColor.rgb=mix(diffuseColor.rgb*.74,vec3(.17,.355,.42),.18+fresnel*.74);
        diffuseColor.rgb+=vec3(.24,.255,.236)*(ripple+.06*shore)*(1.-smoothstep(50.,135.,distance(site,cameraPosition)));
        totalEmissiveRadiance+=vec3(.14,.25,.35)*fresnel*(1.-dark*.86);
      `:bulb?`totalEmissiveRadiance+=vec3(1.,.61,.24)*dark*4.;`:`
        float bay=siteHash(floor(site*vec3(.207,.292,.207))); float lit=step(.57,bay);
        float glassMask=${wall?'1.-smoothstep(.25,.39,roughnessFactor)':'1.'};
        vec3 warmth=mix(vec3(1.,.47,.135),vec3(1.,.74,.37),fract(bay*16.));
        totalEmissiveRadiance+=dark*glassMask*mix(.019,.70,lit)*warmth;
        diffuseColor.rgb+=glassMask*(.035+.04*sin(site.z*.65+site.x*.52))*vec3(.58,.74,1.);
      `;
      shader.fragmentShader=shader.fragmentShader.replace('#include <roughnessmap_fragment>',
        '#include <roughnessmap_fragment>\n'+code);
    };
  }
  return {decorate,setNight,dark,dusk};
}
