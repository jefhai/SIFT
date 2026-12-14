// EXAMM 5–7 share a 480 Hz contact host and a swept-tool local guard.
// The three banks hold the two nominal histories and one split-step history.
const parked = {x:0,y:.85,z:0,pitch:0,yaw:0,slats:12};
const kernelNames = ['Predict','LocalPredict','Gather','Solve','BottleKick','BottleProject'];
const pipelines = new WeakMap(), sources = new Map();
const stripes = 2048;
function bindingLimit(device) {
  return Math.min(device.limits.maxStorageBufferBindingSize,device.limits.maxBufferSize);
}
export function supportsSubsteps(device,capacity=600000) {
  return device.limits.maxStorageBuffersPerShaderStage>=11 &&
    bindingLimit(device)>=Math.max(128*1024*1024,80*(capacity+8*stripes));
}
function source(name) {
  if (!sources.has(name)) {
    const pending=fetch(new URL(name+'.wgsl',import.meta.url)).then(r=>{
      if (!r.ok) throw Error('SIFT shader '+name+': HTTP '+r.status);
      return r.text();
    });
    sources.set(name,pending);
    pending.catch(()=>sources.delete(name));
  }
  return sources.get(name);
}
async function compile(device,id,variant) {
  const parts=await Promise.all(['common','contact','attention-weights','attention'].map(source));
  const code='const variant='+variant+'u;\n'+parts.join('\n');
  const module=device.createShaderModule({code,label:id});
  if (module.getCompilationInfo) {
    const messages=(await module.getCompilationInfo()).messages.filter(m=>m.type==='error');
    if (messages.length) throw Error(id+' '+messages.map(m=>m.lineNum+': '+m.message).join('\n'));
  }
  const entries=Array.from({length:12},(_,binding)=>({
    binding,visibility:GPUShaderStage.COMPUTE,
    buffer:binding ? {type:'storage'} : {type:'uniform',hasDynamicOffset:true,minBindingSize:144}
  }));
  const bindLayout=device.createBindGroupLayout({entries});
  const layout=device.createPipelineLayout({bindGroupLayouts:[bindLayout]});
  const shader={};
  await Promise.all(kernelNames.filter(k=>k!=='Gather'||variant===7).map(async entryPoint=>{
    shader[entryPoint]=await device.createComputePipelineAsync({
      label:id+' '+entryPoint,layout,compute:{module,entryPoint}
    });
  }));
  return {shader,bindLayout};
}

function lerp(a,b,t) {
  const p={slats:b.slats};
  for (const key of ['x','y','z','pitch','yaw']) p[key]=a[key]+(b[key]-a[key])*t;
  return p;
}
function divisions(a,b,variant) {
  const low=p=>p.y-.067*Math.abs(Math.sin(p.pitch))-.003;
  if (Math.min(low(a),low(b))>.065) return 1;
  const d=Math.hypot(b.x-a.x,b.y-a.y,b.z-a.z)+.1*(Math.abs(b.pitch-a.pitch)+Math.abs(b.yaw-a.yaw));
  if (d<.00006) return 1;
  return d>(variant===5?.000545:.00085) ? 4 : 2;
}
function frame(data,i,p,w) {
  const cy=Math.cos(p.yaw),sy=Math.sin(p.yaw),cx=Math.cos(p.pitch),sx=Math.sin(p.pitch);
  data.set([p.x,p.y,p.z,w, cy,0,-sy,.109/(p.slats+1), sx*sy,cx,sx*cy,p.slats,
    cx*sy,-sx,cx*cy,0],i);
}

