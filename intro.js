import {buf,bindings,shader,Camera,euler,turn,quat,clamp,smooth,add,rotate} from './render.js?v=34'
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
// The two passes share a ten-second grooming loop. Each kick leaves the
// frame before the ball returns from the other side. Angles are measured
// from the side of the room towards the viewer, in radians.
const passes=[
 // approach, exit, inbound and outbound speeds (m/s), paw centre at impact
 [.26,.13,.29,.90,18,94],
 [.34,.80,.23,.66,13,96],
 [.10,.57,.32,.96,22,95],
 [.74,.24,.25,.55,15,100],
 [.44,.33,.30,.81,19,96],
 [.17,.99,.24,.74,14,94]
]
export function ballMotion(time,aspect=1.78){
 const t=time%10,second=t>=6.14
 const index=(2*Math.floor(time/10)+Number(second))%passes.length
 const [entry,exit,slow,fast,px,pz]=passes[index]
 const dt=t-(second?7.72:4.86), side=second?-1:1
 const direction=dt<0?entry:exit
 const dx=side*Math.cos(direction),dz=-Math.sin(direction)
 // Align the paw sweep with the change of momentum. The oval toes reach
 // farther forwards than sideways, so the contact radius varies with angle.
 const normal=Math.atan2(slow*Math.sin(entry)+fast*Math.sin(exit),
                         slow*Math.cos(entry)+fast*Math.cos(exit))
 const nx=side*Math.cos(normal),nz=Math.sin(normal)
 const reach=.07185+.0175*nz*nz
 const hitX=-.362+.00185*px+nx*reach
 const hitZ=-.061-.00185*pz-nz*reach
 // Constant rolling resistance on the wood. Widen the run-in and run-out
 // on ultrawide views to keep each change of side beyond the camera.
 const stretch=1+Math.max(0,aspect-1.85)*(second?1.1:.63)
 const distance=(dt<0?-slow*dt+.039*dt*dt:fast*dt-.052*dt*dt)*stretch
 const x=hitX+dx*distance,z=hitZ+dz*distance
 // No slip. Spin about up x travel and share the orientation at contact.
 const rotation=quat(turn([dz,0,-dx],distance/.035),euler(.28*index,.65*index,.43*index))
 const stroke=36*(smooth((dt+.165)/.33)-.5)
 const yaw=clamp(.83*Math.atan2(x+.362,-z-.061),-.83,.83)*smooth(Math.abs(t-6.14)/.42)
 return {x,z,rotation,dt,swat:[px+stroke*nx,22,pz+stroke*nz,yaw]}
}
// Match the baked eye coordinates in both renderers. Blinks close quickly.
// The last lick and the look back at the viewer get slower, arched squints.
function eyelids(t){
 const blink=Math.max(
   1-smooth((Math.abs(t-1.87)-.074)/.141),
   1-smooth((Math.abs(t-4.28)-.064)/.129),
   1-smooth((Math.abs(t-7.27)-.082)/.131))
 const lick=smooth((t-2.20)/.32)*(1-smooth((t-2.84)/.47))
 const look=smooth((t-8.82)/.36)*(1-smooth((t-9.56)/.43))
 const squint=Math.max(.82*lick,look)
 // Half opening, centre height, arch and taper towards the eye corners.
 return [Math.min(14*(1-blink),14-12.6*squint),1.5+.25*squint,
         .048+.016*squint,.018*squint]
}
// Cat-local millimetres. The paw pivots inward as it lifts off the floor.
// Derive the heel and grooming target from that same rigid rotation so
// the wrist and tongue follow the fur through the lick and its release.
const restPaw=[21.2,11.75,64.08]
const blend3=(a,b,t)=>a.map((v,i)=>v+(b[i]-v)*t)
function frontLeg(t,swat,[groom,track,bat,recover]){
 const lick=.5-.5*Math.cos((t-1.14)*6.7)
 const arc=4*groom*(1-groom)
 const lift=add(blend3(restPaw,[21,65+2*lick,89],groom),[4*arc,0,8*arc])
 const ready=[37+21*recover,58+9*recover,72+6*recover]
 const paw=blend3(blend3(lift,ready,track),swat,bat)
 const tilt=-(.435+.060*lick)*groom+track*(-.29+.36*bat)
 const curl=-(.48+.035*lick)*groom
 const pawTurn=euler(tilt,curl)
 const heel=rotate(pawTurn,[0,0,-14])
 const wrist=add(paw,blend3([-.64,1.25+2*track,-1.02-7*track],heel,groom))
 const tongue=add(paw,rotate(pawTurn,[0,5,17]))
 // Keep the elbow to the outside of the wrist instead of folding the
 // middle of the foreleg back through the pad.
 const bend=blend3([20.56,41.5,54.96],[50,33,57],groom)
 const elbow=blend3(bend,[41-19*bat,34,48+5*bat],track)
 return {paw,pawTurn,elbow,wrist,tongue}
}
// Sample the rig once per frame. WebGPU and WebGL share the same cues,
// including shadow position, head tracking and the fast contact stroke.
export function openingPose(time,aspect,speaking){
 const {x,z,rotation,swat,dt}=ballMotion(time,aspect),t=time%10
 const groom=smooth(t-.24)*(1-smooth((t-2.76)/.73))
 const track=smooth((t-3.30)/.72)*(1-smooth((t-8.32)/.75))
 const bat=smooth((dt+.48)/.45)*(1-smooth((dt-.07)/.68))
 const recover=smooth((dt-.07)/.4)*(1-smooth((dt-.62)/.66))
 // Muted playback keeps a silent mouth cue. Audio uses the recorded envelope.
 const age=t-(t>6?8.75:.10)
 const mouth=speaking??(smooth(age/.18)*(1-smooth((age-.31)/.22)))
 const cues=[groom,track,bat,recover]
 return {t,x,z,mouth,rotation,swat,cues,lids:eyelids(t),leg:frontLeg(t,swat,cues)}
}
// Leave room at left for the tail shadow during the entire desktop pan.
export function frameOpening(cam,aspect){
 const wide=smooth((aspect-.95)/.39)
 cam.look[0]=-.147-.026*wide
 cam.dist=1.14*Math.max(1,(1.56+.13*wide)/aspect)
}
export function whiskerPose(t,swat,[groom,track,bat]){
 const beat=Math.sin(1.8849556*t),lick=.5-.5*Math.cos((t-1.14)*6.7)
 const pitch=.06+beat*.023+groom*(.37+.21*lick)+track*.54+bat*.14
 const yaw=.065*Math.sin(t*1.256637)+groom*.20+track*swat[3]
 return {mesh:'whiskers',scale:1,position:[-.362,-.010+.00185*(108+1.2*beat),-.061-.00185*(19+.53*beat)],rotation:euler(-pitch,-yaw)}
}
export const openingAsset=new URL('assets/intro.sgz?v=13',import.meta.url)
// Static grains (part 7) follow the animated parts. The final run is below
// tray zero on the floor. Only that small run needs to cast grain shadows.
export function openingRanges(cloud){
 const count=cloud.length/3
 let moving=count,spillStart=count
 while(moving && cloud[3*moving-2]>>>24===7) moving--
 while(spillStart>moving && (cloud[3*spillStart-3]>>16)<0) spillStart--
 return {count,moving,spillStart}
}
export async function opening(device){
 const [module,data]=await Promise.all([shader(device,'intro',25),fetch(openingAsset).then(r=>{
   if(!r.ok)throw Error('Opening asset unavailable')
   return new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()
 })])
 const cloud=new Uint32Array(data),{count,moving:cat,spillStart}=openingRanges(cloud)
 const pipe=await device.createComputePipelineAsync({layout:'auto',compute:{module,entryPoint:'animate'}})
 const src=buf(device,cloud), xyz=buf(device,count*16,GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_SRC), color=buf(device,count*4), tick=buf(device,160,GPUBufferUsage.UNIFORM)
 const bed=buf(device,(count-cat)*16,GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_DST)
 const rig=bindings(device,pipe.getBindGroupLayout(0),[src,xyz,color,tick])
 const cam=new Camera([-.147,.083,-.055],1,.37,0),pieces=[...scatter(),restingScoop()]
 let baked=false
 return {draw(r,encoder,time,w,h,panTime=time,speaking){
  const {t,x,z,mouth,rotation,swat,cues,lids,leg}=openingPose(time,w/h,speaking)
  const {paw,pawTurn,elbow,wrist,tongue}=leg
  device.queue.writeBuffer(tick,0,new Float32Array([t,x,z,mouth,...rotation,...swat,...cues,...lids,
    ...paw,0,...pawTurn,...elbow,0,...wrist,0,...tongue,0]))
  const pass=encoder.beginComputePass();pass.setPipeline(pipe);pass.setBindGroup(0,rig)
  pass.dispatchWorkgroups(Math.ceil((baked?cat:count)/128));pass.end()
  if(!baked){encoder.copyBufferToBuffer(xyz,cat*16,bed,0,(count-cat)*16);baked=true}
  const aspect=w/h
  cam.az=-.065+.078*Math.sin(Math.PI*.1*panTime+.33)
  cam.el=.356+.010*Math.sin(Math.PI*.1*panTime-.17)
  frameOpening(cam,aspect)
  cam.look[1]=.107+Math.min(.073,Math.max(0,1-aspect)*.13)
  cam.contactX=x;cam.contactZ=z;cam.update(w,h)
  r.grain(xyz,cat,color,undefined,1.04,true)
  r.grain(bed,spillStart-cat,null,undefined,1.13)
  r.grain(bed,count-spillStart,null,undefined,1.13,true,spillStart-cat)
  const whiskers=whiskerPose(t,swat,cues)
  r.drawMesh(whiskers.mesh,whiskers.position,whiskers.rotation)
  r.drawMesh('tray',[.045,0,.024])
  for(const p of pieces)r.drawMesh(p.mesh,p.position,p.rotation,p.scale)
  r.render(encoder,cam,2)
 },destroy(){for(const b of [src,xyz,color,tick,bed])b.destroy()}}
}
