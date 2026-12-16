import {makeWhiskers} from './whiskers.js?v=1'
import {makeGlass} from './glass.js?v=30'
import {tubPoint,tubTilt,tubLift} from './auger-seed.js?v=36'
import {makeAugerRig} from './auger-rig.js?v=36'
import {loadMeshes} from './assets/meshes/meshes.js?v=38'
import {makeSphere} from './assets/meshes/sphere.js'
export const zero=[0,0,0], unit=[0,0,0,1]
export const add=(a,b)=>[a[0]+b[0],a[1]+b[1],a[2]+b[2]]
export const sub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]]
export const mul=(a,b)=>a.map(x=>x*b)
export const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2]
export const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
export const normalize=a=>mul(a,1/(Math.hypot(...a)||1))
export const clamp=(x,a=0,b=1)=>Math.min(b,Math.max(a,x))
export const mix=(a,b,t)=>a+(b-a)*t
export const smooth=x=>clamp(x)**2*(3-2*clamp(x))
export const quat=(a,b)=>[...add(add(mul(a.slice(0,3),b[3]),mul(b.slice(0,3),a[3])),cross(a,b)),a[3]*b[3]-dot(a,b)]
export const turn=(a,p)=>[Math.sin(p/2)*a[0],Math.sin(p/2)*a[1],Math.sin(p/2)*a[2],Math.cos(p/2)]
export const euler=(pitch=0,yaw=0,roll=0)=>quat(quat(turn([0,1,0],yaw),turn([1,0,0],pitch)),turn([0,0,1],roll))
export const rotate=(q,p)=>add(p,mul(cross(q,add(cross(q,p),mul(p,q[3]))),2))
export const center=p=>[p.x,p.y,p.z]
export const attitude=p=>euler(p.pitch,p.yaw)
export const buf=(d,data,usage=GPUBufferUsage.STORAGE,label='Sift')=>{
 const size=typeof data==='number'?data:data.byteLength
 const b=d.createBuffer({label,size,usage:usage|GPUBufferUsage.COPY_DST})
 if(typeof data!=='number')d.queue.writeBuffer(b,0,data)
 return b
}
export function bindings(device,layout,resources){
 return device.createBindGroup({layout,entries:resources.map((val,binding)=>({binding,resource:val instanceof GPUBuffer?{buffer:val}:val}))})
}
export async function shader(device,name,version=14){
 const text=await (await fetch(new URL(name+'.wgsl?v='+version,import.meta.url))).text()
 const module=device.createShaderModule({label:name,code:text})
 if(module.getCompilationInfo){
 const errors=(await module.getCompilationInfo()).messages.filter(m=>m.type==='error')
 if(errors.length)throw Error(name+' '+errors.map(m=>m.lineNum+': '+m.message).join(' '))
 }
 return module
}
export class Camera{
 constructor(look,dist,el,az=0){this.look=look;this.dist=dist;this.el=el;this.az=az;this.zoom=1;this.offset=0}
 update(w,h){
  const q=this.q=euler(this.el,this.az)
  this.side=rotate(q,[1,0,0]);this.up=rotate(q,[0,1,0]);this.front=rotate(q,[0,0,1])
  this.eye=sub(this.look,mul(this.front,this.dist*this.zoom))
  this.focal=h/(2*Math.tan(Math.PI/10));this.w=w;this.h=h
 }
 project(p){
  const v=sub(p,this.eye),ratio=this.focal/dot(v,this.front)
  return [this.w*.5+ratio*dot(v,this.side),this.h*.5-ratio*dot(v,this.up)]
 }
 ray(x,y){
  return {origin:this.eye,direction:normalize(add(this.front,add(mul(this.side,(x-this.w*.5)/this.focal),mul(this.up,(this.h*.5-y)/this.focal))))}
 }
}
export async function createRenderer(device,canvas,phone){
 const rooms=new Map()
 // Fetch only the appropriate composition. Cache both if the device rotates.
 function background(tall){
  if(!rooms.has(tall)){
   const entry={}
   entry.ready=(async()=>{
    // Use the same image request as the loading screen and menu.
    const room=new Image()
    room.src=new URL(tall?'assets/bedroom-tall.png':'assets/bedroom.png',import.meta.url).href
    await room.decode()
    const bitmap=await createImageBitmap(room)
    const texture=device.createTexture({size:[bitmap.width,bitmap.height],format:'rgba8unorm',usage:GPUTextureUsage.COPY_DST|GPUTextureUsage.TEXTURE_BINDING|GPUTextureUsage.RENDER_ATTACHMENT})
    device.queue.copyExternalImageToTexture({source:bitmap},{texture},[bitmap.width,bitmap.height])
    bitmap.close()
    entry.view=texture.createView()
    return entry
   })()
   entry.ready.catch(e=>console.warn(e.message))
   rooms.set(tall,entry)
  }
  return rooms.get(tall)
 }
 const [module,models,initial,dustShader]=await Promise.all([shader(device,'renderer',33),loadMeshes(),background(innerWidth<.96*innerHeight).ready,shader(device,'auger-rig',36)])
 models.whiskers=makeWhiskers()
 models.sphere=makeSphere();models.glass=makeGlass()
 const context=canvas.getContext('webgpu')
 const format=navigator.gpu.getPreferredCanvasFormat()
 context.configure({device,format,alphaMode:'opaque'})
 const layouts=['uniform','read-only-storage'].map(type=>({type}))
 const group=types=>device.createBindGroupLayout({entries:types.map((type,binding)=>({binding,visibility:GPUShaderStage.VERTEX|GPUShaderStage.FRAGMENT,buffer:type}))})
 const globals=group(layouts), particles=group([layouts[1],layouts[1]])
 const lighting=device.createBindGroupLayout({entries:[
 {binding:0,visibility:GPUShaderStage.FRAGMENT,texture:{sampleType:'depth'}},
 {binding:1,visibility:GPUShaderStage.FRAGMENT,sampler:{type:'comparison'}},
 {binding:2,visibility:GPUShaderStage.FRAGMENT,texture:{sampleType:'float'}},
 {binding:3,visibility:GPUShaderStage.FRAGMENT,sampler:{type:'filtering'}}]})
 const transform=buf(device,144,GPUBufferUsage.UNIFORM),slots=buf(device,48*128),blank=buf(device,16)
 const scene=bindings(device,globals,[transform,slots]),empty=bindings(device,particles,[blank,blank])
 const shadow=device.createTexture({size:[phone?1024:1536,phone?1024:1536],format:'depth24plus',usage:GPUTextureUsage.RENDER_ATTACHMENT|GPUTextureUsage.TEXTURE_BINDING})
 const shadowView=shadow.createView(),compare=device.createSampler({compare:'less-equal',minFilter:'linear',magFilter:'linear'})
 const sample=device.createSampler({minFilter:'linear',magFilter:'linear',addressModeU:'mirror-repeat'})
 function lightingFor(tall){
  let entry=background(tall)
  if(!entry.view)entry=initial
  return entry.bind??=bindings(device,lighting,[shadowView,compare,entry.view,sample])
 }
 const buffers=[{arrayStride:36,attributes:[0,1,2].map(i=>({shaderLocation:i,offset:i*12,format:'float32x3'}))}]
 function pipeline(vs,fs,mesh=false,cull="none"){
  const layout=device.createPipelineLayout({bindGroupLayouts:fs?[globals,particles,lighting]:[globals,particles]})
  const transparent=vs==='bottle'||fs==='polycarbonate'||vs==='floorContact'
  return device.createRenderPipelineAsync({label:vs,layout,vertex:{module,entryPoint:vs,buffers:mesh?buffers:[]},
   ...(fs?{fragment:{module,entryPoint:fs,targets:[{format,...transparent?{blend:{color:{srcFactor:'src-alpha',dstFactor:'one-minus-src-alpha'},alpha:{srcFactor:'one',dstFactor:'zero'}}}:{}}]}}:{}),
   primitive:{topology:'triangle-list',cullMode:cull},
   depthStencil:{format:'depth24plus',depthCompare:'less',depthWriteEnabled:vs!=='table'&&!transparent}})
 }
 const [back,solid,chips,cast,castP,glassBack,glassFront,metal,tubeBack,tubeFront,contact,rubber,dustPass]=await Promise.all([
  pipeline('table','surface'),pipeline('mesh','plastic',true),pipeline('grain','rock'),pipeline('shadowMesh',null,true),pipeline('castChip'),
  pipeline('bottle','windowGlass',true,'front'),pipeline('bottle','windowGlass',true,'back'),pipeline('mesh','steel',true),
  pipeline('mesh','polycarbonate',true,'front'),pipeline('mesh','polycarbonate',true,'back'),
  pipeline('floorContact','contactFalloff'),pipeline('mesh','rubber',true),
  device.createComputePipelineAsync({layout:'auto',compute:{module:dustShader,entryPoint:'markBore'}})
 ])
 const cache={}, light=normalize([.61,.94,.38]), across=normalize(cross([0,0,1],light)), above=cross(light,across)
 let depth, targetView, glassId=-1
 const objects=[],batches=[],matrices=new Float32Array(12*128)
 const groups=new WeakMap()
 const meshFor=name=>{
  if(!cache[name]){
   const m=models[name];if(!m)throw Error('Missing mesh '+name)
   cache[name]=[buf(device,m.vertices,GPUBufferUsage.VERTEX),buf(device,m.indices,GPUBufferUsage.INDEX),m.indices.length]
  }return cache[name]
 }
 function record(position,rotation,size,colored=0,boost=1){
  const i=objects.length+batches.length
  matrices.set([...position,boost,...rotation,...size,colored],12*i)
  return i
 }
 function drawMesh(name,position=zero,rotation=unit,size=1){
  const i=record(position,rotation,Array.isArray(size)?size:[size,size,size])
  objects.push({i,mesh:meshFor(name),material:name==='flight'?metal:name==='rubberMat'?rubber:solid})
 }
 function grain(positions,count,colors,offset=zero,boost=1,shadows=false,first=0){
  if(!count)return
  let g=groups.get(positions)
  if(!g||g.colors!==colors){
   g={colors,binding:bindings(device,particles,[positions,colors||blank])}
   groups.set(positions,g)
  }
  const i=record(offset,unit,[1,1,1],colors?1:0,boost)
  batches.push({i,count,binding:g.binding,shadows,first,positions})
 }
 const pickup=tubPoint(-.055,.0255,0),incline=turn([0,0,1],tubTilt+Math.atan2(.6,.8))
 let coating,phase,pipeSlot,matEnabled=false
 function auger(turns,mat=false){
  if(!coating){
   Object.assign(models,makeAugerRig())
   const dust=buf(device,64*144*4),count=buf(device,16,GPUBufferUsage.UNIFORM)
   coating={dust,count,read:bindings(device,particles,[blank,dust])}
  }
  phase=turns
  matEnabled=mat
  if(mat)drawMesh('rubberMat')
  drawMesh('basin',[0,tubLift,0],turn([0,0,1],tubTilt))
  drawMesh('flight',pickup,quat(incline,turn([1,0,0],-2*Math.PI*turns)))
 }
 function prepareTube(encoder){
  pipeSlot=record(pickup,incline,[1,1,1])
  const cloud=batches[0]
  if(!cloud)return
  if(cloud.positions!==coating.positions){
   encoder.clearBuffer(coating.dust)
   coating.positions=cloud.positions
   coating.bind=bindings(device,dustPass.getBindGroupLayout(0),[cloud.positions,coating.dust,coating.count])
   coating.phase=undefined
  }
  if(phase===coating.phase)return
  coating.phase=phase
  device.queue.writeBuffer(coating.count,0,new Uint32Array([cloud.count]))
  const pass=encoder.beginComputePass()
  pass.setPipeline(dustPass);pass.setBindGroup(0,coating.bind)
  pass.dispatchWorkgroups(Math.ceil(cloud.count/128))
  pass.end()
 }
 function glass(hex,squeeze,x=0){
  glassId=record([x,0,0],unit,[1,1,1],0,squeeze)
 }
 function render(encoder,cam,clean=false,grainShadows=true){
  if(phase!==undefined){clean=4;prepareTube(encoder)}
  else if(coating){coating.positions=coating.bind=undefined}
  const dpr=Math.min(window.devicePixelRatio||1,phone?1.45:1.8,2100/Math.max(cam.w,cam.h))
  const w=Math.max(1,Math.round(cam.w*dpr)),h=Math.max(1,Math.round(cam.h*dpr))
  if(!depth||canvas.width!==w||canvas.height!==h){
   canvas.width=w;canvas.height=h;depth?.destroy()
   depth=device.createTexture({size:[w,h],format:'depth24plus',usage:GPUTextureUsage.RENDER_ATTACHMENT})
   targetView=depth.createView()
  }
  device.queue.writeBuffer(transform,0,new Float32Array([...cam.eye,1,...cam.side,cam.focal*2/cam.w,...cam.up,cam.focal*2/cam.h,
   ...cam.front,1,...light,0,...across,1.7,...above,2.05,clean===2?-.145:.02,.06,0,0,+clean,phase!==undefined?+matEnabled:cam.contactX||0,cam.contactZ||0,grainShadows?0:1]))
  device.queue.writeBuffer(slots,0,matrices)
  for(const depthOnly of [true,false]){
   const pass=encoder.beginRenderPass({colorAttachments:depthOnly?[]:[{view:context.getCurrentTexture().createView(),loadOp:'clear',clearValue:[.9,.9,.87,1],storeOp:'store'}],
    depthStencilAttachment:{view:depthOnly?shadow.createView():targetView,depthLoadOp:'clear',depthClearValue:1,depthStoreOp:depthOnly?'store':'discard'}})
   pass.setBindGroup(0,scene);pass.setBindGroup(1,empty)
   if(!depthOnly){pass.setBindGroup(2,lightingFor(cam.w<.96*cam.h));pass.setPipeline(back);pass.draw(6)}
   let active
   for(const {i,mesh:[verts,indices,count],material} of objects){
    const next=depthOnly?cast:material
    if(active!==next){pass.setPipeline(next);active=next}
    pass.setVertexBuffer(0,verts);pass.setIndexBuffer(indices,'uint32');pass.drawIndexed(count,1,0,0,i)
   }
   if(!depthOnly&&phase!==undefined&&grainShadows){
    pass.setPipeline(contact)
    for(const b of batches)if(b.shadows){
     pass.setBindGroup(1,b.binding);pass.draw(b.count*6,1,b.first*6,b.i)
    }
    pass.setBindGroup(1,empty)
   }
   if(!depthOnly||grainShadows){
    pass.setPipeline(depthOnly?castP:chips)
    for(const b of batches){
     if(depthOnly&&!b.shadows)continue
     pass.setBindGroup(1,b.binding);pass.draw(b.count*6,1,b.first*6,b.i)
    }
   }
   if(!depthOnly&&phase!==undefined){
    const [vb,ib,count]=meshFor('casing')
    pass.setBindGroup(1,coating.read)
    pass.setVertexBuffer(0,vb);pass.setIndexBuffer(ib,'uint32')
    for(const material of [tubeBack,tubeFront]){
     pass.setPipeline(material);pass.drawIndexed(count,1,0,0,pipeSlot)
    }
   }
   if(!depthOnly&&glassId>=0){
    const [vb,ib,count]=meshFor('glass')
    pass.setVertexBuffer(0,vb);pass.setIndexBuffer(ib,'uint32')
    for(const material of [glassBack,glassFront]){
     pass.setPipeline(material);pass.drawIndexed(count,1,0,0,glassId)
    }
    glassId=-1
   }
   pass.end()
  }
  clear()
 }
 function clear(){objects.length=batches.length=0;phase=undefined;glassId=-1}
 return {glass,auger,drawMesh,grain,render,clear}
}
