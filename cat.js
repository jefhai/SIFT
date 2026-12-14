import {loadFigure,figureCount} from './assets/figures/figures.js?v=23';
import {add, mul, quat, turn, buf, clamp} from './render.js';

export const coats = ['Ginger Tabby','Tuxedo','Calico','Siamese','Silver Tabby'];
const names = [...coats,
  'Christmas tree','Santa','Snowman','Reindeer','Candy cane','Cat poop','Kringle','Nari'];
function greenCycle(){
  // Keep the first three easy to find and mix one surprise into the rest.
  const tail=[6,7,8,9];
  tail.splice(Math.floor(Math.random()*(tail.length+1)),0,10);
  return [5,11,12,...tail];
}
export const dropSlots = 6;
const preview = .68, depth = .075;

// Packing is independent of the solver. Transfer each completed typed array
// so the main thread can keep rendering the previous drop.
if (typeof WorkerGlobalScope!=='undefined' && self instanceof WorkerGlobalScope) {
  self.onmessage = async ({data:{kind,limit}}) => {
    try {
      const f = await loadFigure(kind,limit);
      self.postMessage(f,[f.points.buffer,f.colors.buffer]);
    } catch(error) { self.postMessage({error:error.message}); }
  };
}

class Cord {
  constructor(green) {
    this.green=green;
    this.pull=this.speed=this.angle=this.spin=0;
    this.grab=false;
  }
  layout(cam) {
    const h=cam.h, w=cam.w, size=Math.min(h,2.25*w);
    const right=w-Math.max(.1*w,.105*size), gap=Math.max(.13*w,.205*size);
    const top=(w<760 || h<500 ? 105 : 72)+.06*size;
    const green=Math.max(.205*h,top);
    const drop=(this.green ? green : Math.max(.34*h,green+.10*h))+.11*h*this.pull;
    const sway=clamp(Math.sin(this.angle)*drop,-.022*size,.022*size);
    const tilt=Math.asin(sway/drop);
    const x=right-(this.green?gap:0)+sway, y=drop*Math.cos(tilt);
    return {x,y,tilt,size};
  }
  press(x,y,cam) {
    const p=this.layout(cam);
    if (Math.abs(x-p.x)>Math.max(23,.074*p.size) ||
        Math.abs(y-p.y+.006*cam.h)>Math.max(23,.069*cam.h)) return false;
    this.grab=true;
    this.fired=false;
    this.x=x; this.y=y;
    this.time=this.drag=0;
    this.base=clamp(this.pull,0,.25);
    this.baseAngle=this.angle;
    return true;
  }
  dragTo(x,y,h,up) {
    const dx=x-this.x, dy=y-this.y;
    this.drag=Math.max(this.drag,Math.hypot(dx,dy));
    this.angle=clamp(this.baseAngle+2*dx/h,-.18,.18);
    this.pull=clamp(this.base+.045+dy/(h*.11),0,1);
    this.speed=this.spin=0;
    const tap=up && this.time<=.24 && this.drag<Math.max(10,.024*h);
    const fire=!this.fired && (this.pull>=.7 || tap);
    if (fire) { this.fired=true; if (tap) this.speed=30; }
    if (up) {
      this.grab=false;
      this.spin=this.angle*1.8+(this.fired?.44:.08);
    }
    return fire;
  }
  step(dt) {
    if (this.grab) { this.time+=dt; return; }
    const count=Math.max(1,Math.ceil(dt*120)), h=dt/count;
    for (let j=0;j<count;j++) {
      this.speed-=(355*this.pull+22*this.speed)*h;
      this.pull+=this.speed*h;
      this.spin-=(55*this.angle+4.6*this.spin)*h;
      this.angle+=this.spin*h;
    }
  }
  draw(renderer,cam) {
    const {x,y,tilt,size}=this.layout(cam), px=depth/cam.focal;
    const p=add(add(cam.eye,mul(cam.front,depth)),
      add(mul(cam.side,(x-.5*cam.w)*px),mul(cam.up,(.5*cam.h-y)*px)));
    const q=quat(cam.q,quat(turn([0,0,1],tilt),turn([0,1,0],(12+28*this.angle)*Math.PI/180)));
    renderer.drawMesh(this.green?'green':'red',p,q,[px*size,px*Math.max(cam.h,2*y+4),px*size]);
  }
}