export async function createSubstepSolver(device,id,capacity,scale=1,{bottle=false}={}) {
  const variant=Number(id.slice(-1)), n=capacity;
  if (![5,6,7].includes(variant) || scale!==1 || !Number.isInteger(n) || n<1 || n>1850398)
    throw RangeError('Invalid substep solver configuration');
  if (!supportsSubsteps(device,n))
    throw Error(id+' requires 11 storage bindings and sufficient history capacity. Try fewer grains.');
  if (!pipelines.has(device)) pipelines.set(device,new Map());
  const cache=pipelines.get(device);
  if (!cache.has(id)) {
    const task=compile(device,id,variant);
    cache.set(id,task);
    task.catch(()=>cache.delete(id));
  }
  const {shader,bindLayout}=await cache.get(id);
  const wanted=n<4096 ? 8 : variant===7 ? 896 : 512;
  const blocks=Math.min(wanted,Math.floor((bindingLimit(device)/80-n)/stripes));
  const bank=80*(n+stripes*blocks);
  const meta=variant===5 ? 2 : variant===6 ? 3 : 4;
  const sizes=[16*n,16*n,4*164*116*104,4*n,16*n,16*n,4*(n+2053),16*meta*n,bank,bank,bank];
  const U=GPUBufferUsage;
  const fields=sizes.map((size,i)=>device.createBuffer({label:id+' field '+i,size,
    usage:U.STORAGE|U.COPY_SRC|U.COPY_DST|(i===0?U.VERTEX:0)}));
  const [positions,velocities,grid,,,,wake,owners]=fields;
  const args=device.createBuffer({label:id+' active groups',size:12,usage:U.COPY_DST|U.INDIRECT});
  const stride=Math.max(256,device.limits.minUniformBufferOffsetAlignment);
  const slots=4096, uniforms=device.createBuffer({label:id+' local frames',size:slots*stride,
    usage:U.UNIFORM|U.COPY_DST});
  const bind=device.createBindGroup({layout:bindLayout,entries:[
    {binding:0,resource:{buffer:uniforms,size:144}},
    ...fields.map((buffer,i)=>({binding:i+1,resource:{buffer}}))
  ]});
  const params=new Float32Array(1920*stride/4), words=new Uint32Array(params.buffer);
  let count=0, tick=0, previous=null, offset=0;

  function upload(points,at,reset,asleep,speed=.08) {
    if (!(points instanceof Float32Array) || points.length%4 || !Number.isInteger(at) ||
        at<0 || at>count || at+points.length/4>n || !Number.isFinite(speed) || speed<0)
      throw RangeError('Invalid grain upload');
    if (reset) { count=0; tick=0; previous=null; }
    const len=points.length/4;
    if (!len) return;
    const flow=new Float32Array(points.length);
    for (let i=0;i<len;i++) {
      flow[4*i+1]=reset?0:-speed;
      flow[4*i+3]=asleep?36:0;
    }
    device.queue.writeBuffer(positions,16*at,points);
    device.queue.writeBuffer(velocities,16*at,flow);
    const encoder=device.createCommandEncoder();
    encoder.clearBuffer(wake,4*at,4*len);
    if (reset) encoder.clearBuffer(wake,4*(n+2052),4);
    // Clearing the owner page heads disconnects all previous overflow chains.
    for (let row=0;row<meta;row++) encoder.clearBuffer(owners,16*(row*n+at),16*len);
    for (const history of fields.slice(8)) encoder.clearBuffer(history,16*at,16*len);
    device.queue.submit([encoder.finish()]);
    if (!reset && at<count) device.queue.writeBuffer(wake,0,new Uint32Array(count).fill(1));
    count=Math.max(count,at+len);
  }
  function step(encoder,pose,steps) {
    if (!Number.isInteger(steps) || steps<0 || steps>480) throw RangeError('Expected 0..480 ticks');
    const goal=pose && !bottle ? {x:pose.x,y:pose.y,z:pose.z,pitch:pose.pitch??0,
      yaw:pose.yaw??0,slats:pose.slats??12} : parked;
    const ax=bottle ? (pose?.ax??0) : 0, az=bottle ? (pose?.az??0) : 0;
    if (!Number.isFinite(goal.x+goal.y+goal.z+goal.pitch+goal.yaw+goal.slats+ax+az) || goal.slats<1)
      throw RangeError('Invalid tool parameters');
    if (!previous || previous.y>.45 || goal.y>.45) previous=goal;
    if (!count || !steps) { previous=goal; return 0; }
    let records=0, a=previous;
    for (let k=0;k<steps;k++,tick++) {
      const b=lerp(previous,goal,(k+1)/steps), div=divisions(a,b,variant);
      let from=a;
      for (let j=1;j<=div;j++) {
        const phase=div===1 ? 0 : j===div ? 4 : j;
        const to=j===div ? b : lerp(a,b,j/div);
        const moving=from.x!==to.x || from.y!==to.y || from.z!==to.z ||
          from.pitch!==to.pitch || from.yaw!==to.yaw || from.slats!==to.slats;
        const i=records++*stride/4;
        frame(params,i,to,1/(480*div));
        frame(params,i+16,from,moving?1:0);
        if (bottle) {
          params[i+15]=-1;
          params[i+23]=ax/480;
          params[i+27]=az/480;
        }
        words[i+32]=count; words[i+33]=tick; words[i+34]=n; words[i+35]=blocks*8+phase;
        from=to;
      }
      a=b;
    }
    previous=goal;
    if (offset+records>slots) offset=0;
    device.queue.writeBuffer(uniforms,offset*stride,params,0,records*stride/4);
    const groups=Math.ceil(count/256);
    for (let j=0;j<records;j++,offset++) {
      const phase=words[j*stride/4+35]&7;
      const global=phase===0 || phase===1 || phase===4;
      encoder.clearBuffer(grid);
      encoder.clearBuffer(wake,4*(n+(global?0:4)),4*(stripes+(global?4:0)));
      const pre=encoder.beginComputePass();
      pre.setBindGroup(0,bind,[offset*stride]);
      if (bottle && (ax || az)) {
        pre.setPipeline(shader.BottleKick);
        pre.dispatchWorkgroups(groups);
      }
      if (global) {
        pre.setPipeline(shader.Predict);
        pre.dispatchWorkgroups(groups);
      } else {
        pre.setPipeline(shader.LocalPredict);
        pre.dispatchWorkgroupsIndirect(args,0);
      }
      pre.end();
      if (global) encoder.copyBufferToBuffer(wake,4*(n+1),args,0,12);
      const solve=encoder.beginComputePass();
      solve.setBindGroup(0,bind,[offset*stride]);
      if (variant===7) {
        solve.setPipeline(shader.Gather);
        solve.dispatchWorkgroupsIndirect(args,0);
      }
      solve.setPipeline(shader.Solve);
      solve.dispatchWorkgroupsIndirect(args,0);
      if (bottle) {
        solve.setPipeline(shader.BottleProject);
        solve.dispatchWorkgroups(groups);
      }
      solve.end();
    }
    return steps;
  }
  return {positions,velocities,capacity,modelId:id,hz:480,velocityScale:1,bottle,blocks,
    get count(){return count;},get samples(){return tick;},
    reset(points=new Float32Array(),asleep=true){upload(points,0,true,asleep);},
    drop(points,at=count,speed=.08){upload(points,at,false,false,speed);},
    step,destroy(){args.destroy(); uniforms.destroy(); for (const b of fields) b.destroy();}
  };
}
