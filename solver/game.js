// Reuse the Auger contact laws with a tray, scoop or bottle in the game frame.
import {launchVelocities} from './launch.js?v=29'
const parked={x:0,y:.85,z:0,pitch:0,yaw:0,slats:14}
const cache=new WeakMap()
function frame(data,i,p){
 const cy=Math.cos(p.yaw),sy=Math.sin(p.yaw),cx=Math.cos(p.pitch),sx=Math.sin(p.pitch)
 data.set([p.x,p.y,p.z,p.slats,cy,0,-sy,0,sx*sy,cx,sx*cy,0,sy*cx,-sx,cy*cx,0],i)
}
function blend(a,b,t){
 const mix=k=>a[k]+(b[k]-a[k])*t
 return {x:mix('x'),y:mix('y'),z:mix('z'),pitch:mix('pitch'),yaw:mix('yaw'),slats:b.slats}
}
async function compile(device,multi,compact,modelId){
 const id=modelId==='examm20'?'game20':modelId==='examm19'?'game19':compact?'game18':multi?'game17':'game16'
 const response=await fetch(new URL('./'+id+'.wgsl?v=46',import.meta.url))
 if(!response.ok)throw Error('Missing '+id+' shader')
 const module=device.createShaderModule({label:id,code:await response.text()})
 const errors=(await module.getCompilationInfo()).messages.filter(e=>e.type==='error')
 if(errors.length)throw Error(errors.map(e=>e.lineNum+' '+e.message).join('\n'))
 const group=device.createBindGroupLayout({entries:Array.from({length:multi?9:6},(_,binding)=>({
  binding,visibility:GPUShaderStage.COMPUTE,buffer:binding?{type:'storage'}:{type:'uniform',hasDynamicOffset:true}
 }))})
 const layout=device.createPipelineLayout({bindGroupLayouts:[group]})
 const names=multi?['Bin','Gather','Relax','Advance']:['Bin','Solve','Advance']
 const kernels=await Promise.all(names.map(entryPoint=>device.createComputePipelineAsync({label:id+entryPoint,layout,compute:{module,entryPoint}})))
 return {group,kernels}
}

