// Separate moving boundary from Approaches/Impact/Sphere.hlsl. All browser
// models use the external archived adapter. This deliberately leaves solver
// histories, weights, and body-free kernels untouched. In particular it is not
// the specialised learned sphere query from the EXAMM-13/14 desktop variants.
const shader = `
struct Body {
  position:vec4f,
  velocity:vec4f,
  reaction:array<atomic<i32>,3>,
}
struct Params {
  count:u32,
  scale:f32,
  limit:f32,
  flag:f32,
}
struct State { p:vec3f, v:vec3f }
@group(0) @binding(0) var<storage,read_write> grains:array<vec4f>;
@group(0) @binding(1) var<storage,read_write> motion:array<vec4f>;
@group(0) @binding(2) var<storage,read_write> ball:Body;
@group(0) @binding(3) var<uniform> params:Params;
const dt = 1.0/480.0;
const quantum = 10000000.0;
const corner = vec2f(.218,.143);

fn band(a:State, radius:f32, lo:vec2f, hi:vec2f) -> State {
  let delta = a.p.xz-clamp(a.p.xz,-corner,corner);
  let l = length(delta);
  if (l<1e-7) { return a; }
  let q = vec2f(l-.032,a.p.y);
  let off = q-clamp(q,lo,hi);
  let d = length(off);
  if (d>=radius || d<1e-7) { return a; }
  let n = vec3f(delta.x/l*off.x,off.y,delta.y/l*off.x)/d;
  return State(a.p+n*(radius-d),a.v-1.24*min(0.0,dot(a.v,n))*n);
}

@compute @workgroup_size(1)
fn begin() {
  for (var i=0; i<3; i++) { atomicStore(&ball.reaction[i],0); }
  var r = ball.position.w;
  if (r<=0) { return; }
  let dv = vec3f(0,9.80665*dt,0);
  var a = State(ball.position.xyz+dt*(ball.velocity.xyz-.5*dv),ball.velocity.xyz-dv);
  a = band(a,r,vec2f(0),vec2f(.004,.111));
  a = band(a,r,vec2f(.001,.106),vec2f(.015,.116));
  let arc = a.p.xz-clamp(a.p.xz,-corner,corner);
  let floorY = select(-.011,0.0,length(arc)<.032);
  if (a.p.y<floorY+r) {
    a.p.y = floorY+r;
    a.v.y = max(a.v.y,-.18*a.v.y);
    a.v.x *= .987;
    a.v.z *= .987;
  }
  if (length(a.p.xz)>1.4 || a.p.y>1.5) { r=0; }
  ball.position = vec4f(a.p,r);
  ball.velocity = vec4f(a.v,0);
}

@compute @workgroup_size(256)
fn couple(@builtin(global_invocation_id) gid:vec3u) {
  let i = gid.x;
  let sphere = ball.position;
  if (i>=params.count || sphere.w<=0) { return; }
  let g = grains[i];
  let d = g.xyz-sphere.xyz;
  let reach = sphere.w+g.w;
  let sq = dot(d,d);
  if (sq>=reach*reach) { return; }
  let l = sqrt(max(sq,1e-20));
  let n = select(vec3f(0,1,0),d/l,sq>1e-18);
  let original = motion[i].xyz/params.scale;
  let relative = original-ball.velocity.xyz;
  let approach = max(0.0,-dot(relative,n));
  let tangent = relative-n*dot(relative,n);
  let dv = 1.08*approach*n-tangent*min(1.0,.32*approach/max(length(tangent),1e-6));
  var q = sphere.xyz+reach*n;
  var v = original+dv;
  if (q.y<g.w) {
    let dy = g.w-sphere.y;
    let ring = sqrt(max(0.0,reach*reach-dy*dy));
    let radial = length(d.xz);
    let dir = select(vec2f(1,0),d.xz/max(radial,1e-9),radial>1e-9);
    q = vec3f(sphere.x+ring*dir.x,g.w,sphere.z+ring*dir.y);
    v.y = max(v.y,0.0);
  }
  let rim = q.xz-clamp(q.xz,-corner,corner);
  let rimLength = length(rim);
  if (rimLength>.032-g.w) {
    let side = vec3f(rim.x,0,rim.y)/rimLength;
    q -= side*(rimLength-(.032-g.w));
    v -= side*max(0.0,dot(v,side));
  }
  v *= min(1.0,params.limit/max(length(v),1e-6));
  grains[i] = vec4f(q,g.w);
  motion[i] = vec4f(v*params.scale,params.flag);
  let reaction = dv+n*min(1.0,.25*(reach-l)/dt);
  let ratio = g.w/sphere.w;
  let delta = vec3i(round(-reaction*((1600.0/850.0)*ratio*ratio*ratio)*quantum));
  for (var k=0; k<3; k++) { atomicAdd(&ball.reaction[k],delta[k]); }
}

@compute @workgroup_size(1)
fn finish() {
  for (var i=0; i<3; i++) {
    ball.velocity[i] += f32(atomicLoad(&ball.reaction[i]))/quantum;
  }
}
`;

