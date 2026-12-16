import {augerSeed} from './auger-seed.js?v=36'

// The layout and fixed timestep match Assets/Resources/Auger.compute. One uniform
// slot per tick prevents later queue writes from moving the flight ahead of its grains.
const programs=new WeakMap()
async function compile(device){
 const response=await fetch(new URL('./solver/auger.wgsl?v=36',import.meta.url))
 if(!response.ok)throw Error('The auger compute shader could not be loaded.')
 const module=device.createShaderModule({label:'EXAMM-16 · Auger',code:await response.text()})
 const errors=(await module.getCompilationInfo()).messages.filter(m=>m.type==='error')
 if(errors.length)throw Error(errors.map(m=>m.lineNum+' '+m.message).join('\n'))
 const group=device.createBindGroupLayout({entries:Array.from({length:6},(_,binding)=>({
  binding,visibility:GPUShaderStage.COMPUTE,buffer:binding?{type:'storage'}:{type:'uniform',hasDynamicOffset:true}
 }))})
 const layout=device.createPipelineLayout({bindGroupLayouts:[group]})
 const kernels=await Promise.all(['Bin','Solve','Advance'].map(entryPoint=>
   device.createComputePipelineAsync({layout,compute:{module,entryPoint}})))
 return {kernels,group}
}

export async function createAuger(device,count,weights){
 if(!programs.has(device))programs.set(device,compile(device))
 const {kernels,group}=await programs.get(device)
 const seed=augerSeed(count,weights)
 const stride=Math.max(256,device.limits.minUniformBufferOffsetAlignment)
 const steps=30, data=new Float32Array(steps*stride/4),buffers=[]
 const storage=GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_DST
 const make=(size,usage=storage)=>{
  const b=device.createBuffer({size,usage,label:'Auger'})
  buffers.push(b)
  return b
 }
 const params=make(steps*stride,GPUBufferUsage.UNIFORM|GPUBufferUsage.COPY_DST)
 const positions=make(count*16,storage|GPUBufferUsage.COPY_SRC)
 make(count*48)
 make(count*64)
 make(524288*4)
 make(count*4)
 device.queue.writeBuffer(positions,0,seed)
 const binding=device.createBindGroup({layout:group,entries:buffers.map((buffer,i)=>({
  binding:i,resource:i?{buffer}:{buffer,size:32}
 }))})
 let phase=0,carry=0,sub=0
 return {positions,count,get phase(){return phase},
  step(encoder,dt,rpm,material){
   carry=Math.min(steps,carry+1200*dt)
   const n=Math.floor(carry)
   if(!n)return
   carry-=n
   const pass=encoder.beginComputePass({label:'Auger · EXAMM-16 contact'})
   for(let i=0;i<n;i++){
    const j=i*stride/4
    data[j]=count;data[j+1]=phase;data[j+2]=rpm*Math.PI/30
    data[j+3]=sub===0?1:0
    sub=(sub+1)%3
    data.set(material,j+4)
    pass.setBindGroup(0,binding,[i*stride])
    for(const kernel of kernels){
     pass.setPipeline(kernel)
     pass.dispatchWorkgroups(Math.ceil(count/128))
    }
    phase=(phase+rpm/72000)%1
   }
   pass.end()
   device.queue.writeBuffer(params,0,data.buffer,0,n*stride)
  },
  destroy(){for(const buffer of buffers)buffer.destroy()}
 }
}
