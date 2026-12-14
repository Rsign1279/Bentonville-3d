import * as T from 'three';

// Triangles in the survey and in the inspector must keep their original indices.
// Build compact spatial index buffers into the same vertex/texture attributes for
// drawing only. GLTFLoader already resolves each material to its own primitive.
export function visibility(root,scene) {
  const container=new T.Group(),chunks=[];
  container.name='Local draw lists';
  scene.add(container);
  const stats={input:0,output:0,source:0,packets:0};
  root.traverse(m=>{
    if (!m.isMesh || m.isInstancedMesh || !m.geometry.index) return;
    const geo=m.geometry,src=geo.index.array,p=geo.attributes.position.array;
    const type=m.userData.group || m.parent.userData.group;
    const limit=({
      clarendon_trim:380, streetscape:515, places:640, west_details:620,
      bcc:470,bcc_site:650, facade_depth:480,markings:550, vehicles:470, corridors:750,
      paving:975,water:1600,clarendon_roads:600, furniture:565,grove:220,
      landmarks:1450,west:1450,bcc_shell:1450,clarendon:1250,buildings:1340,infill:1340,
    })[type];
    if(!limit || !m.visible)return;
    const bucketSize=limit>=900?300:168;
    const mapping=new Uint32Array(src.length/3);
    // Retain the connection to the original triangles used for measurement.
    m.userData.drawnFace=index=>chunks[mapping[index]]?.draw.visible===true;
    stats.source++;
    stats.input+=src.length;
    // Tiny contiguous objects use their exact indexed bounds instead.
    const bins=new Map();
    for(let i=0;i<src.length;i+=3){
      const a=3*src[i],b=3*src[i+1],c=3*src[i+2];
      const key=src.length<300?0:Math.floor((p[a]+p[b]+p[c])/(3*bucketSize))*65536+
        Math.floor((p[a+2]+p[b+2]+p[c+2])/(3*bucketSize));
      let bin=bins.get(key);
      if(!bin){bin=[];bin.packet=chunks.length+bins.size;bins.set(key,bin);}
      mapping[i/3]=bin.packet;
      bin.push(src[i],src[i+1],src[i+2]);
    }
    m.layers.set(1);
    for(const bin of bins.values()){
      const g=new T.BufferGeometry();
      for (const [name,attr] of Object.entries(geo.attributes)) g.setAttribute(name,attr);
      g.setIndex(new T.BufferAttribute(new src.constructor(bin),1));
      let x0=Infinity,z0=Infinity,y0=Infinity,x1=-Infinity,z1=-Infinity,y1=-Infinity;
      for(const k of bin){
        const x=p[k*3],y=p[k*3+1],z=p[k*3+2];
        x0=Math.min(x0,x);x1=Math.max(x1,x);
        y0=Math.min(y0,y);y1=Math.max(y1,y);
        z0=Math.min(z0,z);z1=Math.max(z1,z);
      }
      g.boundingBox=new T.Box3(new T.Vector3(x0,y0,z0),new T.Vector3(x1,y1,z1));
      const sphere=g.boundingSphere=g.boundingBox.getBoundingSphere(new T.Sphere());
      const draw=new T.Mesh(g,m.material);
      draw.receiveShadow=m.receiveShadow;
      draw.castShadow=m.castShadow && !['paving','corridors','water','clarendon_roads'].includes(type);
      draw.visible=false;
      draw.matrixAutoUpdate=false;
      draw.matrixWorldAutoUpdate=false;
      const {x,z}=sphere.center;
      chunks.push({draw,x,z,r:sphere.radius,limit});
      stats.output+=bin.length;
    }
  });
  if(stats.input!==stats.output)throw Error('Incomplete triangle partition');
  stats.packets=chunks.length;
  let px=Infinity,pz=Infinity,alt=Infinity;
  let active=[],quality=-1;
  function update(pos,agl,level=2) {
    if (quality===level && (pos.x-px)**2+(pos.z-pz)**2<20**2 && Math.abs(agl-alt)<16)return;
    px=pos.x;pz=pos.z;alt=agl;quality=level;
    const range=[.42,.7,1,1.12][level];
    // At altitude keep the city visible past the footprint of the camera frustum.
    const extend=1.55*Math.max(0,agl-160);
    for (const c of active)c.draw.visible=false;
    container.clear();active=[];
    for(const c of chunks) {
      if ((c.x-px)**2+(c.z-pz)**2>(c.limit*range+c.r+extend)**2)continue;
      c.draw.visible=true;
      active.push(c);
      container.add(c.draw);
    }
    // Three.js only computes deep object transforms on demand. The draw objects
    // already share the world frame and all shapes have an identity transform.
  }
  return {update,stats};
}