export class Impact {
  constructor(device, solver) {
    this.device = device;
    this.solver = solver;
    this.ball = device.createBuffer({label:'Impact state',size:48,
      usage:GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_SRC|GPUBufferUsage.COPY_DST});
    this.params = device.createBuffer({label:'Impact units',size:16,
      usage:GPUBufferUsage.UNIFORM|GPUBufferUsage.COPY_DST});
    this.staging = device.createBuffer({label:'Impact pose',size:32,
      usage:GPUBufferUsage.MAP_READ|GPUBufferUsage.COPY_DST});
    const module = device.createShaderModule({label:'SIFT rigid sphere',code:shader});
    const layout = device.createBindGroupLayout({entries:[0,1,2,3].map(binding=>({
      binding,visibility:GPUShaderStage.COMPUTE,buffer:{type:binding===3?'uniform':'storage'}
    }))});
    const pipelineLayout = device.createPipelineLayout({bindGroupLayouts:[layout]});
    this.kernels = ['begin','couple','finish'].map(entryPoint=>device.createComputePipeline({
      label:'Impact '+entryPoint,layout:pipelineLayout,compute:{module,entryPoint}
    }));
    this.bind = device.createBindGroup({layout,entries:[
      solver.positions,solver.velocities,this.ball,this.params
    ].map((buffer,binding)=>({binding,resource:{buffer}}))});
    this.current = this.pending = null;
    this.reading = this.disposed = false;
    this.count = -1;
  }
  step(encoder,sphere,steps) {
    const solver = this.solver;
    if (!sphere || !sphere.radius) {
      this.current = null;
      return solver.step(encoder,null,steps);
    }
    if (this.current!==sphere) {
      this.current = sphere;
      this.device.queue.writeBuffer(this.ball,0,new Float32Array([
        sphere.x,sphere.y,sphere.z,sphere.radius,...sphere.velocity,0
      ]));
    }
    if (this.count!==solver.count) {
      this.count = solver.count;
      const scale = solver.velocityScale ?? (solver.modelId.startsWith('examm1') ? 2.5 : 1);
      const values = new Float32Array(scale>3 ? [0,scale,.20,0] :
        scale>1 ? [0,scale,.44,1] : [0,1,.68,0]);
      new Uint32Array(values.buffer)[0] = this.count;
      this.device.queue.writeBuffer(this.params,0,values);
    }
    let samples = 0;
    for (let n=0; n<steps; n++) {
      // Use the solver's own phase when 480 nominal ticks yield 400 samples.
      samples += solver.step(encoder,null,1);
      const pass = encoder.beginComputePass();
      pass.setBindGroup(0,this.bind);
      for (let k=0; k<3; k++) {
        pass.setPipeline(this.kernels[k]);
        pass.dispatchWorkgroups(k===1 ? Math.ceil(this.count/256) : 1);
      }
      pass.end();
    }
    if (steps && !this.reading && !this.pending) {
      encoder.copyBufferToBuffer(this.ball,0,this.staging,0,32);
      this.pending = sphere;
    }
    return samples;
  }
  // Invoke after submitting the encoder. Skip copies while a map is in
  // flight. Each newly released sphere gets its own object identity.
  async readback() {
    const target = this.pending;
    if (!target || this.disposed) return;
    this.pending = null;
    this.reading = true;
    try {
      await this.staging.mapAsync(GPUMapMode.READ);
      if (!this.disposed && target===this.current) {
        const state = new Float32Array(this.staging.getMappedRange());
        target.x=state[0]; target.y=state[1]; target.z=state[2]; target.radius=state[3];
        for (let i=0; i<3; i++) target.velocity[i]=state[4+i];
      }
    } catch (error) {
      if (!this.disposed) throw error;
    } finally {
      if (!this.disposed && this.staging.mapState==='mapped') this.staging.unmap();
      this.reading = false;
    }
  }
  destroy() {
    this.disposed = true;
    this.staging.destroy();
    this.ball.destroy();
    this.params.destroy();
  }
}
