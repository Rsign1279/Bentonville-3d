// Re-triangulate the exposed parts of deck faces crossing the building
// footprint. Source faces and untouched vertices retain their GLB order.
// Run once before indexing visible geometry, walking surfaces or Rapier.
import {BufferAttribute,BufferGeometry,Mesh,MeshStandardMaterial} from 'three';

export function clipRoads6(root,cfg){
  const stats={removed:0,added:0};
  for(const {node,prim,material,count,drop,add} of [...cfg.trim6.patches,...(cfg.treecuts6?.patches??[])]){
    const m=root.children[node].children[prim],g=m.geometry;
    if(m.material.name!==material || g.index.count!==count || m.userData.roadCut6)
      throw Error('Street cut does not match '+material+' at '+node+'/'+prim);
    const skip=new Uint8Array(count/3);
    for(const i of drop)skip[i]=1;
    const f=g.index.array,src=g.attributes.position.array;
    const positions=add.length?new Float32Array(src.length+add.length):src;
    if(add.length){
      positions.set(src);
      positions.set(add,src.length);
    }
    const idx=new Uint32Array(count-drop.length*3+add.length/3);
    let k=0;
    for(let i=0;i<count;i+=3){
      if(skip[i/3])continue;
      idx[k++]=f[i];idx[k++]=f[i+1];idx[k++]=f[i+2];
    }
    for(let i=src.length/3;i<positions.length/3;i++)idx[k++]=i;
    if(k!==idx.length)throw Error('Invalid street cut '+node+'/'+prim);
    if(add.length)g.setAttribute('position',new BufferAttribute(positions,3));
    g.setIndex(new BufferAttribute(idx,1));
    stats.removed+=drop.length;
    stats.added+=add.length/9;
    m.userData.roadCut6=true;
  }
  // Each original structure shares positions between its materials.
  // Keep the projected cap and cladding heights in the same local frame.
  for(const {node,prim,vertex,y} of cfg.trim6.heights){
    const g=root.children[node].children[prim].geometry;
    for(let i=0;i<vertex.length;i++)g.attributes.position.setY(vertex[i],y[i]);
    g.boundingBox=g.boundingSphere=null;
  }
  for(const {id,base,top,edgeY} of cfg.trim6.profiles){
    const site=cfg.volume6?.buildings[id-1];
    if(!site)continue;
    const i=site.edge;
    const [x,z]=site.rings[0][i],[u,v]=site.rings[0][i+1];
    const t=Math.hypot(site.door[0]-x,site.door[2]-z)/Math.hypot(u-x,v-z);
    Object.assign(site,{base,top,edgeY,height:top-site.door[1],
      doorTop:edgeY[i]+t*(edgeY[i+1]-edgeY[i])});
  }
  for(const {name,position,index} of cfg.trim6.landings){
    const g=new BufferGeometry();
    g.setAttribute('position',new BufferAttribute(new Float32Array(position),3));
    g.setIndex(index);
    const material=new MeshStandardMaterial({color:0xb8b4aa,roughness:.88,flatShading:true});
    material.name='Walk and sidewalk';
    const mesh=new Mesh(g,material);
    mesh.userData.group='paving';mesh.name=name;
    root.add(mesh);
  }
  return stats;
}
