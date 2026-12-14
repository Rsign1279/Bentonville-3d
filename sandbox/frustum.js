import * as T from 'three';

// The coarse LOD cells may straddle the edge of the camera frustum. A
// high-detail canopy or rock cluster behind the camera can cost thousands
// of triangles even if the front of the same batch is visible. Compact
// each visible prefix only for the color pass, then restore the exact
// CPU arrays for inspection, physics, LOD changes and shadow regeneration.
export function instancePass(root) {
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
  function render(camera,shadows,draw){
    if(shadows)return draw();
    camera.updateMatrixWorld(true);
    frame.setFromProjectionMatrix(clip.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse));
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
        const m=o.instanceMatrix,c=o.instanceColor;
        if(c&&!item.colors)item.colors=new Float32Array(c.array.length);
        const pad=o.parent?.name==='Underwater habitat'?.65:.08;
        let used=0,prefix=0;
        for(let i=0;i<o.count;i++){
          o.getMatrixAt(i,world);
          world.premultiply(o.matrixWorld);
          bounds.copy(o.geometry.boundingBox).applyMatrix4(world).expandByScalar(pad);
          if(!frame.intersectsBox(bounds))continue;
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
  return render;
}
