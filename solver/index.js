// Browser hosts for the archived SIFT scenes. The caller owns the device,
// command encoder and rendering. All data passed to reset/drop are metres.
import {createSubstepSolver} from './attention.js?v=29';
export {supportsSubsteps} from './attention.js?v=29';
import {launchVelocities} from './launch.js?v=29';

const parked = Object.freeze({x:0, y:.85, z:0, pitch:0, yaw:0, slats:12});
const kernels = ['IndexGrains','StepGrains','IndexEdges','Message','Finish'];
const pairKernels = ['IndexNodes','Encode','Memory','Advance','Neighbours','Project'];
const assistKernels = ['Predict','Solve','Observe','Decide','Nearby','Refine'];
const assistIDs = new Set(['examm1','examm2','examm4']);
const sources = new Map();
const pipelines = new WeakMap();

export function supportsTrace(device) {
  return device.limits.maxStorageBuffersPerShaderStage >= 11 &&
    Math.min(device.limits.maxStorageBufferBindingSize,device.limits.maxBufferSize) >= 128*1024*1024;
}

// The spring banks have the same minimum binding requirements as compact TRACE.
export const supportsEarly = supportsTrace;

async function source(file) {
  if (!sources.has(file)) {
    const pending = fetch(new URL(file + '.wgsl?v=7', import.meta.url)).then(r => {
      if (!r.ok) throw Error('SIFT shader ' + file + ': HTTP ' + r.status);
      return r.text();
    });
    sources.set(file, pending);
    pending.catch(() => sources.delete(file));
  }
  return sources.get(file);
}

async function compile(device, id, fields) {
  const assisted = assistIDs.has(id);
  const neural = !assisted && (id.startsWith('examm1') || id==='examm8' || id==='examm9');
  const pairs = id==='trace' || id==='examm3';
  const graph = id==='examm8' ? 'single' : ['examm12','examm13','examm14'].includes(id) ? 'graph' : 'early';
  const files = assisted ? ['common','contact','forecast','assist',id,...(id==='examm1'?[]:['spring'])] :
    neural ? ['common',graph,id] :
    pairs ? ['common','contact','pairs',id] : ['common','contact',id];
  const code = (await Promise.all(files.map(source))).join('\n');
  const module = device.createShaderModule({label:id,code});
  if (module.getCompilationInfo) {
    const errors = (await module.getCompilationInfo()).messages.filter(m => m.type === 'error');
    if (errors.length) throw Error(id + ': ' + errors.map(m => m.lineNum + ':' + m.linePos + ' ' + m.message).join('\n'));
  }
  const entries = Array.from({length:fields+1}, (_, binding) => ({
    binding, visibility:GPUShaderStage.COMPUTE,
    buffer:binding ? {type:'storage'} : {type:'uniform',hasDynamicOffset:true,minBindingSize:144}
  }));
  const bindLayout = device.createBindGroupLayout({entries});
  const layout = device.createPipelineLayout({bindGroupLayouts:[bindLayout]});
  const names = assisted ? assistKernels : id==='examm8' ? kernels.slice(0,2) : neural ? kernels : pairs ? pairKernels : ['Predict','Solve'];
  const shader = {};
  await Promise.all([...names,'BottleKick','BottleProject'].map(async entryPoint => {
    shader[entryPoint] = await device.createComputePipelineAsync({
      label:id + ' ' + entryPoint, layout, compute:{module,entryPoint}
    });
  }));
  return {bindLayout,shader};
}

function ready(device,id,fields) {
  if (!pipelines.has(device)) pipelines.set(device,new Map());
  const cache = pipelines.get(device);
  if (!cache.has(id)) {
    const promise = compile(device,id,fields);
    cache.set(id,promise);
    promise.catch(() => cache.delete(id));
  }
  return cache.get(id);
}

function interpolate(a,b,t) {
  return {x:a.x+(b.x-a.x)*t, y:a.y+(b.y-a.y)*t, z:a.z+(b.z-a.z)*t,
          pitch:a.pitch+(b.pitch-a.pitch)*t, yaw:a.yaw+(b.yaw-a.yaw)*t, slats:b.slats};
}

