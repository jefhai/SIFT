import {Camera,add,sub,mul,dot,clamp} from './render.js?v=33'
import {bin,dish,rack} from './patrol-layout.js?v=14'

export const compact=matchMedia('(max-width:760px), (max-height:540px), (pointer:coarse) and (max-width:1180px)')
const wideCat=matchMedia('(pointer:coarse) and (orientation:landscape) and (max-height:540px)')
const bounds=(x0,x1,y0,y1,z0,z1)=>{
 const points=[]
 for(const x of [x0,x1])for(const y of [y0,y1])for(const z of [z0,z1])points.push([x,y,z])
 return points
}
const tray=bounds(-.265,.265,-.011,.116,-.19,.19)
const patrol=[
 ...tray,
 ...bounds(rack.x-.056,rack.x+.056,rack.y-.003,rack.y+.04,rack.z-.067,rack.z+.064),
 ...bounds(rack.x-.018,rack.x+.018,rack.y+.03,rack.y+.151,rack.z-.234,rack.z-.067),
 ...bounds(bin[0]-.091,bin[0]+.091,bin[1],bin[1]+.153,bin[2]-.106,bin[2]+.091),
 ...bounds(dish[0]-.099,dish[0]+.099,dish[1],dish[1]+.015,dish[2]-.056,dish[2]+.056)
]
const bottle=[...bounds(-.077,.077,0,.282,-.077,.077),...bounds(-.056,.056,.302,.417,-.056,.056)]
const cat=[...tray,...bounds(-.15,.15,.28,.35,-.09,.09)]
const auger=[
 ...bounds(-.19,.19,-.012,.12,-.135,.135),
 ...bounds(-.226,.226,.106,.12,-.045,.045),
 ...bounds(.29,.44,.30,.424,-.065,.065),
 ...bounds(.26,.68,-.006,.012,-.19,.19)
]
const research=[...tray,...bounds(.008,.16,.024,.17,-.076,.096),...bounds(.075,.158,.18,.286,-.225,-.10)]

export function camera(kind){
 const portrait=innerWidth/innerHeight<.85
 if(kind==='auger')return new Camera([.16,.15,0],1,.63,portrait?-.65:-.3)
 if(kind==='bottle')return new Camera([0,.199,0],1,.10)
 if(kind==='cleanup')return new Camera([.04,.052,-.006],1,portrait?1.35:1.21,portrait?Math.PI/2:0)
 if(kind==='cat')return new Camera([0,.121,0],1,.54,wideCat.matches ? .18 : .349)
 return new Camera([0,.049,0],1,.88,portrait?-Math.PI/2:.22)
}

// Keep the camera outside the tray and glass. Beyond the original near
// limit, narrow the field of view for up to 2x magnification on mobile.
const closest=.58
export function zoomBy(c,factor,mobile){
 const scale=clamp(c.zoom/(c.magnification??1)*factor,mobile?closest/2:closest,1.9)
 c.zoom=Math.max(closest,scale)
 c.magnification=c.zoom/scale
}

// Solve the four frustum inequalities for the shortest camera distance at
// which every corner fits. Use the same projection for rendering and taps.
function frame(c,points,w,h,pad){
 c.update(w,h)
 const fit=(axis,lo,hi)=>{
  let lower=Infinity,upper=-Infinity
  for(const p of points){
   const depth=dot(p,c.front),side=dot(p,axis)
   lower=Math.min(lower,side-lo*depth)
   upper=Math.max(upper,side-hi*depth)
  }
  return {distance:(upper-lower)/(hi-lo),center:d=>(upper+lower-d*(lo+hi))/2}
 }
 const f=c.focal
 const x=fit(c.side,(pad.left-w/2)/f,(w/2-pad.right)/f)
 const y=fit(c.up,(pad.bottom-h/2)/f,(h/2-pad.top)/f)
 const d=Math.max(x.distance,y.distance)
 const depth=dot(c.look,c.front)
 c.dist=d+depth
 c.look=c.front.map((n,i)=>n*depth+c.side[i]*x.center(d)+c.up[i]*y.center(d))
}

export function sizeCamera(a,w,h){
 const {cam:c,kind}=a
 if(!w||!h)return
 const vertical=w/h<.85,small=compact.matches
 // Only recompose on a change in viewport. A normal frame preserves the
 // user's orbit and pinch. Rotating the phone always restores a usable view.
 if(c.w!==w||c.h!==h||c.compact!==small||c.refit){
  const fresh=camera(kind)
  // Recenter can be followed by rotation before the camera's first frame.
  // Always use the current layout on first fit and when its angle changes.
  if(c.vertical!==vertical||c.defaultAz!==fresh.az){
   c.az=fresh.az;c.el=fresh.el;c.zoom=1;c.magnification=1
  }
  const az=c.az,el=c.el
  c.look=fresh.look;c.az=fresh.az;c.el=fresh.el
  c.compact=small;c.vertical=vertical;c.defaultAz=fresh.az;c.refit=false
  if(small||kind==='cleanup'||kind==='auger'){
   const insets=getComputedStyle(document.getElementById('studio'))
   const edge=k=>Math.max(8,parseFloat(insets['padding'+k])||0)
   const wide=h<=540&&w>h
   const pad={left:edge('Left')+7,right:edge('Right')+7,top:edge('Top')+52,bottom:edge('Bottom')+60}
   if(kind==='auger'){
    if(!small){pad.top=96;pad.bottom=98;pad.left=pad.right=38}
    frame(c,auger,w,h,pad)
   }else if(kind==='cleanup'){
    if(!small){pad.top=91;pad.bottom=100;pad.left=pad.right=32}
    c.contactX=bin[0];c.contactZ=bin[2]
    frame(c,patrol,w,h,pad)
   }else if(kind==='bottle'){
    if(wide){pad.right+=104;pad.bottom-=50}
    else pad.bottom+=44
    frame(c,bottle,w,h,pad)
   }else if(kind==='cat'){
    if(wideCat.matches){
     // The hint sits under the cords. Keep the foreground free for the tray.
     pad.right+=.25*w
     pad.top=edge('Top')+(w>=700 ? 7 : 56)
     pad.bottom=edge('Bottom')
    }else if(wide){pad.right+=.22*w;pad.bottom-=7}
    else {pad.top=Math.max(pad.top,.25*h);pad.bottom=Math.max(pad.bottom,.11*h)}
    frame(c,cat,w,h,pad)
   }else{
    if(wide){pad.right+=74;pad.bottom-=46}
    frame(c,research,w,h,pad)
   }
  }else if(kind==='bottle'){
   const reserved=vertical?255:190
   c.dist=Math.max(.88,.39*h/w,.668*h/Math.max(h*.49,h-reserved))
   c.look[1]=vertical?.191:.202
  }else if(kind==='cat')c.dist=1.02*Math.max(1,1.23*h/w)
  else{
   const across=Math.abs(Math.cos(c.az))*.626+Math.abs(Math.sin(c.az))*.462
   c.dist=Math.max(1,(across+.126)*h/(.635*w))
  }
  c.az=az;c.el=el
 }
 c.update(w,h)
 if(c.magnification>1){
  c.focal*=c.magnification
  // The fitted views leave space for the falling figure or the bulb.
  // Slide parallel to the image plane to frame the grains at full zoom.
  if(kind==='cat'||kind==='bottle'){
   const delta=sub([0,kind==='cat' ? .045 : .06,0],c.look)
   const shift=sub(delta,mul(c.front,dot(delta,c.front)))
   c.eye=add(c.eye,mul(shift,2*(1-1/c.magnification)))
  }
 }
}
