import {dish} from './patrol-layout.js?v=14';
// CleanupPieces.cs in Unity coordinates. Distances in metres, angular state
// in radians and quaternions stored as [x, y, z, w]. The grain surface is read-only.
const initial = [
  [-.173, .101, 21], [.076, -.097, -29], [.160, .061, 37], [-.177, -.097, -16],
  [-.051, .081, 0], [.063, .105, 18], [-.050, -.087, -8], [-.092, -.001, 14], [.161, -.034, -32]
];
const up = [0, 1, 0], origin = [0, 0, 0], dishFloor = [dish[0], dish[1]+.008, dish[2]];
const g = 9.80665, lug = .0185, length = .009, links = 4;
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const dot = (a, b) => a[0]*b[0] + a[1]*b[1] + a[2]*b[2];
const shift = (p, d, k) => [p[0]+k*d[0], p[1]+k*d[1], p[2]+k*d[2]];
const yawQ = degrees => [0, Math.sin(degrees*Math.PI/360), 0, Math.cos(degrees*Math.PI/360)];
export function multiply([x,y,z,w], [a,b,c,d]) {
  return [w*a+x*d+y*c-z*b, w*b+y*d+z*a-x*c, w*c+z*d+x*b-y*a, w*d-x*a-y*b-z*c];
}
export function interpolate(a, b, t) {
  let d = dot(a,b) + a[3]*b[3];
  const sign = d < 0 ? -1 : 1;
  d *= sign;
  let ca = 1-t, cb = t;
  if (d < .99999) {
    const angle = Math.acos(d), s = 1/Math.sin(angle);
    ca = Math.sin((1-t)*angle)*s;
    cb = Math.sin(t*angle)*s;
  }
  cb *= sign;
  const q = [a[0]*ca+b[0]*cb, a[1]*ca+b[1]*cb, a[2]*ca+b[2]*cb, a[3]*ca+b[3]*cb];
  if (d >= .99999) {
    const f = 1/Math.hypot(...q);
    for (let i=0; i<4; i++) q[i] *= f;
  }
  return q;
}
function right([x,y,z,w]) {
  return [1-2*(y*y+z*z), 2*(x*y+w*z), 2*(x*z-w*y)];
}
// A clump sits across the surface with one end buried. Thin beds use
// flatter clumps so the exposed end remains visible above the tray floor.
function restHeight(id,half,bed) {
  return id<4 ? Math.max(half,bed-.0022*half/.0085) : bed+half-Math.min(.72*half,.55*bed);
}
function restRotation(id,half,yaw) {
  if(id>=4)return yawQ(yaw);
  const a=[17,-14,19,-16][id]*(half/.0085)*Math.PI/360;
  return multiply(yawQ(yaw),[0,0,Math.sin(a),Math.cos(a)]);
}
function rest(item, dt, surface) {
  const [x,,z] = item.center;
  const r = item.id === 6 ? .015 : item.id === 4 ? .011 : .018;
  const west = surface(x-r,z), east = surface(x+r,z);
  const south = surface(x,z-.009), north = surface(x,z+.009);
  const bed = Math.max((west+east+south+north)*.25, surface(x,z));
  const target = restHeight(item.id,item.half,bed);
  item.vy -= dt*g;
  item.center[1] += dt*item.vy;
  if (item.center[1] <= target) {
    item.center[1] = target;
    item.vy = 0;
  }
  // Shortest rotation taking world up to the clamped footprint gradient.
  const dx = clamp((west-east)/(2*r), -.2, .2);
  const dz = clamp((south-north)/.018, -.2, .2);
  const w = 1+Math.hypot(dx,1,dz), f = 1/Math.hypot(dx,dz,w);
  const tilt = [dz*f, 0, -dx*f, w*f];
  item.rotation = interpolate(item.rotation, multiply(tilt, item.restRotation), 1-Math.exp(-12*dt));
}

