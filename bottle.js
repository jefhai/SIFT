import {buf, clamp, smooth} from './render.js';

export const palette = [
  '#fffaf1','#211e2c','#fa5149','#ff922d','#ffda45',
  '#19bb83','#27c5ed','#345ce3','#9156de','#f15399'
];

function pigment(hex) {
  const rgb = Number.parseInt(hex.slice(1),16);
  return (0xff000000 | ((rgb&255)<<16) | (rgb&0xff00) | (rgb>>>16)) >>> 0;
}
const colors=palette.map(pigment);
const outlet=.277, gravity=9.81;
// The browser advances up to nine nominal ticks, rounded to a native
// sample. Bound any longer catch-up so the upload stays inside the neck.
const pourWindow=12/480;

// Two grades of litter, with radii in metres. Match the mean cubed radius
// times capacity across budgets (~1.79 L of solid grains). The largest
// grain stays inside the solver's 1.533 mm contact search margin.
const bottleProfiles={
  300000:  {capacity:135168,fines:.125,low:.0009, fineMax:.0011, coarseMin:.00150, high:.00153, supply:.00146},
  600000:  {capacity:180224,fines:.25, low:.0009, fineMax:.0011, coarseMin:.001369,high:.00146, supply:.001335},
  1850398: {capacity:524288,fines:.50, low:.00081,fineMax:.00087,coarseMin:.00097, high:.001055,supply:.00094}
};
function grainRadius(profile,u) {
  const {fines,low,fineMax,coarseMin,high}=profile;
  return u<fines ? low+(fineMax-low)*u/fines :
    coarseMin+(high-coarseMin)*(u-fines)/(1-fines);
}
function profileFor(limit) {
  const profile=bottleProfiles[limit===true?600000:limit===false?1850398:limit];
  if (!profile) throw RangeError('Unknown bottle grain limit');
  return profile;
}
export function bottleCapacity(limit) {
  return profileFor(limit).capacity;
}

function generator(seed) {
  return () => {
    seed ^= seed<<13; seed ^= seed>>>17; seed ^= seed<<5;
    return (seed>>>0)/4294967296;
  };
}

// Only the visible surface and top of the upper reservoir need rendering.
// This is a supply indicator. The solver owns every grain after dispensing.
function reservoir(profile) {
  const points=[], random=generator(0x58221), radius=profile.supply;
  const step=radius*1.39, limit=Math.ceil(.051/step);
  for (let j=-limit;j<=limit;j++) {
    const elevation=j*step;
    if (elevation<-.048 || elevation>.033) continue;
    for (let k=-limit;k<=limit;k++)
    for (let i=-limit+((j+k+limit)&1);i<=limit;i+=2) {
      const x=i*step, z=k*step;
      const r2=x*x+z*z+elevation*elevation;
      const surface=.026-.046*x+.0015*Math.cos(76*z);
      if (elevation>surface || r2>.051**2) continue;
      if (elevation<surface-3.8*radius && elevation>-.044 && r2<(.051-3.6*radius)**2) continue;
      points.push(x+step*.17*(random()-.5),.36+elevation+step*.17*(random()-.5),
        z+step*.17*(random()-.5),grainRadius(profile,random()));
    }
  }
  // Fill the visible stem down to the upper collar. The live stream starts
  // under the lower collar, with no shared volume even at full squeeze.
  for (let j=0;j*step<.028;j++) {
    const y=.286+j*step, width=.0097+.004*smooth((.3-y)/.012);
    const n=Math.floor(width/step);
    for (let i=-n;i<=n;i++)
    for (let k=-n;k<=n;k++) {
      if (((j+i+k)&1) || (i*i+k*k)*step*step>width*width) continue;
      points.push(i*step,y,k*step,grainRadius(profile,random()));
    }
  }
  return new Float32Array(points);
}

// Keep the original metering density in the 22 mm stem. Fan the lanes
// slightly apart in the wider lower collar, then shuffle the firing order.
function inlet(spacing,pitch) {
  const sites=[];
  const n=Math.ceil(.011/spacing)+1;
  for (let j=-n;j<=n;j++)
  for (let i=-n;i<=n;i++) {
    const x=spacing*(i+.5*(j&1)), z=spacing*j*Math.sqrt(.75);
    if (x*x+z*z<=.011**2) sites.push([x*pitch/spacing,z*pitch/spacing]);
  }
  const random=generator(0x5761c2);
  for (let i=sites.length-1;i>0;i--) {
    const j=Math.floor(random()*(i+1));
    [sites[i],sites[j]]=[sites[j],sites[i]];
  }
  return sites;
}

