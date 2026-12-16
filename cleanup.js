import {Bed,bedProfile} from './bed.js?v=42';
import {Pieces, multiply, interpolate} from './pieces.js?v=42';

import {bin,dish,rack} from './patrol-layout.js?v=14';
const up = [0,1,0], unit = [0,0,0,1];
const tool = (x,y,z,pitch=0,yaw=0) => ({x,y,z,pitch,yaw,slats:14});
const slots=[[-.066,.019],[-.016,.019],[-.027,-.021],[.056,.018],[.055,-.021]];
const entryYaw=[.0868,2.9703,.9368,3.0807,-.9731,-.0243,-2.1837,-1.6288,2.0146];
const parked = tool(0,.85,0);
const lerp = (a,b,t) => a+(b-a)*t;
function blend(time, duration) {
  const t = Math.min(1,time/duration);
  return t*t*(3-2*t);
}
function between(a,b,t) {
  return tool(lerp(a.x,b.x,t),lerp(a.y,b.y,t),lerp(a.z,b.z,t),
    lerp(a.pitch,b.pitch,t),lerp(a.yaw,b.yaw,t));
}
// Lift before swinging the grip across the 116 mm rim. Lower only at the destination.
function crossRim(a,b,t) {
  const p=between(a,b,blend(Math.max(0,t-.22),.56));
  const lift=blend(Math.max(0,Math.min(t,1-t)),.28);
  p.y=lerp(t<.5?a.y:b.y,Math.max(.22,a.y,b.y),lift);
  return p;
}
function rotation({yaw,pitch}) {
  const sy=Math.sin(.5*yaw), cy=Math.cos(.5*yaw), sp=Math.sin(.5*pitch), cp=Math.cos(.5*pitch);
  return [cy*sp,sy*cp,-sy*sp,cy*cp];
}
function frame(p) {
  const cy=Math.cos(p.yaw), sy=Math.sin(p.yaw), cx=Math.cos(p.pitch), sx=Math.sin(p.pitch);
  const normal=[sx*sy,cx,sx*cy], front=[cx*sy,-sx,cx*cy];
  return {
    normal,
    local([x,y,z]) {
      x-=p.x; y-=p.y; z-=p.z;
      return [cy*x-sy*z, sx*sy*x+cx*y+sx*cy*z, cx*sy*x-sx*y+cx*cy*z];
    },
    world(y,z) {
      return [p.x+normal[0]*y+front[0]*z,p.y+normal[1]*y+front[1]*z,p.z+normal[2]*y+front[2]*z];
    }
  };
}