export class CatDrop {
  constructor(device,solver,limit=1850398) {
    this.device=device; this.solver=solver; this.limit=limit;
    this.batch=figureCount(limit);
    this.cords=[new Cord(false),new Cord(true)];
    this.pulls=[];
    this.coat=this.drops=this.flight=this.time=0;
    this.greenDrops=greenCycle();
    this.notice='';
    this.dead=false;
    this.preview=null;
    this.pigment=buf(device,dropSlots*this.batch*4);
    this.form=buf(device,this.batch*16);
    this.color=buf(device,this.batch*4);
    this.points=new Float32Array(this.batch*4);
    this.worker=null;
    if (typeof Worker!=='undefined') {
      try { this.worker=new Worker(import.meta.url,{type:'module'}); }
      catch { /* Embedded hosts may not allow module workers. */ }
    }
    this.ready=this.load(0).then(f=>{ this.first=f; });
  }
  load(kind) {
    if (!this.worker) return loadFigure(kind,this.limit);
    return new Promise((resolve,reject)=>{
      this.worker.onmessage=({data})=>data.error?reject(Error(data.error)):resolve(data);
      this.worker.onerror=()=> {
        this.worker.terminate();
        this.worker=null;
        loadFigure(kind,this.limit).then(resolve,reject);
      };
      this.worker.postMessage({kind,limit:this.limit});
    });
  }
  pull(green=false) {
    if (this.dead) return;
    let kind;
    if (green) {
      kind=this.greenDrops.shift();
      if(!this.greenDrops.length)this.greenDrops=greenCycle();
    } else {
      kind=this.coat;
      this.coat=(this.coat+1)%coats.length;
    }
    this.pulls.push(kind);
    this.prepare();
  }
  prepare() {
    if (this.pending || this.next || !this.pulls.length || this.dead) return;
    const kind=this.pulls[0];
    if (kind===0 && this.first) { this.next=this.first; return; }
    this.pending=this.ready.then(()=>kind===0?this.first:this.load(kind)).then(f=>{
      this.next=f;
      this.pending=null;
    }).catch(error=>{this.failure=error;});
  }
  pointer(action,x,y,cam) {
    if (action==='down') {
      this.held=this.cords.find(c=>c.press(x,y,cam));
      return !!this.held;
    }
    if (!this.held) return false;
    const cord=this.held;
    if (action==='cancel') cord.grab=false;
    else if (cord.dragTo(x,y,cam.h,action==='up')) this.pull(cord.green);
    if (!cord.grab) this.held=null;
    return true;
  }
  present() {
    const kind=this.pulls.shift();
    const {points,colors,height}=this.next;
    this.next=null;
    const k=this.drops%dropSlots, mirror=k===2 || k===4;
    let x=k===0 || k===5 ? 0 : mirror?.138:-.138;
    let z=k===0 ? (this.drops===0?0:-.063) : k===5?.088:k<3?.072:-.061;
    if (kind>=5) { x=clamp(x,-.122,.122); z=clamp(z,-.058,.065); }
    const a=mirror?40*Math.PI/180:0, c=Math.cos(a), s=Math.sin(a);
    for (let i=0;i<points.length;i+=4) {
      const px=mirror?-points[i]:points[i], pz=points[i+2];
      this.points[i]=x+c*px+s*pz;
      this.points[i+1]=.312-height+points[i+1];
      this.points[i+2]=z+c*pz-s*px;
      this.points[i+3]=points[i+3];
    }
    this.preview=colors;
    this.time=0;
    this.device.queue.writeBuffer(this.form,0,this.points);
    this.device.queue.writeBuffer(this.color,0,colors);
    this.notice=names[kind];
    this.prepare();
  }
  step(encoder,dt,ticks) {
    if (this.failure) throw this.failure;
    if (this.dead) return;
    for (const cord of this.cords) cord.step(Math.min(.1,dt));
    if (!this.preview && this.next && this.flight===0) this.present();
    if (this.preview && (this.time+=dt)>=preview) {
      const first=(this.drops%dropSlots)*this.batch;
      this.solver.drop(this.points,first);
      this.device.queue.writeBuffer(this.pigment,4*first,this.preview);
      this.drops++;
      this.preview=null;
      this.notice='';
      this.flight=168;
    }
    if (this.solver.count && ticks>0) {
      this.solver.step(encoder,null,ticks);
      this.flight=Math.max(0,this.flight-ticks);
    }
  }
  draw(renderer,cam,showCords=true) {
    renderer.drawMesh('tray');
    if(showCords)for (const cord of this.cords) cord.draw(renderer,cam);
    // The preview replaces the oldest slot on screen before the drop
    // updates the solver. Even a seventh pull stays within the draw budget.
    const visible=(first,count)=>{
      if(count) renderer.grain(this.solver.positions,count,this.pigment,[0,0,0],1,true,first);
    };
    if (this.preview && this.drops>=dropSlots) {
      const start=(this.drops%dropSlots)*this.batch;
      visible(0,start);
      visible(start+this.batch,this.solver.count-start-this.batch);
    } else visible(0,this.solver.count);
    if (this.preview) {
      const t=this.time/preview;
      renderer.grain(this.form,this.batch,this.color,[0,.04*(1-t)*(.65*t+1),0],1,true);
    }
  }
  destroy() {
    this.dead=true;
    this.worker?.terminate();
    this.pigment.destroy();
    this.form.destroy();
    this.color.destroy();
  }
}
