import {buf,bindings,shader,Camera,euler} from './render.js'
// Keep the ten scattered placements in sync across both opening renderers.
// Mesh, x/z in bed-local metres, size, Euler angles and centre height above
// the local litter surface in mm. Roll tips the long axis into the bed.
const placements=[
 [3,-.17297, .11274,1.381,-.047,-1.478, .041, 5],
 [0, .04707,-.08735,1.318, .003,-.218, -.55,-1.4],
 [1,-.01038, .11131,1.544, .018, 1.210,-.021, 5],
 [1,-.01558,-.05733,1.003,-.045, 1.274, .048, 5],
 [2,-.09026, .06678,1.477, .022, 2.565, .68, .4],
 [1, .21036,-.00912,1.437, .025,-1.540,-.44,-.7],
 [3,-.14556,-.08421,1.263,-.003, 1.214, .025, 5],
 [0, .07801, .01053, .992, .004,-2.774, .032, 5],
 [0,-.14731,-.01903, .964, .007,-.476, .49,-.3],
 [0, .13585,-.09650,1.239, .037, .860,-.043, 5]
]
export function scatter(){
 return placements.map(([id,x,z,scale,pitch,yaw,roll,offset])=>{
   const surface=.0778+.0027*Math.sin(x*63)*Math.sin(z*46)
   return {mesh:'item'+id,position:[.045+x,surface+.001*scale*offset,.024+z],
           rotation:euler(pitch,yaw,roll),scale}
 })
}
// Only the opening uses this pose. The slats straddle the grain surface
// and the underside of the grip meets the rolled rear lip, left of centre.
export function restingScoop(){
 const rad=Math.PI/180
 return {mesh:'scoop12',position:[.174,.080,.12432],
         rotation:euler(9*rad,152*rad,-74*rad),scale:1.16}
}
export async function opening(device){
 const [module,data]=await Promise.all([shader(device,'intro'),fetch(new URL('assets/intro.sgz?v=10',import.meta.url)).then(r=>{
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
 const cam=new Camera([-.147,.083,-.055],1,.37,0),pieces=[...scatter(),restingScoop()]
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