// Guided sweep from Cleanup.cs. Only Bed.extract moves grains out of the
// solver. Off-tray cargo draws are disjoint from the retained particle IDs.
export class Cleanup {
  constructor(device,solver,limit=1850398) {
    this.solver = solver;
    this.profile = bedProfile(limit);
    this.bedHeight = this.profile.height;
    this.bed = new Bed(device,solver,this.bedHeight);
    this.ready = this.bed.ready;
    this.surface = (x,z) => this.bed.hasSurface ? this.bed.surface(x,z) : this.bedHeight;
    this.pieces = new Pieces(this.bedHeight);
    this.pose = {...rack};
    this.picked = null;
    this.points = this.cleaned = this.rescued = this.lostGrams = this.lastAward = 0;
    this.basketLoss = this.wasteCount = this.frame = this.settle = this.noticeTime = 0;
    this.notice = '';
    this.attached = this.sendWhenReady = this.sifting = this.dead = false;
    this.tossTime=-1;
    this.start('Aim');
  }
  get onTray() {
    return ['Dip','Slide','Lift','Ready','Sift'].includes(this.phase);
  }
  get canSend() {
    return !!this.picked && (this.phase==='Approach' || this.onTray);
  }
  start(phase) {
    this.phase = phase;
    this.elapsed = 0;
    this.from = {...this.pose};
  }
  note(message,seconds=1.5) {
    this.notice = message;
    this.noticeTime = seconds;
  }
  choose(index) {
    if (this.phase!=='Aim') return false;
    const item = this.pieces.items[index];
    if (!item || item.saved) {
      this.note('Click a clump or treasure to scoop it.');
      return false;
    }
    this.picked = item;
    this.spot = [...item.center];
    this.notice = '';
    this.loadPad = this.profile.pad;
    this.attached = this.sendWhenReady = this.sifting = false;
    this.start('Approach');
    return true;
  }
  dump() {
    if (!this.canSend) return false;
    this.sendWhenReady = true;
    this.notice = '';
    return true;
  }
  sift() {
    if (!this.canSend || this.phase==='Sift' || this.sendWhenReady) return false;
    this.sifting = true;
    return true;
  }
  // Include the watch links and the widest tip-to-tip dimension of each item.
  get reach(){return [.026,.026,.026,.026,.017,.030,.057,.032,.032][this.picked.id]}
  get approachDistance(){return .078+this.reach}
  stroke(y,pitch,behind) {
    const [x,,z] = this.spot;
    // Each path clears the rim and all eight neighbours, even on the first dig.
    const yaw=entryYaw[this.picked.id];
    return tool(x-Math.sin(yaw)*behind,y,z-Math.cos(yaw)*behind,pitch,yaw);
  }
  transfer() {
    // The authoritative gather asynchronously submits its own GPU work.
    // Leave the solver untouched while its 12-byte result is pending.
    this.transferResult = null;
    this.start('Extract');
    this.bed.extract({...this.pose}).then(
      result => { if (!this.dead) this.transferResult=result; },
      error => { if (!this.dead) this.failure=error; }
    );
  }
  collect(encoder) {
    this.solver.step(encoder,null,0);
    this.basketLoss = this.transferResult.grams;
    this.wasteCount += this.transferResult.count;
    const item = this.picked;
    this.landing = item.treasure ?
      [dish[0]+slots[item.id-4][0],dish[1]+.008,dish[2]+slots[item.id-4][1]] :
      [bin[0]+(this.cleaned%2===0?-.021:.021),bin[1]+.015+.005*this.cleaned,bin[2]+(this.cleaned<2?.016:-.014)];
    this.start('Carry');
  }
  deposit() {
    const item = this.picked;
    this.bed.deposit(item.treasure);
    const bonus = 120/(1+this.basketLoss/45);
    // C# Math.Round uses nearest-even at exact half points.
    const floor = Math.floor(bonus);
    this.lastAward = (item.treasure ? 150 : 100) +
      (bonus-floor===.5 && floor%2===0 ? floor : Math.round(bonus));
    this.points += this.lastAward;
    this.lostGrams += this.basketLoss;
    item.saved = true;
    if (item.treasure) this.rescued++; else this.cleaned++;
    this.note('+'+this.lastAward+' pts · '+this.basketLoss.toFixed(1)+' g lost',2.1);
    this.picked = null;
    this.attached = false;
    this.start('Return');
  }
  motion(encoder,dt) {
    this.elapsed += dt;
    const time=this.elapsed, start=this.from;
    switch (this.phase) {
      case 'Approach': {
        const t=Math.min(1,time/.56);
        this.pose=crossRim(start,this.stroke(.092,.17,this.approachDistance),t);
        if (t>=1) this.start('Dip');
        break;
      }
      case 'Dip': {
        const end=this.stroke(...this.profile.dip,this.approachDistance);
        this.pose = between(start,end,blend(time,.19));
        if (time>=.19) this.start('Slide');
        break;
      }
      case 'Slide': {
        const end=this.stroke(...this.profile.slide,0);
        this.pose = between(start,end,blend(time,.285));
        if (time>=.285) {
          const [x,y,z]=frame(this.pose).local(this.picked.center);
          if (Math.abs(x)>.052 || Math.abs(z)>.05 || y<-.003) {
            this.note('Missed it. Try again.');
            this.picked=null;
            this.sendWhenReady=this.sifting=false;
            this.start('Return');
          } else this.start('Lift');
        }
        break;
      }
      case 'Lift':
        this.pose = between(start,this.stroke(.145,-.22,0),blend(time,.354));
        if (time>=.354) this.start('Ready');
        break;
      case 'Ready':
        if (this.sifting) {
          this.sifting=false;
          this.start('Sift');
        } else if (this.sendWhenReady && this.attached) {
          this.sendWhenReady=false;
          this.transfer();
        }
        break;
      case 'Sift': {
        const t=Math.min(1,time/.52), strength=Math.sin(t*Math.PI), wave=t*Math.PI*6;
        this.pose={...start};
        this.pose.x += .0085*Math.sin(wave)*strength;
        this.pose.y += .0019*Math.sin(wave*2)*strength;
        this.pose.pitch += .205*strength;
        if (t>=1) { this.pose={...start}; this.start('Ready'); }
        break;
      }
      case 'Extract':
        if (this.transferResult) this.collect(encoder);
        else if (time>6) throw Error('Basket transfer timed out');
        break;
      case 'Carry': {
        const t=blend(time,.56);
        // Turn toward the containers so the handle swings over the tray.
        const end=tool(this.landing[0]-.050,this.picked.treasure?.153:.235,this.landing[2],-.19,Math.PI/2);
        this.pose=between(start,end,t);
        this.pose.y += .073*Math.sin(t*Math.PI);
        this.bed.move(encoder,this.pose,this.landing,this.picked.treasure,0);
        if (t>=1) this.start('Tip');
        break;
      }
      case 'Tip':
        this.pose={...start,pitch:lerp(start.pitch,1.02,blend(time,.22))};
        this.bed.move(encoder,this.pose,this.landing,this.picked.treasure,time-.115);
        if (time>=.68) this.deposit();
        break;
      case 'Return': {
        const t=Math.min(1,time/.68);
        this.pose=crossRim(start,rack,t);
        if (t>=1) this.start(this.cleaned+this.rescued===this.pieces.items.length?'Won':'Aim');
        break;
      }
    }
  }
  updateItems(dt) {
    const item=this.picked, pose=this.pose;
    if (!this.attached && this.phase==='Lift' &&
        frame(pose).local(item.center)[1]<=item.half+this.loadPad) {
      const [x,y,z,w]=rotation(pose);
      this.offset=multiply([-x,-y,-z,w],item.rotation);
      this.attached=true;
    }
    if (!this.attached) {
      if(item && (this.phase==='Slide'||this.phase==='Lift')){
        // The connected bed stops at the underside of a blade. Resolve the
        // item against the slats before its centre is over the basket.
        const basket=frame(pose),[x,y,z]=basket.local(item.center)
        const face=rotation(pose),a=.5*(item.yaw*Math.PI/180-pose.yaw)
        const level=multiply(face,[0,Math.sin(a),0,Math.cos(a)])
        const t=blend(Math.max(0,.078+this.reach-z),.012)
        if(Math.abs(x)<.051 && t>0){
          item.rotation=interpolate(item.rotation,level,t)
          const rise=(item.half+.0008-y)/basket.normal[1]
          item.center[1]=Math.max(item.center[1]-9.80665*dt*dt,
            this.surface(item.center[0],item.center[2])+.28*item.half,item.center[1]+rise*t)
          item.vy=0
          this.pieces.update(dt,this.surface,item.id,basket.world(.001,0),basket.normal)
          return
        }
      }
      this.pieces.update(dt,this.surface);
      return;
    }
    if (this.phase==='Ready' || this.phase==='Sift') {
      const y=.002+Math.min(.024,this.bed.basketGrams*.00013);
      this.loadPad += Math.max(-.055*dt,Math.min(.055*dt,y-this.loadPad));
    }
    const t=this.phase==='Tip'?Math.max(0,this.elapsed-.14):0;
    const slide=.5*7.3*t*t, basket=frame(pose);
    const clear=.066+this.reach;
    item.center=basket.world(item.half+this.loadPad,Math.min(clear,slide));
    item.rotation=multiply(rotation(pose),this.offset);
    let support=basket.world(this.loadPad,0), normal=basket.normal;
    if (slide>=clear) {
      const fall=t-Math.sqrt(2*clear/7.3), tDrop=Math.min(1,fall/.154);
      const y=this.landing[1]+item.half+.0002+Math.min(.0055,this.basketLoss*.0001);
      item.center=[lerp(item.center[0],this.landing[0],tDrop),
        Math.max(y,item.center[1]-.5*9.80665*fall*fall),lerp(item.center[2],this.landing[2],tDrop)];
      item.rotation=interpolate(item.rotation,unit,tDrop);
      support=this.landing;
      normal=up;
    }
    this.pieces.update(dt,this.surface,item.id,support,normal);
  }
  pedal() {
    if(this.tossTime>=0)return;
    if(!this.cleaned)return this.note('Drop a clump in the bin first.');
    if(this.phase==='Carry'||this.phase==='Tip')return this.note('Wait for the scoop to clear.');
    this.binRest=this.pieces.items.slice(0,4).filter(item=>item.saved)
      .map(item=>({item,center:item.center,rotation:item.rotation}));
    this.tossTime=0;
  }
  tossContents(encoder,dt) {
    if(this.tossTime<0)return;
    this.tossTime+=dt;
    for(const {item,center,rotation} of this.binRest){
      const i=item.id,elapsed=Math.max(0,this.tossTime-.015*i),duration=.45+.007*i;
      // Ease time only after the apex, including the tumble.
      const fall=Math.max(0,elapsed-duration*.5);
      const t=elapsed-.28*fall*fall/duration;
      if(t>=duration){item.center=center;item.rotation=rotation;continue}
      const h=4.903325*t*(duration-t),spread=.027*blend(Math.max(0,h-.17),.10);
      item.center=[center[0]+(i%2?spread:-spread),center[1]+h,center[2]+(i<2?spread:-spread)];
      const a=Math.PI*t/duration,b=.3*i,k=Math.sin(a)/Math.hypot(1,b,1);
      item.rotation=multiply([k,b*k,k,Math.cos(a)],rotation);
    }
    if(this.tossTime>=.64)this.tossTime=-1;
    this.bed.toss(encoder,this.tossTime);
  }
  step(encoder,dt,ticks) {
    if (this.dead) return;
    if (this.failure || this.bed.failure) throw this.failure || this.bed.failure;
    this.frame++;
    if (this.notice && (this.noticeTime-=dt)<=0) this.notice='';
    const time=this.onTray ? ticks/480 : dt;
    this.motion(encoder,time);
    if (this.phase!=='Extract' && ticks>0) {
      if (this.onTray) {
        this.solver.step(encoder,this.pose,ticks);
        this.settle=.33;
      } else if (this.settle>0) {
        this.solver.step(encoder,null,ticks);
        this.settle-=ticks/480;
      }
    }
    this.updateItems(time);
    this.tossContents(encoder,dt);
    if (this.phase!=='Extract' && (!this.bed.hasSurface || ((this.onTray || this.settle>0) && this.frame%3===0)))
      this.bed.sample(encoder,this.onTray?this.pose:parked);
  }
  draw(renderer) {
    renderer.drawMesh('tray');
    renderer.drawMesh('bin',bin);
    renderer.drawMesh('dish',dish);
    renderer.drawMesh('scoop14',[this.pose.x,this.pose.y,this.pose.z],rotation(this.pose));
    for (const mesh of this.pieces.meshes()) renderer.drawMesh(mesh.name,mesh.center,mesh.rotation,mesh.size);
    renderer.grain(this.solver.positions,this.solver.count);
    for (const batch of this.bed.buffers()) renderer.grain(batch.positions,batch.count);
  }
  afterSubmit() { return this.bed.afterSubmit(); }
  destroy() {
    this.dead=true;
    this.bed.destroy();
  }
}