export async function createGameSolver(device,modelId,capacity,bottle){
 const v20=modelId==='examm20'
 const compact=v20||modelId==='examm19'||modelId==='examm18'
 const multi=compact||modelId==='examm17'
 if(!Number.isInteger(capacity)||capacity<1||capacity>1850398)throw RangeError('Invalid capacity')
 if(!cache.has(device))cache.set(device,new Map())
 const programs=cache.get(device)
 if(!programs.has(modelId))programs.set(modelId,compile(device,multi,compact,modelId))
 const {group,kernels}=await programs.get(modelId)
 const limit=Math.min(device.limits.maxBufferSize,device.limits.maxStorageBufferBindingSize)
 // Two banks, EXAMM-20 uses 24 bytes per directed contact, earlier models use 32. Keep memory bounded on mobile.
 const budget=Math.min(limit,limit<=134217728?134217728:268435456)
 const slots=multi?2*Math.min(12,Math.floor(budget/(32*capacity))):0
 if((multi&&slots<4)||capacity*(multi?48:64)>limit)throw Error('Choose a smaller grain count for this device.')
 const bytes=multi?352:176, stride=Math.ceil(bytes/device.limits.minUniformBufferOffsetAlignment)*device.limits.minUniformBufferOffsetAlignment
 const bufferList=[], maxSteps=1200
 function destroy(){for(const b of bufferList)b.destroy()}
 function allocate(size,usage=GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_SRC|GPUBufferUsage.COPY_DST){
  const b=device.createBuffer({size,usage,label:modelId+' '+bufferList.length})
  bufferList.push(b)
  return b
 }
 device.pushErrorScope('out-of-memory')
 let params,positions,states
 try{
  params=allocate(2*maxSteps*stride,GPUBufferUsage.UNIFORM|GPUBufferUsage.COPY_DST)
  positions=allocate(16*capacity)
  states=allocate(48*capacity)
  allocate((multi?48:64)*capacity)
  allocate((2097152+capacity)*4)
  allocate(4*capacity)
  if(multi){allocate((v20?12:16)*slots*capacity);allocate(32*capacity);allocate((v20?12:16)*slots*capacity)}
 }catch(e){destroy();throw e}
 finally{
  const error=await device.popErrorScope()
  if(error){destroy();throw Error('Insufficient GPU memory for '+modelId+'. Choose a smaller grain count.')}
 }
 const bind=list=>device.createBindGroup({layout:group,entries:list.map((buffer,binding)=>({
  binding,resource:binding?{buffer}:{buffer,size:bytes}
 }))})
 const normal=bind(bufferList),swap=bufferList.slice()
 ;[swap[2],swap[3]]=[swap[3],swap[2]]
 const reverse=multi?bind(swap):null
 const data=new Float32Array(maxSteps*stride/4)
 const materials={material:[.56,.448,.68,.02],materials:[[.56,.448,.04,.20,36],[.38,.30,.015,.30,36],null,[.32,.24,.01,.40,70]]}
 let count=0,phase=0,tick=0,offset=0,previous=null
 function upload(points,at,speed,sleeping=false){
  if(!(points instanceof Float32Array)||points.length%4||!Number.isInteger(at)||at<0||at>count||at+points.length/4>capacity)
   throw RangeError('Invalid grain upload')
  const n=points.length/4
  if(!n)return
  const state=new Float32Array(n*12)
  if(sleeping)for(let j=0;j<n;j++)state[j*12+3]=-1
  if(speed!==0){
   const velocity=launchVelocities(n,speed)
   for(let j=0;j<n;j++)state[12*j+1]=velocity[4*j+1]
  }
  device.queue.writeBuffer(positions,16*at,points)
  device.queue.writeBuffer(states,48*at,state)
  count=Math.max(count,at+n)
 }
 function step(encoder,pose,steps){
  if(!Number.isInteger(steps)||steps<0||steps>480)throw RangeError('Expected 0..480 ticks')
  phase+=steps*5
  const n=Math.floor(phase/2)
  phase%=2
  if(!count||!n)return n
  const goal=bottle||!pose?parked:{...parked,...pose}
  if(!previous||previous.y>.45||goal.y>.45)previous=goal
  if(offset+n>2*maxSteps)offset=0
  const blocks=Math.ceil(count/128)
  const pass=encoder.beginComputePass({label:modelId+' contacts'})
  const run=kernel=>{pass.setPipeline(kernel);pass.dispatchWorkgroups(blocks)}
  let last=previous
  for(let k=0;k<n;k++,tick++){
   const i=k*stride/4,at=(offset+k)*stride
   const p=goal===last?goal:blend(previous,goal,(k+1)/n)
   frame(data,i,p);frame(data,i+16,last);last=p
   data.set([bottle?1:0,pose?.ax??0,pose?.az??0,slots,count,0,0,tick%3===0?1:0],i+32)
   if(multi){
    if(compact)data[i+65]=capacity
    for(const m of [0,1,3]){
     const row=materials.materials[m]
     for(let k=0;k<4;k++)data[i+40+4*m+k]=row[k]
     data[i+64+4*m]=row[4]
    }
   }else data.set(materials.material,i+40)
   pass.setBindGroup(0,normal,[at])
   run(kernels[0]);run(kernels[1])
   if(multi){
    pass.setPipeline(kernels[2])
    for(let j=0;j<(v20?4:compact?6:8);j++){
     pass.setBindGroup(0,j%2?normal:reverse,[at])
     pass.dispatchWorkgroups(blocks)
    }
   }
   run(kernels.at(-1))
  }
  pass.end()
  device.queue.writeBuffer(params,offset*stride,data.buffer,0,n*stride)
  previous=goal;offset+=n
  return n
 }
 return {materials,modelId,capacity,bottle,hz:1200,velocityScale:1,slots,positions,velocities:states,
  get count(){return count},get samples(){return tick},
  reset(points=new Float32Array(),asleep=true){
   count=phase=tick=0;previous=null
   const encoder=device.createCommandEncoder()
   encoder.clearBuffer(bufferList[4])
   device.queue.submit([encoder.finish()])
   upload(points,0,0,asleep&&!bottle)
  },
  drop(points,at=count,speed=.08){upload(points,at,speed)},step,destroy}
}