export class Bottle {
  constructor(device,solver,limit=1850398) {
    const profile=profileFor(limit);
    this.device=device;
    this.solver=solver;
    this.capacity=solver.capacity ?? profile.capacity;
    this.ready=Promise.resolve();
    this.notice='';
    this.color=2;
    this.held=false;
    this.strength=0;
    this.shaking=1;
    this.offset=0;
    this.lane=this.angle=this.next=0;
    this.random=generator(0xf2874d21);
    this.profile=profile;
    const spacing=2*profile.high+.0001, pitch=2*profile.high+.0009;
    const feed=solver.hz===120 ? .1656 : solver.hz===400 ? .312 : .46;
    this.sites=inlet(spacing,pitch);
    this.interval=spacing/(feed*this.sites.length);
    this.speed=feed*pitch/spacing;
    this.supply=reservoir(profile);
    this.deformed=new Float32Array(this.supply.length);
    this.factors=new Float32Array(this.supply.length/4);
    for (let i=0;i<this.factors.length;i++)
      this.factors[i]=smooth((this.supply[i*4+1]-.308)/.040);
    this.tint=new Uint32Array(this.factors.length);
    this.bulb=buf(device,this.supply);
    this.fill=buf(device,this.tint.byteLength);
    this.pigments=buf(device,4*this.capacity);
    this.lastStrength=0;
    this.lastColor=-1;
    this.packet=new Float32Array(4*(1+Math.ceil(pourWindow/this.interval)));
    this.paint=new Uint32Array(this.packet.length/4);
    this.speeds=new Float32Array(this.paint.length);
    this.updateBulb();
  }
  get count() { return this.solver.count; }
  squeeze(on) {
    this.held=!!on && this.count<this.capacity;
  }
  shake() { this.shaking=0; }

  updateBulb() {
    if (this.color!==this.lastColor) {
      this.tint.fill(colors[this.color]);
      this.device.queue.writeBuffer(this.fill,0,this.tint);
      this.lastColor=this.color;
    }
    if (this.strength===this.lastStrength) return;
    const a=this.supply, b=this.deformed;
    for (let j=0;j<this.factors.length;j++) {
      // Same pivot, falloff and deformation as renderer.wgsl::bottle.
      const f=this.strength*this.factors[j], i=j*4;
      b[i]=a[i]*(1-.226*f);
      b[i+1]=.312+(a[i+1]-.312)*(1-.112*f);
      b[i+2]=a[i+2]*(1+.085*f);
      b[i+3]=a[i+3]*(1-.04*f);
    }
    this.device.queue.writeBuffer(this.bulb,0,b);
    this.lastStrength=this.strength;
  }
  dispense(seconds) {
    const remaining=this.capacity-this.count;
    if (!this.held || !remaining || !seconds) return;
    // Each grain crosses the nozzle at its own time within this frame.
    // Initialize its position AND speed at the end of the frame so a batch
    // cannot separate into sheets as the grains accelerate down the bottle.
    seconds=Math.min(seconds,pourWindow);
    let n=0;
    while (this.next<seconds && n<remaining) {
      const age=seconds-this.next, j=4*n;
      const [x,z]=this.sites[this.lane];
      const c=Math.cos(this.angle), s=Math.sin(this.angle);
      this.packet[j]=c*x-s*z+.00014*(this.random()-.5);
      // Small, bounded variation keeps successive grains in a lane from
      // tracing an identical pattern without crowding the outlet.
      const speed=this.speed+.024*(this.random()-.5);
      this.packet[j+1]=outlet-age*(speed+.5*gravity*age);
      this.packet[j+2]=s*x+c*z+.00014*(this.random()-.5);
      this.packet[j+3]=grainRadius(this.profile,this.random());
      this.speeds[n++]=speed+gravity*age;
      this.lane=(this.lane+1)%this.sites.length;
      this.angle+=.006/this.sites.length;
      this.next+=this.interval;
    }
    this.next-=seconds;
    if (!n) return;
    const first=this.count;
    this.paint.fill(colors[this.color],0,n);
    this.solver.drop(this.packet.subarray(0,4*n),first,this.speeds.subarray(0,n));
    this.device.queue.writeBuffer(this.pigments,first*4,this.paint,0,n);
    if (this.count>=this.capacity) {
      this.held=false;
      this.notice='Bottle full';
    }
  }
  step(encoder,dt,ticks) {
    const target=this.held?1:0;
    this.strength+=(target-this.strength)*(1-Math.exp(-17*dt));
    if (Math.abs(target-this.strength)<.001) this.strength=target;
    this.updateBulb();
    if (!ticks) return;
    const seconds=ticks/480;
    // Three cycles with zero velocity and acceleration at both endpoints.
    // The camera sees x(t). Grains in bottle coordinates receive -x''(t).
    let ax=0;
    if (this.shaking<1) {
      const t=Math.min(1,this.shaking+seconds*.5);
      const k=2*Math.PI, w=3*k, amplitude=1.25/(w*w);
      const e=(1-Math.cos(k*t))*.5, de=k*.5*Math.sin(k*t), dde=k*k*.5*Math.cos(k*t);
      ax=amplitude*((w*w*e-dde)*Math.sin(w*t)-2*w*de*Math.cos(w*t));
      this.shaking=Math.min(1,this.shaking+seconds);
      this.offset=amplitude*Math.sin(w*this.shaking)*Math.sin(Math.PI*this.shaking)**2;
      if (this.shaking===1) this.offset=0;
    }
    // The solver records the old count. Only append after recording those
    // steps, so new grains never advance twice or spawn on a zero-sample tick.
    const samples=this.solver.step(encoder,{ax,az:0},ticks);
    this.dispense(samples/this.solver.hz);
  }
  draw(renderer) {
    this.updateBulb();
    const offset=[this.offset,0,0];
    if (this.count) renderer.grain(this.solver.positions,this.count,this.pigments,offset,1,true);
    renderer.grain(this.bulb,this.factors.length,this.fill,offset);
    renderer.glass(palette[this.color],this.strength,this.offset);
  }
  destroy() {
    this.bulb.destroy();
    this.fill.destroy();
    this.pigments.destroy();
  }
}
