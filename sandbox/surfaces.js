import * as T from 'three';

function family(s){
  if(/^Clarendon roof |^Shingle/i.test(s))return 'stucco';
  if(/^(street pavement|bicycle path|parking surface|clarendon access paving|pavement|tar)$/i.test(s))return 'asphalt';
  if(/curb|sidewalk|walk edge|driveway|pavement edge|concrete|paving|plaza stone|entry stair|pavers/i.test(s))return 'walk';
  if(/galvanized|steel|iron|aluminum|zinc|bronze|metal|powder coat|vent grille|mullion|flashing|wheel hub/i.test(s))return 'metal';
  if(/facade|masonry|walls|plaster|brick|limestone|sandstone|coping|foundation|pilaster|fence timber|bridge edge barrier/i.test(s))return 'stucco';
}

// A small moving road mask keeps the two polished wheel tracks aligned with
// real lane tangents even on bends. Tire wear is cosmetic, never a new route.
function tracks(cfg){
  const size=1024,extent=160;
  const canvas=document.createElement('canvas');
  canvas.width=canvas.height=size;
  const ctx=canvas.getContext('2d'),map=new T.CanvasTexture(canvas);
  map.flipY=false;
  const center=new T.Vector2(1e6,1e6),links=[];
  for(const r of cfg.drive.ways){
    const width=cfg.traffic.widths[r[0]]/100;
    if(!(width>3))continue;
    for(let i=6;i<r.length;i+=2){
      const x=r[i-2]/100,z=r[i-1]/100,u=r[i]/100,v=r[i+1]/100;
      const d=Math.hypot(u-x,v-z);
      if(d>.1)links.push({x,z,u,v,dx:(z-v)/d,dz:(u-x)/d,lane:r[2]?0:Math.min(1.82,width*.25)});
    }
  }
  function update(p){
    if(Math.abs(center.x-p.x)<39&&Math.abs(center.y-p.z)<39)return;
    center.set(p.x,p.z);
    ctx.resetTransform();ctx.fillStyle='white';ctx.fillRect(0,0,size,size);
    ctx.translate(size/2,size/2);ctx.scale(size/extent,size/extent);ctx.translate(-p.x,-p.z);
    ctx.beginPath();ctx.lineCap='round';
    for(const {x,z,u,v,dx,dz,lane} of links){
      if(Math.min(x,u)>p.x+83||Math.max(x,u)<p.x-83||Math.min(z,v)>p.z+83||Math.max(z,v)<p.z-83)continue;
      for(const l of lane?[-lane,lane]:[0])for(const a of [l-.79,l+.79]){
        ctx.moveTo(x+dx*a,z+dz*a);ctx.lineTo(u+dx*a,v+dz*a);
      }
    }
    for(const w of [.86,.58,.37,.22]){ctx.lineWidth=w;ctx.strokeStyle='rgba(0,0,0,.049)';ctx.stroke();}
    map.needsUpdate=true;
  }
  function apply(m){
    const prev=m.onBeforeCompile;
    m.customProgramCacheKey=()=> 'lane-grain';
    m.onBeforeCompile=(s,r)=>{
      prev(s,r);
      s.uniforms.tread={value:map};s.uniforms.origin={value:center};
      s.fragmentShader='uniform sampler2D tread;uniform vec2 origin;\n'+s.fragmentShader.replace('#include <roughnessmap_fragment>',`
        #include <roughnessmap_fragment>
        vec2 roadUV=(surfacePos.xz-origin)/160.;
        float wear=(1.-texture2D(tread,roadUV+.5).r)*(1.-smoothstep(.35,.49,max(abs(roadUV.x),abs(roadUV.y))));
        diffuseColor.rgb*=1.-wear;roughnessFactor*=1.-.73*wear;`);
    };
  }
  return {apply,update};
}

export async function finishes(root,cfg){
  const tex={},loader=new T.TextureLoader(),mask=tracks(cfg);
  await Promise.all(Object.entries(cfg.finishes).map(async ([id,blob])=>{
    const t=tex[id]=await loader.loadAsync('data:image/jpeg;base64,'+blob);
    t.name=id;t.wrapS=t.wrapT=T.RepeatWrapping;t.flipY=false;t.anisotropy=4;
    if(id.endsWith('color'))t.colorSpace=T.SRGBColorSpace;
  }));
  const cache=new Map(),seen=new Set();
  root.traverse(o=>{
    if(!o.isMesh)return;
    const m=o.material,k=family(m.name);
    if(!k)return;
    const g=o.geometry,p=g.attributes.position;
    if(!g.attributes.uv){
      const scale={asphalt:8,walk:3,stucco:3,metal:2}[k];
      const key=scale;
      if(!cache.has(p))cache.set(p,{});
      const byPeriod=cache.get(p);
      if(!byPeriod[key]){
        const uv=new Float32Array(2*p.count);
        for(let i=0;i<p.count;i++){
          uv[2*i]=(p.getX(i)+p.getY(i)*.655)/scale;
          uv[2*i+1]=(p.getZ(i)-p.getY(i)*.756)/scale;
        }
        byPeriod[key]=new T.BufferAttribute(uv,2);
      }
      g.setAttribute('uv',byPeriod[key]);
    }
    if(seen.has(m))return;
    seen.add(m);
    if(!m.map){m.map=tex[k+'-color'];m.color.multiplyScalar(k==='asphalt'?1.23:1.12);}
    m.normalMap=tex[k+'-normal'];m.normalScale.setScalar(k==='asphalt'?.52:.42);
    if(!m.roughnessMap){
      m.roughnessMap=m.metalnessMap=m.aoMap=tex[k+'-orm'];
      m.roughness=1;m.metalness=k==='metal'?.95:0;m.aoMapIntensity=.7;
    }
    if(/^Clarendon roof |^Shingle/i.test(m.name)){
      const v=m.color.r*.49+m.color.g*.42+m.color.b*.09;
      m.color.setRGB(.62*v,.613*v,.58*v);
      m.customProgramCacheKey=()=> 'shingle';
      m.onBeforeCompile=s=>{
        s.vertexShader='varying vec3 eave;\n'+s.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\n eave=position;');
        s.fragmentShader='varying vec3 eave;\n'+s.fragmentShader.replace('#include <color_fragment>',`
          #include <color_fragment>
          float course=eave.y*10.;
          float tile=(eave.x+eave.z)*2.73+.53*floor(course);
          float seam=smoothstep(0.,.16,fract(course))*smoothstep(0.,.065,fract(tile));
          float tab=fract(sin(dot(floor(vec2(course,tile)),vec2(17.3,13.7)))*1181.2);
          float micro=1.-smoothstep(.4,1.25,fwidth(course));
          diffuseColor.rgb*=mix(.95,.61+.29*seam+.16*tab,micro);`);
      };
    }
    if(m.name==='Street pavement')mask.apply(m);
    m.needsUpdate=true;
  });
  return mask.update;
}