function frame(data,i,p,w) {
  const cy=Math.cos(p.yaw), sy=Math.sin(p.yaw), cx=Math.cos(p.pitch), sx=Math.sin(p.pitch);
  data.set([p.x,p.y,p.z,w, cy,0,-sy,.109/(p.slats+1), sx*sy,cx,sx*cy,p.slats,
            cx*sy,-sx,cx*cy,0],i);
}

export async function createSolver(device,modelId='examm13',capacity=1850398,scale=1,{bottle=false}={}) {
  const id = modelId.toLowerCase().replace(/[-_ ]/g,'');
  if (id==='examm16' || id==='examm17' || id==='examm18' || id==='examm19' || id==='examm20') {
    if(scale!==1)throw RangeError('Game solvers use native metre coordinates');
    const {createGameSolver}=await import('./game.js?v=46');
    return createGameSolver(device,id,capacity,bottle);
  }
  if (['examm5','examm6','examm7'].includes(id)) {
    return createSubstepSolver(device,id,capacity,scale,{bottle});
  }
  const assisted=assistIDs.has(id);
  const spring=assisted && id!=='examm1';
  const slow = id==='examm8' || id==='examm9';
  const neural = slow || ['examm10','examm10dem','examm10mpm','examm11','examm12','examm13','examm14'].includes(id);
  const hz=slow ? 120 : neural ? 400 : 480;
  const velocityScale=neural ? 1000/hz : 1;
  const dualBank=['examm12','examm13','examm14'].includes(id);
  const pairs = id==='trace' || id==='examm3';
  if ((pairs || spring) && !supportsTrace(device)) throw RangeError('Contact graph requires 11 storage bindings per shader stage');
  if (!neural && !pairs && !assisted && id!=='grain') throw RangeError('Unsupported solver ' + id);
  if (!Number.isInteger(capacity) || capacity<1 || capacity>1850398) throw RangeError('Invalid grain capacity');
  if (scale!==1) throw RangeError('Native SIFT kernels require metre coordinates and original radii');
  const n=capacity, cells=neural ? 2097152 : 164*116*104;
  const sizes=[16*n,16*n,4*cells,4*n,16*n,16*n,...(neural ? [dualBank ? 32*n : 16*n,4*cells] : [4*n])];
  let pages=0;
  if (assisted) sizes.push(512); // occupancy bins and delayed scoop forecast
  if (pairs || spring) {
    const maxBank=Math.min(device.limits.maxStorageBufferBindingSize,device.limits.maxBufferSize);
    const pageSize=spring ? 128 : 96;
    const blocks=Math.min(Math.max(32,Math.ceil(1280*n/1850398)),Math.floor(maxBank/(2048*pageSize)));
    pages=2048*blocks;
    sizes[6]+=4*(2048+1); // 2048 free-list counters and one overflow counter
    if (spring) sizes.push((id==='examm4'?48:16)*n,128*pages,128*pages);
    else sizes.push(48*n,96*pages,96*pages,64*pages);
  }
  const {bindLayout,shader}=await ready(device,id,sizes.length);
  const usage=GPUBufferUsage.STORAGE | GPUBufferUsage.COPY_SRC | GPUBufferUsage.COPY_DST;
  const fields=sizes.map((size,i) => device.createBuffer({
    label:id+' field '+i, size, usage:usage|(i===0 ? GPUBufferUsage.VERTEX : 0)
  }));
  const [positions,velocities,grid,,,,state,activity]=fields;
  const stride=Math.max(256,device.limits.minUniformBufferOffsetAlignment);
  const slots=2048;
  const uniforms=device.createBuffer({label:id+' substeps',size:stride*slots,
    usage:GPUBufferUsage.UNIFORM|GPUBufferUsage.COPY_DST});
  const group=buffers=>device.createBindGroup({layout:bindLayout,entries:[
    {binding:0,resource:{buffer:uniforms,size:144}},
    ...buffers.map((buffer,i)=>({binding:i+1,resource:{buffer}}))
  ]});
  const bind=group(fields);
  const alternate=spring ? group([...fields.slice(0,9),fields[10],fields[9]]) :
    pairs ? group([...fields.slice(0,8),fields[9],fields[8],fields[10]]) : null;
  const params=new Float32Array((pairs?960:480)*stride/4), words=new Uint32Array(params.buffer);
  let count=0, phase=0, tick=0, offset=0, previous=null, command=null;

  function upload(points,at,restart,asleep,downSpeed=.08) {
    if (!(points instanceof Float32Array) || points.length%4 || !Number.isInteger(at) ||
        at<0 || at>count || at+points.length/4>n) throw RangeError('Invalid grain upload');
    const len=points.length/4;
    if (restart) {
      count=phase=tick=0;
      previous=command=null;
      if (assisted) device.queue.writeBuffer(fields[7],0,new Uint32Array(128));
    }
    if (!len) return;
    const v=restart ? new Float32Array(points.length) :
      launchVelocities(len,downSpeed,velocityScale,hz===400 ? 1 : 0);
    if (restart && !neural && asleep) {
      for (let i=3;i<v.length;i+=4) v[i]=36;
    }
    device.queue.writeBuffer(positions,16*at,points);
    device.queue.writeBuffer(velocities,16*at,v);
    const encoder=device.createCommandEncoder();
    if (neural) {
      encoder.clearBuffer(state,16*at,16*len);
      if(dualBank) encoder.clearBuffer(state,16*(n+at),16*len);
    } else {
      encoder.clearBuffer(state,4*at,4*len);
      if (pairs || spring) {
        for (let slot=0;slot<(id==='examm2'?1:3);slot++)
          encoder.clearBuffer(fields[spring?8:7],16*(slot*n+at),16*len);
        if (restart) encoder.clearBuffer(state,4*(n+2048),4);
      }
      // Replacing a drop can remove a support anywhere in the scene.
      if (at<count) device.queue.writeBuffer(state,0,new Uint32Array(count).fill(1));
    }
    device.queue.submit([encoder.finish()]);
    count=Math.max(count,at+len);
  }

  function step(encoder,pose,steps) {
    if (!Number.isInteger(steps) || steps<0 || steps>480) throw RangeError('Expected 0..480 nominal ticks');
    const ax=bottle ? (pose?.ax??0) : 0, az=bottle ? (pose?.az??0) : 0;
    if (!Number.isFinite(ax+az)) throw RangeError('Invalid bottle acceleration');
    const goal=pose && !bottle ? {x:pose.x,y:pose.y,z:pose.z,pitch:pose.pitch??0,yaw:pose.yaw??0,slats:pose.slats??12} : parked;
    if (!Number.isFinite(goal.x+goal.y+goal.z+goal.pitch+goal.yaw+goal.slats) || goal.slats<1)
      throw RangeError('Invalid scoop pose');
    if (!previous || goal.y>.45 || previous.y>.45) previous=command=goal;
    const start=phase;
    const samples=slow ? Math.floor((start+steps)/4) : neural ? Math.floor((start+5*steps)/6) : steps;
    if (slow) phase=(start+steps)%4;
    else if (neural) phase=(start+5*steps)%6;
    // The bottle dispenser uses elapsed samples even before the first drop.
    if (!count || !samples) { if(!slow) command=goal; return bottle ? samples : 0; }

    // A unique 256-byte slot per sample prevents a later writeBuffer from
    // overwriting substep constants in the same pending command submission.
    if (offset+samples*(pairs?2:1)>slots) offset=0;
    let records=0;
    for (let k=0;k<samples;k++) {
      const t=slow ? (k+1)/samples : neural ? (6*(k+1)-start)/(5*steps) : (k+1)/steps;
      const a=previous,b=interpolate(command,goal,t);
      const moving=a.x!==b.x || a.y!==b.y || a.z!==b.z ||
                   a.pitch!==b.pitch || a.yaw!==b.yaw || a.slats!==b.slats;
      const low=p=>p.y-.067*Math.abs(Math.sin(p.pitch))-.003;
      const split=pairs && moving && Math.min(low(a),low(b))<.060;
      const mid=split ? interpolate(a,b,.5) : b;
      for(let stage=0;stage<=(split?1:0);stage++) {
        const i=records++*stride/4;
        frame(params,i,stage?b:mid,neural ? 0 : split ? 1/960 : 1/480);
        frame(params,i+16,stage?mid:a,moving ? 1 : 0);
        if (bottle) {
          // The scoop is absent. Reuse the unused axis metadata for glass
          // mode and the acceleration integrated over one native sample.
          params[i+15]=-velocityScale;
          params[i+23]=ax*velocityScale/hz;
          params[i+27]=az*velocityScale/hz;
        }
        words[i+32]=count;
        words[i+33]=tick;
        words[i+34]=n;
        words[i+35]=split ? stage+1 : 0;
      }
      tick++;
      previous=b;
    }
    command=goal;
    device.queue.writeBuffer(uniforms,offset*stride,params,0,records*stride/4);
    const groups256=Math.ceil(count/256),groups128=Math.ceil(count/128);
    function pair(slot,first,second,group=bind) {
      encoder.clearBuffer(grid);
      const pass=encoder.beginComputePass();
      pass.setBindGroup(0,group,[slot*stride]);
      pass.setPipeline(first);
      pass.dispatchWorkgroups(spring && first===shader.Predict ? Math.max(8,groups256) : groups256);
      pass.setPipeline(second);
      pass.dispatchWorkgroups(groups128);
      pass.end();
    }
    function vessel(pipeline) {
      const pass=encoder.beginComputePass();
      pass.setBindGroup(0,bind,[offset*stride]);
      pass.setPipeline(pipeline);
      pass.dispatchWorkgroups(groups256);
      pass.end();
    }
    for (let k=0;k<records;k++,offset++) {
      if (bottle && (ax!==0 || az!==0)) vessel(shader.BottleKick);
      if (neural) {
        encoder.clearBuffer(activity);
        pair(offset,shader.IndexGrains,shader.StepGrains);
        if (id!=='examm8') {
          pair(offset,shader.IndexEdges,shader.Message);
          if (id==='examm9') pair(offset,shader.IndexEdges,shader.Message);
          pair(offset,shader.IndexEdges,shader.Finish);
        }
      } else if (pairs) {
        const i=k*stride/4;
        const group=words[i+33]%2 ? alternate : bind;
        if (words[i+35]!==2) {
          encoder.clearBuffer(grid);
          const pass=encoder.beginComputePass();
          pass.setBindGroup(0,group,[offset*stride]);
          for(const name of ['IndexNodes','Encode','Memory','Advance']) {
            pass.setPipeline(shader[name]);
            pass.dispatchWorkgroups(name==='IndexNodes' ? Math.max(8,groups256) : groups128);
          }
          pass.end();
        }
        pair(offset,shader.Neighbours,shader.Project,group);
      } else if (assisted) {
        const i=k*stride/4, sample=words[i+33]+1;
        const group=spring && sample%2===0 ? alternate : bind;
        pair(offset,shader.Predict,shader.Solve,group);
        if (!bottle) {
          const scooping=params[i+1]<.45;
          if (scooping && sample%2===0) pair(offset,shader.Nearby,shader.Refine,group);
          if (sample%8===0) {
            const pass=encoder.beginComputePass();
            pass.setBindGroup(0,group,[offset*stride]);
            if (scooping) {
              pass.setPipeline(shader.Observe);
              pass.dispatchWorkgroups(groups256);
            }
            pass.setPipeline(shader.Decide);
            pass.dispatchWorkgroups(1);
            pass.end();
          }
        }
      } else {
        pair(offset,shader.Predict,shader.Solve);
      }
      if (bottle) vessel(shader.BottleProject);
    }
    return samples;
  }

  return {positions,velocities,capacity,modelId:id,hz,velocityScale,pages,bottle,get count(){return count;},
    get samples(){return tick;},
    reset(points=new Float32Array(),asleep=true){upload(points,0,true,asleep);},
    drop(points,at=count,downSpeed=.08){upload(points,at,false,false,downSpeed);},
    step,
    destroy(){uniforms.destroy();for(const b of fields)b.destroy();}
  };
}
