import {bin as trash,dish as tray} from './patrol-layout.js?v=14';
// GPU survey, authoritative basket transfer and the off-tray pour.
// Nominal settled surface (metres), carried layer, and guided scoop poses
// [base height in metres, pitch in radians]. Keep the lip above the tray.
const beds = {
  300000:  {height:.00835, pad:.0020, dip:[.0064,.032], slide:[.0054,.0155]},
  600000:  {height:.0165,  pad:.0036, dip:[.011,.064],  slide:[.0092,.031]},
  1850398: {height:.05,    pad:.011,  dip:[.033,.19],   slide:[.028,.092]}
};
export function bedProfile(limit) {
  const profile=beds[limit];
  if (!profile) throw RangeError('Invalid bed grain count');
  return profile;
}

const cells = 7000, reportBytes = 4*(cells+3);
const cache = new WeakMap();

async function compile(device) {
  const response = await fetch(new URL('./cleanup.wgsl?v=41', import.meta.url));
  if (!response.ok) throw Error('Cleanup shader HTTP ' + response.status);
  const module = device.createShaderModule({label:'Cleanup',code:await response.text()});
  if (module.getCompilationInfo) {
    const {messages} = await module.getCompilationInfo();
    const errors = messages.filter(m => m.type === 'error');
    if (errors.length) throw Error(errors.map(m => m.lineNum + ': ' + m.message).join('\n'));
  }
  const result = {};
  await Promise.all(['Survey','Resolve','Extract','Pour','Toss'].map(async entryPoint => {
    result[entryPoint] = await device.createComputePipelineAsync({
      label:'Cleanup ' + entryPoint,layout:'auto',compute:{module,entryPoint}
    });
  }));
  return result;
}

function bind(device,pipeline,fields) {
  const entries = [];
  fields.forEach((buffer,binding) => {
    if (buffer) entries.push({binding,resource:{buffer}});
  });
  return device.createBindGroup({layout:pipeline.getBindGroupLayout(0),entries});
}

function dispatch(encoder,pipeline,group,count,threads=256) {
  if (!count) return;
  const pass = encoder.beginComputePass();
  pass.setPipeline(pipeline);
  pass.setBindGroup(0,group);
  pass.dispatchWorkgroups(Math.ceil(count/threads));
  pass.end();
}

function setPose(device,buffer,p,count,landing=[0,0,0],dish=false,time=0) {
  const cy=Math.cos(p.yaw??0), sy=Math.sin(p.yaw??0);
  const cx=Math.cos(p.pitch??0), sx=Math.sin(p.pitch??0);
  const target=dish?tray:trash;
  const data = new Float32Array([
    p.x,p.y,p.z,time, cy,0,-sy,dish?1:0, sx*sy,cx,sx*cy,target[0],
    cx*sy,-sx,cx*cy,target[2], landing[0],landing[1],landing[2],0
  ]);
  new Uint32Array(data.buffer)[19] = count;
  device.queue.writeBuffer(buffer,0,data);
}

function grams(data,index) {
  return (data[index]+4294967296*data[index+1])*1e-9;
}

export class Bed {
  constructor(device,solver,height=.05) {
    this.device = device;
    this.solver = solver;
    this.basketGrams = this.basketCount = 0;
    this.hasSurface = this.dead = this.extracting = false;
    this.heights = new Float32Array(cells).fill(height);
    this.spills = [];
    this.cargo = null;
    this.revision = 0;
    this.resources = new Set();
    this.retired = [];
    if (!cache.has(device)) {
      const pending = compile(device);
      cache.set(device,pending);
      pending.catch(() => cache.delete(device));
    }
    this.ready = cache.get(device).then(pipelines => {
      if (this.dead) return;
      this.gpu = pipelines;
      const {STORAGE,COPY_SRC,COPY_DST,MAP_READ,UNIFORM} = GPUBufferUsage;
      this.surveyParams = this.buffer('Survey pose',80,UNIFORM|COPY_DST);
      this.extractParams = this.buffer('Extraction pose',80,UNIFORM|COPY_DST);
      this.tossParams = this.buffer('Pedal time',80,UNIFORM|COPY_DST);
      this.pourParams = this.buffer('Carried pose',80,UNIFORM|COPY_DST);
      this.cells = this.buffer('Height bins',cells*22*4,STORAGE|COPY_DST);
      this.report = this.buffer('Surface and basket',reportBytes,STORAGE|COPY_DST|COPY_SRC);
      this.readback = this.buffer('Survey readback',reportBytes,MAP_READ|COPY_DST);
      this.survey = bind(device,pipelines.Survey,[this.surveyParams,solver.positions,null,this.cells,this.report]);
      this.resolve = bind(device,pipelines.Resolve,[null,null,null,this.cells,this.report]);
    });
  }

  buffer(label,size,usage) {
    const b = this.device.createBuffer({label,size,usage});
    this.resources.add(b);
    return b;
  }

  release(b) {
    if (this.resources.delete(b)) b.destroy();
  }

  surface(x,z) {
    const a = Math.min(98,Math.max(1,Math.floor(200*(x+.25))));
    const b = Math.min(68,Math.max(1,Math.floor(200*(z+.175))));
    let sum=0, lo=1, hi=0;
    for (let k=-100;k<=100;k+=100) for (let j=-1;j<=1;j++) {
      const h = this.heights[a+100*b+k+j];
      sum += h;
      lo = Math.min(lo,h);
      hi = Math.max(hi,h);
    }
    return (sum-lo-hi)/7;
  }

