import {buf,bindings,shader,Camera,euler} from './render.js'
// The largest item mesh extends 23 mm from its centre in the XZ plane.
// Sample a reproducible scatter with a separate clearance for each size.
export function scatter(){
 let seed=6381
 function random(){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296}
 const items=[]
 for(let k=0;items.length<14&&k<500;k++){
   const scale=.92+.65*random(),radius=.023*scale
   const x=(random()*2-1)*(.228-radius),z=(random()*2-1)*(.159-radius)
   if(items.some(p=>Math.hypot(x-p.x,z-p.z)<radius+p.radius+.008))continue
   const y=.0778+.0027*Math.sin(x*63)*Math.sin(z*46)+scale*.005
   items.push({x,z,radius,mesh:'item'+Math.floor(4*random()),position:[.045+x,y,.024+z],
               rotation:euler(.12*random()-.06,6.283*random(),.14*random()-.07),scale})
 }
 return items
}
export async function opening(device){
 const [module,data]=await Promise.all([shader(device,'intro'),fetch(new URL('assets/intro.sgz',import.meta.url)).then(r=>{
   if(!r.ok)throw Error('Opening asset unavailable')
   return new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()
 })])
 const cloud=new Uint32Array(data), count=cloud.length/3
 let cat=count
 while(cat && cloud[3*cat-2]>>>24===7)cat--
 const pipe=await device.createComputePipelineAsync({layout:'auto',compute:{module,entryPoint:'animate'}})
 const src=buf(device,cloud), xyz=buf(device,count*16,GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_SRC), color=buf(device,count*4), tick=buf(device,16,GPUBufferUsage.UNIFORM)
 const bed=buf(device,(count-cat)*16,GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_DST)
 const rig=bindings(device,pipe.getBindGroupLayout(0),[src,xyz,color,tick])
 const cam=new Camera([-.147,.083,-.055],1,.37,0),pieces=scatter()
 let baked=false
 return {draw(r,encoder,time,w,h,panTime=time){
  const t=time%10
  const x=t<6.38?1.001-.31*(t-2.23):-.2855+.67*(t-6.38)-.046*(t-6.38)**2
  device.queue.writeBuffer(tick,0,new Float32Array([t,x,0,0]))
  const pass=encoder.beginComputePass();pass.setPipeline(pipe);pass.setBindGroup(0,rig)
  pass.dispatchWorkgroups(Math.ceil((baked?cat:count)/128));pass.end()
  if(!baked){encoder.copyBufferToBuffer(xyz,cat*16,bed,0,(count-cat)*16);baked=true}
  const aspect=w/h
  cam.az=-.065+.078*Math.sin(Math.PI*.1*panTime+.33)
  cam.el=.356+.010*Math.sin(Math.PI*.1*panTime-.17)
  cam.dist=1.14*Math.max(1,1.56/aspect)
  cam.look[1]=.107+Math.min(.073,Math.max(0,1-aspect)*.13)
  cam.ballX=x;cam.update(w,h)
  r.grain(xyz,cat,color,undefined,1.04,true);r.grain(bed,count-cat,null,undefined,1.13)
  r.drawMesh('tray',[.045,0,.024])
  for(const p of pieces)r.drawMesh(p.mesh,p.position,p.rotation,p.scale)
  r.render(encoder,cam,2)
 },destroy(){for(const b of [src,xyz,color,tick,bed])b.destroy()}}
}
