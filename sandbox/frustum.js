import * as T from 'three';

// The coarse LOD cells may straddle the edge of the camera frustum. A
// high-detail canopy or rock cluster behind the camera can cost thousands
// of triangles even if the front of the same batch is visible. Compact
// each visible prefix only for the color pass, then restore the exact
// CPU arrays for inspection, physics, LOD changes and shadow regeneration.
export function instancePass(root,wallSource=root) {
  const frame=new T.Frustum(),clip=new T.Matrix4(),world=new T.Matrix4();
  const bounds=new T.Box3(),cell=new T.Sphere(),work=[];
  const groups=[];
  root.updateMatrixWorld(true);
  root.traverse(obj=>{
    if(!obj.isInstancedMesh||obj.morphTexture)return;
    if(!obj.geometry.boundingBox)obj.geometry.computeBoundingBox();
    const m=obj.instanceMatrix,c=obj.instanceColor;
    groups.push({obj,n:0,matrices:new Float32Array(m.array.length),
      colors:c?new Float32Array(c.array.length):null});
  });
  const stats={walls:0,occluded:0};
  const coverage=opaqueCoverage(wallSource,stats);
  function render(camera,shadows,draw){
    stats.occluded=0;
    if(shadows)return draw();
    camera.updateMatrixWorld(true);
    frame.setFromProjectionMatrix(clip.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse));
    coverage.begin(camera,frame);
    try {
      for(const item of groups){
        const o=item.obj;
        if(!o.visible||!o.count||o.count<3||!o.layers.test(camera.layers))continue;
        // Never compute a reduced bounding sphere for mutable batches.
        if(o.frustumCulled){
          if(!o.boundingSphere)continue;
          cell.copy(o.boundingSphere).applyMatrix4(o.matrixWorld);
          if(!frame.intersectsSphere(cell))continue;
        }
        // A profile change can swap a new LOD into a live batch.
        if(!o.geometry.boundingBox)o.geometry.computeBoundingBox();
        const m=o.instanceMatrix,c=o.instanceColor;
        if(c&&!item.colors)item.colors=new Float32Array(c.array.length);
        const pad=o.parent?.name==='Underwater habitat'?.65:.08;
        let used=0,prefix=0;
        for(let i=0;i<o.count;i++){
          o.getMatrixAt(i,world);
          world.premultiply(o.matrixWorld);
          bounds.copy(o.geometry.boundingBox).applyMatrix4(world).expandByScalar(pad);
          if(!frame.intersectsBox(bounds))continue;
          // Allow for vertex-shader wind on scaled foliage before the
          // stronger visibility test. Keep existing frustum behavior.
          bounds.expandByScalar(Math.max(.08,.006*world.getMaxScaleOnAxis()));
          if(coverage.hidden(bounds))continue;
          if(used===i)prefix++;
          else{
            item.matrices.set(m.array.subarray(i*16,i*16+16),used*16);
            if(c)item.colors.set(c.array.subarray(i*3,i*3+3),used*3);
          }
          used++;
        }
        if(used===o.count)continue;
        // Copy the visible prefix that came before the first culled entry.
        // The original storage is retained for the next render pass.
        item.n=o.count;
        item.original=m.array;
        item.tint=c?.array;
        if(used){
          item.matrices.set(m.array.subarray(0,prefix*16));
          if(c)item.colors.set(c.array.subarray(0,prefix*3));
          m.array=item.matrices;m.needsUpdate=true;
          if(c){c.array=item.colors;c.needsUpdate=true;}
        }
        o.count=used;
        work.push(item);
      }
      return draw();
    }finally{
      for(const item of work){
        const o=item.obj;
        o.count=item.n;
        if(o.instanceMatrix.array!==item.original){
          o.instanceMatrix.array=item.original;o.instanceMatrix.needsUpdate=true;
          if(o.instanceColor){o.instanceColor.array=item.tint;o.instanceColor.needsUpdate=true;}
        }
      }
      work.length=0;
    }
  }
  render.stats=stats;
  return render;
}

