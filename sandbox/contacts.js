// The sun cascades can remain cached for several metres of travel. Keep
// moving shadows off those maps and draw the contacts at the current pose.
import * as T from 'three';

export function liveShadows(scene,traffic){
  const geometry=new T.PlaneGeometry().rotateX(-Math.PI/2);
  const material=new T.ShaderMaterial({
    uniforms:{dark:{value:0}},
    transparent:true,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-1,polygonOffsetUnits:-1,
    vertexShader:`
      varying vec2 local;
      varying float walker;
      void main(){
        local=uv*2.-1.;
        walker=1.-step(1.6,length(instanceMatrix[0].xyz));
        gl_Position=projectionMatrix*modelViewMatrix*instanceMatrix*vec4(position,1.);
      }`,
    fragmentShader:`
      varying vec2 local;
      varying float walker;
      uniform float dark;
      void main(){
        vec2 d=abs(local);
        float chassis=1.-smoothstep(0.,.41,length(max(d-vec2(.54,.59),vec2(0.))));
        float tyres=1.-smoothstep(.06,.22,length((d-vec2(.514,.453))*vec2(1.,1.35)));
        float feet=1.-smoothstep(.08,1.,length(local));
        float alpha=mix(.71*chassis+.21*tyres,.61*feet,walker);
        gl_FragColor=vec4(.006,.007,.009,alpha*(1.-.34*dark));
      }`
  });
  // The highest traffic setting admits 10 vehicles and 11 walkers.
  const batch=new T.InstancedMesh(geometry,material,32);
  batch.name='Moving street contacts';
  batch.instanceMatrix.setUsage(T.DynamicDrawUsage);
  batch.count=0;batch.visible=false;
  scene.add(batch);
  const seen=new WeakSet(),matrix=new T.Matrix4();
  const body=new T.Matrix4().makeScale(3.06,1,6.08).setPosition(0,.043,0);
  const feet=new T.Matrix4().makeScale(1.06,1,1.34).setPosition(0,.031,0);
  return function update(dark=0){
    material.uniforms.dark.value=dark;
    batch.count=0;
    for(const a of traffic.agents){
      const o=a.asset?.mesh;
      if(!o)continue;
      if(!seen.has(o)){
        o.traverse(m=>{if(m.isMesh)m.castShadow=false;});
        seen.add(o);
      }
      if(!o.visible||!traffic.root.visible)continue;
      o.updateWorldMatrix(true,false);
      matrix.multiplyMatrices(o.matrixWorld,a.walk?feet:body);
      batch.setMatrixAt(batch.count++,matrix);
    }
    batch.visible=batch.count>0;
    if(batch.visible){
      batch.instanceMatrix.needsUpdate=true;
      batch.computeBoundingSphere();
    }
  };
}