class Band {
  constructor(sign, watch) {
    this.sign = sign;
    this.rot = [...watch.rotation];
    const axis = right(this.rot);
    this.root = shift(watch.center, axis, sign*lug);
    this.pins = Array.from({length:links+1}, (_,j) => shift(this.root,axis,sign*j*length));
    this.last = this.pins.map(p => p.slice());
    this.previousStep = 0;
    this.bends = new Float64Array(links);
    this.views = Array.from({length:links}, (_,i) => ({
      name: i<links-1 ? 'item7' : sign<0 ? 'item8' : 'item9'
    }));
    this.publish(watch);
  }
  step(watch, dt, surface, plane, normal) {
    const root = shift(watch.center, right(watch.rotation), this.sign*lug);
    const steps = Math.max(1,Math.ceil(dt*240)), h = dt/steps;
    const weight = this.previousStep ? clamp(h/this.previousStep,.25,3) : 1;
    this.previousStep = h;
    const decay = Math.exp(-12*h), pins = this.pins;
    for (let s=1; s<=steps; s++) {
      const t = s/steps;
      const q = interpolate(this.rot, watch.rotation, t);
      const [x,y,z,w] = q;
      const axis = right(q);
      const vertical = [2*(x*y-z*w), 1-2*(x*x+z*z), 2*(y*z+x*w)];
      const across = [2*(x*z+y*w), 2*(y*z-x*w), 1-2*(x*x+y*y)];
      for (let k=0; k<3; k++) {
        axis[k] *= this.sign;
        pins[0][k] = this.root[k]+(root[k]-this.root[k])*t;
      }
      for (let j=1; j<=links; j++) {
        const p = pins[j], last = this.last[j];
        const damping = decay*(s===1 ? weight : 1);
        const vx = (p[0]-last[0])*damping, vy = (p[1]-last[1])*damping, vz = (p[2]-last[2])*damping;
        const factor = Math.min(1, h*2.4/Math.max(1e-12,Math.hypot(vx,vy,vz)));
        for (let k=0; k<3; k++) last[k] = p[k];
        p[0] += vx*factor; p[1] += vy*factor-g*h*h; p[2] += vz*factor;
        const offset = dot(p,across)-dot(pins[0],across);
        for (let k=0; k<3; k++) p[k] -= offset*across[k];
      }

      for (let pass=0; pass<5; pass++) {
        // Enforce distance from free tip to root, sharing errors between
        // mobile neighbours. Pin zero is rigidly attached to the lug.
        for (let j=links; j>=1; j--) {
          const p = pins[j], a = pins[j-1];
          const d = Math.hypot(p[0]-a[0],p[1]-a[1],p[2]-a[2]);
          const factor = (d>1e-5 ? 1-length/d : 1)*(j===1 ? 1 : .5);
          for (let k=0; k<3; k++) {
            const correction = (p[k]-a[k])*factor;
            p[k] -= correction;
            if (j>1) a[k] += correction;
          }
        }
        // Project onto the support, then solve forward with bounded bends.
        let bend = 0;
        for (let j=1; j<=links; j++) {
          const p = pins[j], a = pins[j-1];
          const gap = surface ? p[1]-surface(p[0],p[2]) : dot(p,normal)-dot(plane,normal);
          if (gap<.0017) for (let k=0; k<3; k++) p[k] += normal[k]*(.0017-gap);
          const raw = Math.atan2(dot(p,vertical)-dot(a,vertical), dot(p,axis)-dot(a,axis));
          let delta = raw-bend;
          if (delta>Math.PI) delta -= 2*Math.PI;
          if (delta<=-Math.PI) delta += 2*Math.PI;
          bend = clamp(bend+clamp(delta,-.79,.79),-1.55,1.55);
          // At a scoop-aligned face, bound the hinge angle itself. Projecting
          // a pin before enforcing link length can put it back below the blade.
          if(!surface && dot(vertical,normal)>.99999){
            const room=dot(a,normal)-dot(plane,normal)-.0034;
            const lower=Math.asin(clamp(-room/length,-1,1));
            bend=Math.max(bend,lower,j<links?-.79:-1.55);
          }
          this.bends[j-1] = bend;
          const c = length*Math.cos(bend), u = length*Math.sin(bend);
          for (let k=0; k<3; k++) p[k] = a[k]+axis[k]*c+vertical[k]*u;
        }
      }
    }
    this.root = root;
    this.rot = [...watch.rotation];
    this.publish(watch);
  }
  publish(watch) {
    // Equivalent to LookRotation(forward*sign, cross(forward*sign, along)).
    const base = this.sign>0 ? watch.rotation : multiply(watch.rotation,[0,1,0,0]);
    for (let i=0; i<links; i++) {
      const a = this.pins[i], b = this.pins[i+1], theta = this.bends[i]*.5;
      const mesh = this.views[i];
      mesh.center = [(a[0]+b[0])*.5, (a[1]+b[1])*.5, (a[2]+b[2])*.5];
      mesh.rotation = multiply(base,[0,0,Math.sin(theta),Math.cos(theta)]);
    }
  }
}

export class Pieces {
  constructor(bedHeight=.05) {
    this.items = initial.map(([x,z,yaw],id) => {
      const half = id<4 ? .0085*clamp((typeof bedHeight==="number"?bedHeight:.05)/.0165,.56,1) : id===4 ? .0025 : id===5 ? .008 : id===6 ? .0046 : id===7 ? .0055 : .005;
      const height = typeof bedHeight==='function' ? bedHeight(x,z) : bedHeight;
      const rotation=restRotation(id,half,yaw);
      return {id, center:[x,restHeight(id,half,height),z], restRotation:rotation, rotation, half, yaw, saved:false, vy:0,
        treasure:id>=4, label:id<4?'Cat poop':id===4?'Gold coin':id===5?'Fish':id===6?'Wristwatch':id===7?'Orange starfish':'Beach shovel'};
    });
    this.bands = [-1,1].map(sign => new Band(sign,this.items[6]));
    this.views = this.items.map(({id,half}) => ({name:'item'+(id<7?id:id+3),size:id<4?[1,half/.0085,1]:1}));
    for (const band of this.bands) this.views.push(...band.views);
  }
  update(dtSeconds, surface, attachedIndex=-1, supportPoint=origin, supportNormal=up) {
    if (!(dtSeconds>0) || !Number.isFinite(dtSeconds)) return;
    for (const item of this.items)
      if (!item.saved && item.id!==attachedIndex) rest(item,dtSeconds,surface);
    const watch = this.items[6], carried = attachedIndex===6;
    for (const band of this.bands)
      band.step(watch,dtSeconds, carried||watch.saved ? null : surface,
        carried ? supportPoint : dishFloor, carried ? supportNormal : up);
  }
  meshes() {
    for (const item of this.items) {
      this.views[item.id].center = item.center;
      this.views[item.id].rotation = item.rotation;
    }
    return this.views;
  }
}