  // Record after solver.step. Only one readback may be outstanding.
  sample(encoder,pose) {
    if (this.failure) throw this.failure;
    if (this.dead || !this.gpu || this.pending || this.extracting) return false;
    const n = this.solver.count;
    setPose(this.device,this.surveyParams,pose,n);
    encoder.clearBuffer(this.cells);
    encoder.clearBuffer(this.report);
    dispatch(encoder,this.gpu.Survey,this.survey,n);
    dispatch(encoder,this.gpu.Resolve,this.resolve,cells,128);
    encoder.copyBufferToBuffer(this.report,0,this.readback,0,reportBytes);
    this.pending = {revision:this.revision};
    return true;
  }

  // Call immediately after queue.submit, even on frames without a new sample.
  // No animation frame waits for mapping. A stale pre-transfer survey is ignored.
  afterSubmit() {
    for (const b of this.retired) this.release(b);
    this.retired.length = 0;
    const job = this.pending;
    if (this.dead || !job) return;
    if (!job.mapping) {
      job.mapping = this.readback.mapAsync(GPUMapMode.READ).then(() => {
        if (this.dead) return;
        try {
          if (job.revision !== this.revision) return;
          const data = new Uint32Array(this.readback.getMappedRange());
          for (let i=0;i<cells;i++) {
            const y = data[i]*1e-6;
            this.heights[i] = this.hasSurface ? this.heights[i]*.62+y*.38 : y;
          }
          this.basketGrams = grams(data,cells);
          this.basketCount = data[cells+2];
          this.hasSurface = true;
        } finally {
          this.readback.unmap();
        }
      }).catch(error => {
        if (!this.dead) this.failure = error;
      }).finally(() => { this.pending = null; });
    }
    return job.mapping;
  }

  // The survey is advisory. Recheck every live particle at the exact transfer
  // pose. A full-size transient output avoids truncating an unexpectedly heavy
  // load. Only 12 bytes return to the CPU, then GPU copies keep the occupied part.
  async extract(pose) {
    await this.ready;
    if (this.dead) throw Error('Cleanup bed is closed');
    if (this.extracting || this.cargo) throw Error('Basket already occupied');
    const n = this.solver.count;
    const result = {count:0,grams:0};
    if (!n) return result;
    const {STORAGE,COPY_SRC,COPY_DST,MAP_READ,VERTEX} = GPUBufferUsage;
    const device = this.device;
    const scratch = this.buffer('Basket candidates',16*n,STORAGE|COPY_SRC);
    const read = this.buffer('Transfer readback',12,MAP_READ|COPY_DST);
    this.extracting = true;
    this.revision++;
    try {
      setPose(device,this.extractParams,pose,n);
      const group = bind(device,this.gpu.Extract,[
        this.extractParams,this.solver.positions,this.solver.velocities,null,this.report,scratch
      ]);
      const encoder = device.createCommandEncoder();
      encoder.clearBuffer(this.report);
      dispatch(encoder,this.gpu.Extract,group,n);
      encoder.copyBufferToBuffer(this.report,4*cells,read,0,12);
      device.queue.submit([encoder.finish()]);
      await read.mapAsync(GPUMapMode.READ);
      if (this.dead) return result;
      const data = new Uint32Array(read.getMappedRange());
      result.count = this.basketCount = data[2];
      result.grams = this.basketGrams = grams(data,0);
      read.unmap();
      if (result.count) {
        const size = 16*result.count;
        const local = this.buffer('Basket local grains',size,STORAGE|COPY_DST);
        const positions = this.buffer('Transferred grains',size,STORAGE|COPY_SRC|VERTEX);
        const pour = bind(device,this.gpu.Pour,[this.pourParams,local,null,null,null,positions]);
        this.cargo = {local,pour,positions,count:result.count};
        const copy = device.createCommandEncoder();
        copy.copyBufferToBuffer(scratch,0,local,0,size);
        this.move(copy,pose,[0,0,0],false,0);
        device.queue.submit([copy.finish()]);
      }
      return result;
    } catch (error) {
      if (this.dead) return result;
      throw error;
    } finally {
      this.extracting = false;
      this.release(scratch);
      this.release(read);
    }
  }

  move(encoder,pose,landing,dish,timePour) {
    if (!this.cargo || this.dead) return;
    const {count,pour} = this.cargo;
    setPose(this.device,this.pourParams,pose,count,landing,dish,timePour);
    dispatch(encoder,this.gpu.Pour,pour,count);
  }

  toss(encoder,time) {
    if(time<0){this.air=null;return;}
    this.device.queue.writeBuffer(this.tossParams,0,new Float32Array([0,0,0,time]));
    this.air=this.spills.map(batch=>{
      if(!batch.launch)return batch;
      dispatch(encoder,this.gpu.Toss,batch.launch,batch.count);
      return {positions:batch.airborne,count:batch.count};
    });
  }

  deposit(dish) {
    if (this.cargo) {
      const {positions,count,local} = this.cargo;
      if(dish){
        this.spills.push({positions,count});
        this.retired.push(local);
      }else{
        // Reuse the basket's retired local buffer for the airborne copy.
        const launch=bind(this.device,this.gpu.Toss,[this.tossParams,positions,null,null,null,local]);
        this.spills.push({positions,count,launch,airborne:local});
      }
      this.cargo = null;
    }
    this.basketCount = this.basketGrams = 0;
  }

  buffers() {
    const batches=this.air||this.spills;
    if (!this.cargo) return batches;
    const {positions,count} = this.cargo;
    return [...batches,{positions,count}];
  }

  destroy() {
    this.dead = true;
    for (const b of this.resources) b.destroy();
    this.resources.clear();
    this.spills.length = this.retired.length = 0;
    this.cargo = null;
  }
}
