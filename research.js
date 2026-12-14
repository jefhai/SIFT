import {bedProfile} from './bed.js?v=13';

// Studio.Control and ImpactMode use Unity world coordinates and a 480 Hz
// nominal solver clock. The browser owns camera rays, key state, and pausing.
const clamp = (x,a,b) => Math.max(a,Math.min(b,x));
const approach = (x,to,limit) => x+clamp(to-x,-limit,limit);
const empty = new Set();
const buttons = {shake:'Space', pour:'KeyT', left:'KeyA', right:'KeyD', raise:'KeyE', lower:'KeyQ'};
function intersect(ray,y) {
  if (!ray || Math.abs(ray.direction[1])<1e-7) return null;
  const t = (y-ray.origin[1])/ray.direction[1];
  if (t<=0) return null;
  return ray.origin.map((v,i) => v+t*ray.direction[i]);
}
function confineXZ(p,limit) {
  const r = Math.hypot(p[0],p[2]);
  if (r>limit) { p[0] *= limit/r; p[2] *= limit/r; }
}
function initial(slats) {
  return {x:.085, y:.092, z:.012, pitch:.22, yaw:-.15, slats};
}

export class Research {
  constructor(limit=1850398) {
    this.bedHeight = bedProfile(limit).height;
    this.slats = 12;
    this.pose = initial(this.slats);
    this.goal = {...this.pose};
    this.sphere = null;
    this._mode = 'scoop';
    this.azimuth = 0;               // camera yaw in radians
    this.centerRay = null;          // optional view-centre ray for Space
    this.disturbed = false;
    this.held = this.lift = false;
    this.rollTime = this.repeat = 0;
    this.mobile = new Map();
    this.previous = new Set();
    this.ray = null;
  }
  get mode() { return this._mode; }
  set mode(value) {
    if (value===this._mode) return;
    this._mode = value;
    this.sphere = this.ray = null;
    this.repeat = this.rollTime = 0;
    this.held = this.lift = false;
    this.mobile.clear();
    this.pose = {...initial(this.slats), y:.16};
    this.goal = {...this.pose};
  }
  control(action,down) {
    // A button can send a down/up pair or just a tap.
    const key = buttons[action];
    if (!key) return;
    if (down===false) this.mobile.delete(key);
    else this.mobile.set(key,down===true ? Infinity : action==='pour' ? .9 : .24);
  }
  pointer(action,ray) {
    if (action==='up' || action==='cancel') {
      if (this.mode==='scoop' && this.held) this.lift = true;
      this.held = false;
      return;
    }
    if (!ray) return;
    this.ray = ray;
    if (this.mode!=='scoop') {
      if (action==='down') { this.held = true; this.release(ray); }
      return;
    }
    const p = intersect(ray,this.bedHeight);
    if (!p) return;
    if (action==='down' && Math.abs(p[0])<.27 && Math.abs(p[2])<.2) {
      this.held = true;
      this.lift = false;
      this.goal.y = Math.max(.006,this.bedHeight*.44);
      this.goal.pitch = Math.min(.21,this.bedHeight*4.2);
    }
    if (this.held) { this.goal.x = p[0]; this.goal.z = p[2]; }
  }
  release(ray) {
    const focus = [0,this.bedHeight-.002,0];
    const origin = ray?.origin || [0,.7,0], d = ray?.direction || [0,-1,0];
    let t = (focus[1]-origin[1])/d[1];
    if (d[1]>-.08 || t<=0 || t>3) {
      const f = focus.map((v,i) => v-origin[i]);
      const dot = d[0]*f[0]+d[1]*f[1]+d[2]*f[2];
      t = dot>1e-6 ? (f[0]**2+f[1]**2+f[2]**2)/dot : .12;
    }
    t = Math.max(.12,t);
    const span = Math.min(.365,.64*t);
    const target = origin.map((v,i) => v+d[i]*t);
    const p = target.map((v,i) => v-d[i]*span);
    p[1] = Math.max(.149,p[1]);
    confineXZ(target,.65);
    confineXZ(p,.89);
    const offset = target.map((v,i) => v-p[i]);
    const flight = clamp(.5*Math.hypot(...offset),.115,.29);
    const velocity = Array.from(offset,v=>v/flight);
    velocity[1] += .5*9.80665*flight;
    this.sphere = {x:p[0], y:p[1], z:p[2], radius:.032, velocity};
    this.disturbed = true;
    this.repeat = .52;
  }
  step(dt,keys=empty) {
    if (!(dt>0) || !Number.isFinite(dt)) return;
    const held = key => keys.has(key) || this.mobile.has(key);
    const edge = key => held(key) && !this.previous.has(key);
    const axis = (a,b) => Number(held(a))-Number(held(b));
    if (this.mode==='scoop') {
      if (edge('BracketRight')) this.slats++;
      if (edge('BracketLeft')) this.slats--;
      this.slats = clamp(Math.round(this.slats),5,23);
      const goal = this.goal, pose = this.pose;
      const speed = held('ShiftLeft') || held('ShiftRight') ? .082 : .235;
      const c = Math.cos(this.azimuth), s = Math.sin(this.azimuth);
      const dx = axis('KeyD','KeyA'), dz = axis('KeyW','KeyS');
      goal.x = clamp(goal.x+(c*dx+s*dz)*speed*dt,-.189,.189);
      goal.z = clamp(goal.z+(c*dz-s*dx)*speed*dt,-.105,.105);
      goal.y = clamp(goal.y+axis('KeyE','KeyQ')*speed*.69*dt,.006,.188);
      goal.yaw += axis('KeyC','KeyZ')*dt*1.59;
      goal.pitch = clamp(goal.pitch+axis('KeyX','KeyV')*dt*1.23,-.38,1.22);
      const pitch = held('KeyT') ? 1.03 : goal.pitch;
      let x = goal.x, z = goal.z;
      if (held('Space')) {
        this.rollTime += dt;
        x += .009*Math.sin(this.rollTime*33);
        z += .004*Math.sin(this.rollTime*24);
      }
      const cy = Math.abs(Math.cos(goal.yaw)), sy = Math.abs(Math.sin(goal.yaw));
      const w = .245-.057*cy-.076*sy, l = .171-.057*sy-.076*cy;
      x = clamp(x,-w,w)-pose.x;
      z = clamp(z,-l,l)-pose.z;
      const y = Math.max(goal.y,.004+.064*Math.abs(Math.sin(pitch)));
      if (x || z || pose.y!==y || pose.pitch!==pitch || pose.yaw!==goal.yaw ||
          pose.slats!==this.slats) this.disturbed = true;
      pose.slats = goal.slats = this.slats;
      pose.pitch = approach(pose.pitch,pitch,1.78*dt);
      pose.yaw = approach(pose.yaw,goal.yaw,1.86*dt);
      const factor = Math.min(1,dt*.29/Math.max(1e-12,Math.hypot(x,z)));
      pose.x += x*factor;
      pose.z += z*factor;
      pose.y = Math.max(approach(pose.y,y,dt*.26),.004+.064*Math.abs(Math.sin(pose.pitch)));
      if (this.lift && x*x+z*z<.000064 && Math.abs(pose.y-y)<.002) {
        this.lift = false;
        goal.y = .126;
        goal.pitch = -.11;
      }
    } else {
      this.repeat -= dt;
      if (edge('Space') || (this.repeat<=0 && (this.held || held('Space'))))
        this.release(this.held ? this.ray : this.centerRay);
    }
    this.previous.clear();
    for (const key of ['Space','BracketLeft','BracketRight']) if (held(key)) this.previous.add(key);
    for (const [key,time] of this.mobile) {
      if (time<=dt) this.mobile.delete(key);
      else if (Number.isFinite(time)) this.mobile.set(key,time-dt);
    }
  }
}