// Construct small shadow volumes from actual pairs of opaque wall triangles.
// An instance can only be removed when its entire padded world AABB is inside
// one pyramid and strictly beyond that wall. Never combine partial coverage
// or use a building's bounding box to fill openings, setbacks or alleys.
function opaqueCoverage(root,stats){
  const walls=[],bins=new Map(),identity=new T.Matrix4();
  const bin=x=>Math.floor(x/64),key=(x,z)=>x*65536+z;
  const same=(p,a,b)=>p[a]===p[b]&&p[a+1]===p[b+1]&&p[a+2]===p[b+2];
  root.traverse(m=>{
    if(!m.isMesh||m.isInstancedMesh||m.isSkinnedMesh||!m.matrixWorld.equals(identity)||
       !['Facade and footing','Infill walls'].includes(m.material.name))return;
    const pos=m.geometry.attributes.position,indices=m.geometry.index;
    if(!indices||pos.itemSize!==3||pos.isInterleavedBufferAttribute||
       pos.normalized||m.geometry.morphAttributes.position)return;
    const src=walls.length,p=pos.array,ids=indices.array;
    walls.push({m,p,ids});
    for(let i=0;i+5<ids.length;i+=3){
      const a=3*ids[i],b=3*ids[i+1],c=3*ids[i+2],d=3*ids[i+5];
      // Exactly A,B,C and A,C,D, with opposite vertical edges. The roof
      // line can slope. Verify the shared edge by position across UV seams.
      if(p[a+1]!==p[b+1]||p[b]!==p[c]||p[b+2]!==p[c+2]||
         p[a]!==p[d]||p[a+2]!==p[d+2]||Math.min(p[c+1],p[d+1])-p[a+1]<2||
         !same(p,a,3*ids[i+3])||!same(p,c,3*ids[i+4]))continue;
      const dx=p[b]-p[a],dz=p[b+2]-p[a+2];
      if(dx*dx+dz*dz<3.5**2)continue;
      const k=key(bin((p[a]+p[b])/2),bin((p[a+2]+p[b+2])/2));
      if(!bins.has(k))bins.set(k,[]);
      bins.get(k).push(src,i);
      stats.walls++;
      i+=3;
    }
  });
  const eye=new T.Vector3(),center=new T.Vector3(),extent=new T.Box3();
  const quad=Array.from({length:4},()=>new T.Vector3());
  const top=Array.from({length:6},()=>({score:0,planes:Array.from({length:5},()=>new T.Plane())}));
  let count=0;
  function begin(camera,frame){
    count=0;
    if(!camera.isPerspectiveCamera||!walls.length)return;
    eye.setFromMatrixPosition(camera.matrixWorld);
    for(let x=bin(eye.x-72);x<=bin(eye.x+72);x++)
    for(let z=bin(eye.z-72);z<=bin(eye.z+72);z++){
      const list=bins.get(key(x,z));
      if(!list)continue;
      for(let j=0;j<list.length;j+=2){
        const {m,p,ids}=walls[list[j]],i=list[j+1];
        const a=3*ids[i],b=3*ids[i+1],c=3*ids[i+2],d=3*ids[i+5];
        const dx=p[b]-p[a],dz=p[b+2]-p[a+2];
        const facing=dx*(eye.z-p[a+2])-dz*(eye.x-p[a]);
        if(facing<=0)continue;
        const h=(p[c+1]+p[d+1])/2-p[a+1];
        center.set(p[a]+.5*dx,p[a+1]+.5*h,p[a+2]+.5*dz);
        const d2=eye.distanceToSquared(center);
        if(d2>72*72)continue;
        const score=h*facing/(d2*Math.sqrt(d2));
        if(count===top.length&&score<=top[count-1].score)continue;
        const mat=m.material,range=m.geometry.drawRange;
        if(!m.visible||!m.matrixWorld.equals(identity)||!mat.visible||
           !mat.isMeshStandardMaterial||mat.side===T.BackSide||mat.transparent||mat.opacity!==1||
           mat.alphaTest||mat.alphaHash||mat.transmission||mat.clippingPlanes?.length||
           mat.displacementMap||!mat.depthWrite||!mat.colorWrite||mat.wireframe||
           i<range.start||i+6>range.start+range.count)continue;
        // visibility.js moves the original object to an inspection layer.
        // Both source triangles must currently be in active draw packets.
        const active=m.userData.drawnFace;
        if(active?(!camera.layers.isEnabled(0)||!active(i/3)||!active(i/3+1)):!m.layers.test(camera.layers))continue;
        let parent=m.parent;
        while(parent&&parent.visible)parent=parent.parent;
        if(parent||(!m.parent&&m!==root))continue;
        quad[0].fromArray(p,a);quad[1].fromArray(p,b);
        quad[2].fromArray(p,c);quad[3].fromArray(p,d);
        extent.setFromPoints(quad);
        if(!frame.intersectsBox(extent))continue;
        // Reject all walls intersecting either depth clip plane.
        if(quad.some(v=>frame.planes[5].distanceToPoint(v)<.1||frame.planes[4].distanceToPoint(v)<.1))continue;
        let k=Math.min(count,top.length-1);
        const entry=top[k],planes=entry.planes;
        while(k>0&&top[k-1].score<score){top[k]=top[k-1];k--;}
        top[k]=entry;
        entry.score=score;
        if(count<top.length)count++;
        // Orient all five half-spaces toward the shadow. The near face
        // has extra depth separation to retain facade relief on this wall.
        planes[0].setFromCoplanarPoints(quad[0],quad[1],quad[2]).negate();
        planes[0].constant-=.28;
        for(let side=0;side<4;side++){
          const plane=planes[side+1].setFromCoplanarPoints(eye,quad[side],quad[(side+1)%4]);
          if(plane.distanceToPoint(center)<0)plane.negate();
        }
      }
    }
  }
  function hidden(box){
    const lo=box.min,hi=box.max;
    outer:for(let j=0;j<count;j++){
      const planes=top[j].planes;
      for(let k=0;k<planes.length;k++){
        const plane=planes[k],{x,y,z}=plane.normal;
        // The minimum of a linear functional is attained at a corner.
        if(x*(x>0?lo.x:hi.x)+y*(y>0?lo.y:hi.y)+z*(z>0?lo.z:hi.z)+plane.constant<=.04)continue outer;
      }
      stats.occluded++;
      return true;
    }
    return false;
  }
  return {begin,hidden};
}
