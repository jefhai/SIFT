import {augerSeed} from './auger-seed.js?v=36'
// Stable radix permutation. Only the order of the four-float records changes.
export function spatialOrder(data){
 const n=data.length/4
 let codes=new Uint32Array(n),sorted=new Uint32Array(n),next=new Float32Array(data.length)
 function spread(x){
  let v=Math.max(0,Math.min(1023,Math.floor(1024*x)+512))
  v=(v|(v<<16))&0x030000FF
  v=(v|(v<<8))&0x0300F00F
  v=(v|(v<<4))&0x030C30C3
  return (v|(v<<2))&0x09249249
 }
 for(let i=0;i<n;i++){
  const k=4*i
  codes[i]=spread(data[k])|(spread(data[k+1])<<1)|(spread(data[k+2])<<2)
 }
 const buckets=new Uint32Array(1024)
 for(let shift=0;shift<30;shift+=10){
  buckets.fill(0)
  for(let i=0;i<n;i++)buckets[(codes[i]>>>shift)&1023]++
  let total=0
  for(let i=0;i<1024;i++){
   const len=buckets[i];buckets[i]=total;total+=len
  }
  for(let i=0;i<n;i++){
   const j=buckets[(codes[i]>>>shift)&1023]++
   sorted[j]=codes[i]
   for(let a=0;a<4;a++)next[4*j+a]=data[4*i+a]
  }
  ;[data,next]=[next,data];[codes,sorted]=[sorted,codes]
 }
 return data
}
const cache=new WeakMap(),fastCache=new WeakMap()
async function compile(device,fast){
 const src=await fetch(new URL(fast?'./solver/auger20fast.wgsl?v=46':'./solver/auger20.wgsl?v=46',import.meta.url))
 if(!src.ok)throw Error('Could not load EXAMM-20.')
 const module=device.createShaderModule({label:'EXAMM-20 · Material contacts',code:await src.text()})
 const errors=(await module.getCompilationInfo()).messages.filter(m=>m.type==='error')
 if(errors.length)throw Error(errors.map(m=>m.lineNum+' '+m.message).join('\n'))
 const group=device.createBindGroupLayout({entries:Array.from({length:9},(_,binding)=>({
  binding,visibility:GPUShaderStage.COMPUTE,buffer:binding?{type:'storage'}:{type:'uniform',hasDynamicOffset:true}
 }))})
 const layout=device.createPipelineLayout({bindGroupLayouts:[group]})
 const kernels=await Promise.all(['Bin','Gather','Relax','Advance'].map(entryPoint=>
   device.createComputePipelineAsync({layout,compute:{module,entryPoint}})))
 return {kernels,group}
}
export async function createAuger20(device,count,weights,probe=false,fast=false){
 const programs=fast?fastCache:cache
 if(!programs.has(device))programs.set(device,compile(device,fast))
 const {kernels,group}=await programs.get(device)
 const hz=fast?420:1200,passes=4
 const seed=probe?new Float32Array(count*4):spatialOrder(augerSeed(count,weights))
 const stride=Math.max(256,device.limits.minUniformBufferOffsetAlignment)
 const steps=fast?60:30,data=new Float32Array(steps*stride/4),buffers=[]
 const storage=GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_DST
 function make(size,usage=storage){
  const b=device.createBuffer({size,usage,label:'EXAMM-20'})
  buffers.push(b)
  return b
 }
 const params=make(steps*stride,GPUBufferUsage.UNIFORM|GPUBufferUsage.COPY_DST)
 const positions=make(count*16,storage|GPUBufferUsage.COPY_SRC)
 const state=make(count*48,storage|(probe?GPUBufferUsage.COPY_SRC:0))
 make(count*48)
 make(524288*4)
 make(count*4)
 make(count*(fast?18:12)*24)
 make(count*32)
 make(count*(fast?18:12)*24)
 device.queue.writeBuffer(positions,0,seed)
 function bind(items){
  return device.createBindGroup({layout:group,entries:items.map((buffer,i)=>({
   binding:i,resource:i?{buffer}:{buffer,size:208}
  }))})
 }
 const normal=bind(buffers),swap=buffers.slice()
 ;[swap[2],swap[3]]=[swap[3],swap[2]]
 const reverse=bind(swap)
 let phase=0,carry=0,previous=0,release=0,totalSteps=0
 return {positions,state,hz,passes,liveCount:count,count,get totalSteps(){return totalSteps},get phase(){return phase},
  step(encoder,dt,rpm,materials,mat){
   carry=Math.min(30,carry+hz*dt)
   const n=Math.floor(carry)
   if(!n||!this.liveCount)return
   carry-=n
   // Split the first quarter-second after any new grains enter the bed.
   // This includes a reset and each batch of a continuous pour.
   if(fast&&this.liveCount>previous)release=105
   previous=this.liveCount
   const half=Math.min(n,release)
   release-=half
   const updates=n+half
   totalSteps+=updates
   const blocks=Math.ceil(this.liveCount/128)
   const pass=encoder.beginComputePass({label:'Auger · multi-contact iteration'})
   for(let i=0;i<updates;i++){
    const j=i*stride/4,split=i<2*half?2:1
    data[j]=this.liveCount;data[j+1]=phase;data[j+2]=rpm*Math.PI/30;data[j+3]=mat?1:0
    for(let m=0;m<6;m++){
     const row=materials[m]
     for(let k=0;k<4;k++)data[j+4+4*m+k]=row[k]
     data[j+28+4*m]=row[4]
    }
    data[j+30]=split
    data[j+29]=count // allocated stride, independent of liveCount
    pass.setBindGroup(0,normal,[i*stride])
    pass.setPipeline(kernels[0]);pass.dispatchWorkgroups(blocks)
    pass.setPipeline(kernels[1]);pass.dispatchWorkgroups(blocks)
    pass.setPipeline(kernels[2])
    for(let k=0;k<passes;k++){
     pass.setBindGroup(0,k%2?normal:reverse,[i*stride])
     pass.dispatchWorkgroups(blocks)
    }
    pass.setPipeline(kernels[3]);pass.dispatchWorkgroups(blocks)
    phase=(phase+rpm/(60*hz*split))%1
   }
   pass.end()
   device.queue.writeBuffer(params,0,data.buffer,0,updates*stride)
  },
  destroy(){for(const buffer of buffers)buffer.destroy()}
 }
}
