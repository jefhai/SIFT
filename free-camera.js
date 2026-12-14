import {Camera,clamp} from './render.js?v=26'

// Use a separate camera so orbit, framing and pinch zoom survive a flight.
// A zero orbit radius puts the eye directly at the movable camera position.
export class FreeCamera extends Camera {
 constructor(view){
  super([...view.eye],0,view.el,view.az)
  this.magnification=view.magnification??1
  this.contactX=view.contactX
  this.contactZ=view.contactZ
  this.update(view.w,view.h)
 }
 turn(dx,dy){
  const sensitivity=1.8/Math.min(this.w,this.h)/this.magnification
  this.az+=dx*sensitivity
  this.el=clamp(this.el+dy*sensitivity,-1.56,1.56)
 }
 move(right,forward,up,distance){
  const scale=distance/Math.max(1,Math.hypot(right,forward,up))
  for(let i=0;i<3;i++){
   this.look[i]+=scale*(right*this.side[i]+forward*this.front[i]+(i===1?up:0))
  }
  // The maple floor is the bottom of the room.
  this.look[1]=Math.max(.005,this.look[1])
 }
 step(dt,keys,pad,w,h){
  this.update(w,h)
  this.focal*=this.magnification
  const axis=(a,b)=>Number(keys.has(a))-Number(keys.has(b))
  const right=axis('KeyD','KeyA')+pad.right
  const forward=axis('KeyW','KeyS')+pad.forward
  const up=axis('KeyE','KeyQ')+pad.up
  // Slow down close to the pile so a short press can move a few grains.
  const speed=clamp(Math.hypot(...this.look)*.72,.075,.85)
  const boost=keys.has('ShiftLeft')||keys.has('ShiftRight')?3:1
  this.move(right,forward,up,speed*boost*dt/this.magnification)
  this.eye=this.look.slice()
 }
}

// Each pad input owns its pointer. Another finger can look around on the
// canvas without cancelling motion or starting a tool gesture.
export function bindFlightPad(stick,raise,lower){
 const pad={right:0,forward:0,up:0}
 const held=new Map()
 const knob=stick.querySelector('span')
 function steer(e){
  const r=stick.getBoundingClientRect(),range=r.width*.31
  const dx=e.clientX-r.left-r.width/2,dy=e.clientY-r.top-r.height/2
  const length=Math.hypot(dx,dy),scale=1/Math.max(range,length)
  pad.right=length<4?0:dx*scale
  pad.forward=length<4?0:-dy*scale
  knob.style.transform='translate('+pad.right*range+'px,'+(-pad.forward*range)+'px)'
 }
 function release(button){
  held.delete(button)
  button.classList.remove('held')
  if(button===stick){
   pad.right=pad.forward=0
   knob.style.transform=''
  }
  pad.up=Number(held.has(raise))-Number(held.has(lower))
 }
 for(const button of [stick,raise,lower]){
  button.onpointerdown=e=>{
   e.preventDefault()
   if(held.has(button))return
   button.setPointerCapture(e.pointerId)
   held.set(button,e.pointerId)
   button.classList.add('held')
   if(button===stick)steer(e)
   else pad.up=Number(held.has(raise))-Number(held.has(lower))
  }
  button.onpointerup=button.onpointercancel=button.onlostpointercapture=e=>{
   if(held.get(button)===e.pointerId)release(button)
  }
 }
 stick.onpointermove=e=>{if(held.get(stick)===e.pointerId)steer(e)}
 pad.clear=()=>{for(const button of held.keys())release(button)}
 return pad
}
