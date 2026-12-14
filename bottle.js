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

// Keep the volume of dispensed grains nearly constant across budgets. The
// lightest preset uses 3/4 of the 600k count with 4/3 of its mean grain
// volume. Its upper radius stays inside the 1.533 mm contact search margin.
const bottleProfiles={
  300000:  {capacity:135168,low:.00148,high:.00153,supply:.00153},
  600000:  {capacity:180224,low:.00127,high:.00146,supply:.00143},
  1850398: {capacity:524288,low:.00087,high:.001055,supply:.00103}
};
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
function reservoir(radius) {
  const points=[], random=generator(0x58221);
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
        z+step*.17*(random()-.5),radius*(.91+.2*random()));
    }
  }
  for (let j=0;j*step<.021;j++)
  for (let i=-8;i<=8;i++)
  for (let k=-8;k<=8;k++) {
    if (((j+i+k)&1) || (i*i+k*k)*step*step>.0097**2) continue;
    points.push(i*step,.293+j*step,k*step,radius);
  }
  return new Float32Array(points);
}

// Each packet spans the 22 mm inlet. Rotate the hexagonal layout between
// layers so the stream does not form permanent vertical columns.
function inlet(spacing) {
  const sites=[];
  const n=Math.ceil(.011/spacing)+1;
  for (let j=-n;j<=n;j++)
  for (let i=-n;i<=n;i++) {
    const x=spacing*(i+.5*(j&1)), z=spacing*j*Math.sqrt(.75);
    if (x*x+z*z<=.011**2) sites.push([x,z]);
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
    this.layer=this.next=0;
    this.random=generator(0xf2874d21);
    this.low=profile.low;
    this.high=profile.high;
    this.spacing=2*this.high+.0001;
    this.sites=inlet(this.spacing);
    this.speed=solver.hz===120 ? .18 : solver.hz===400 ? .4 : .5;
    this.rate=this.speed*(solver.hz===400?.78:.92);
    this.supply=reservoir(profile.supply);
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
    this.packet=new Float32Array(this.sites.length*4*12);
    this.paint=new Uint32Array(this.packet.length/4);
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
    // Stage a short column above the inlet. Carry fractional spacing between
    // frames so varying tick counts change neither the rate nor layer pitch.
    const travel=Math.min(.018,this.rate*seconds);
    let n=0;
    while (this.next<travel && n<remaining) {
      const a=2.39996323*this.layer++, c=Math.cos(a), s=Math.sin(a);
      for (const [x,z] of this.sites) {
        const j=4*n;
        this.packet[j]=c*x-s*z;
        this.packet[j+1]=.292+this.next;
        this.packet[j+2]=s*x+c*z;
        this.packet[j+3]=this.low+this.random()*(this.high-this.low);
        if (++n===remaining) break;
      }
      this.next+=this.spacing;
    }
    this.next-=travel;
    if (!n) return;
    const first=this.count;
    this.paint.fill(colors[this.color],0,n);
    this.solver.drop(this.packet.subarray(0,4*n),first,this.speed);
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
    this.dispense(seconds);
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
    if (this.count) this.solver.step(encoder,{ax,az:0},ticks);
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
