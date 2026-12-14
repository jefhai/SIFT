import {Camera,createRenderer,center,attitude,clamp} from './render.js?v=7'
import {loadBed} from './assets/figures/figures.js?v=7'
import {createSolver,supportsTrace,supportsEarly,supportsSubsteps} from './solver/index.js?v=7'
import {CatDrop} from './cat.js?v=7'
import {Cleanup} from './cleanup.js?v=7'
import {Bottle,palette} from './bottle.js?v=7'
import {Research} from './research.js?v=7'
import {Impact} from './impact.js?v=7'

const $=id=>document.getElementById(id), canvas=$('view')
const phone=matchMedia('(pointer:coarse)').matches||navigator.userAgentData?.mobile||/Android|iPhone|iPad|Mobile/i.test(navigator.userAgent)
const names={grain:'GPU',trace:'Compact TRACE',examm1:'EXAMM-1',examm2:'EXAMM-2',examm3:'EXAMM-3',examm4:'EXAMM-4',examm5:'EXAMM-5',examm6:'EXAMM-6',examm7:'EXAMM-7',examm8:'EXAMM-8',examm9:'EXAMM-9',examm10:'EXAMM-10 Hybrid',
 examm10dem:'EXAMM-10 DEM',examm10mpm:'EXAMM-10 MPM',examm11:'EXAMM-11',examm12:'EXAMM-12',examm13:'EXAMM-13',examm14:'EXAMM-14'}
const titles={cat:'Cat Drop',cleanup:'Poop Patrol',bottle:'Bottle',research:'Research'}
const notes={examm8:'Research only. Dropped shapes can stall.',examm10mpm:'Research only. Dropped shapes can stall.'}
const keys=new Set(), touches=new Map(), checks=new Map()
const film=$('film')
const warningKey='sift.hideSlow.v1'
let device,renderer,active,problem='',loaded=false,epoch=0,paused=false,ignored=false,last=0,frames=0,elapsed=0,slowSec=0,pending=0
try{ignored=localStorage.getItem(warningKey)==='yes'}catch{}
$('dismiss').onclick=()=>{ignored=true;$('slow').hidden=true;try{localStorage.setItem(warningKey,'yes')}catch{}}
const num=n=>n.toLocaleString('en-US')
function text(id,s){const el=$(id);if(el&&el.textContent!==s)el.textContent=s}
function progress(n,s){$('progress').value=n;text('loadingText',s)}
function diagnostic(){
 const list=$('results')
 list.replaceChildren()
 for(const [k,v] of checks){
  const row=document.createElement('p'),label=document.createElement('span'),result=document.createElement('b')
  label.textContent=k;result.textContent=typeof v==='string'?v:v?'Ready':'Unavailable'
  row.append(label,result);list.append(row)
 }
 text('explain',problem||'The browser ran a GPU compute test and loaded the WebAssembly module. Actual frame rate depends on the model and grain count.')
 if(!$('diagnostics').open)$('diagnostics').showModal()
}
$('status').onclick=diagnostic
$('retry').onclick=()=>location.reload()
function supported(id,capacity){
 if(id==='trace'||id==='examm3')return supportsTrace(device)
 if(id==='examm2'||id==='examm4')return supportsEarly(device)
 if(['examm5','examm6','examm7'].includes(id))return supportsSubsteps(device,capacity)
 return true
}
function configure(){
 const pick=$('model')
 for(const [id,name] of Object.entries(names)){
  const ok=!device || supported(id,600000)
  const btn=document.createElement('button')
  btn.textContent=name;btn.dataset.scene='research';btn.dataset.model=id
  if(!ok&&loaded){btn.disabled=true;btn.title='This adapter has too few storage bindings.'}
  if(notes[id])btn.title=notes[id]
  $('models').append(btn)
  if(!notes[id]&&ok)pick.add(new Option(name,id))
 }
 pick.value='examm13'
 $('reduced').onchange=()=>{
  const small=$('reduced').checked
  text('grainCount',small?'600,000 grains':'1,850,398 grains')
  for(const btn of document.querySelectorAll('[data-model]'))btn.disabled=!!device&&!supported(btn.dataset.model,small?600000:1850398)
  for(const opt of pick.options)opt.disabled=!!device&&!supported(opt.value,small?600000:1850398)
  if(pick.selectedOptions[0]?.disabled)pick.value='examm13'
  text('scaleInfo',small?'Smaller figures and a shallower bed':'Full size · higher memory use')
 }
 for(const el of document.querySelectorAll('[data-scene]'))el.onclick=()=>play(el.dataset.scene,el.dataset.model||pick.value)
}
function menu(){
 epoch++
 const old=active;active=null
 old?.impact?.destroy();old?.game.destroy?.();old?.solver.destroy()
 film.pause();renderer?.clear()
 keys.clear();touches.clear()
 $('studio').hidden=canvas.hidden=$('intro').hidden=$('slow').hidden=true
 $('menu').hidden=false;document.body.style.overflow=''
 $('dock').replaceChildren();$('markers').replaceChildren();$('topBar').replaceChildren()
}
function fail(error){
 console.error(error);problem=error.message||String(error)
 if(!$('intro').hidden)return
 menu();diagnostic()
}
async function probe(){
 const {isSecureContext:secure}=window
 checks.set('Secure connection',secure)
 checks.set('WebGPU',!!navigator.gpu)
 checks.set('WebAssembly',!!window.WebAssembly)
 checks.set('Asset decompression',typeof DecompressionStream==='function')
 if([...checks.values()].includes(false))throw Error('Sift needs HTTPS, WebGPU, WebAssembly and gzip decompression. Use a recent browser with hardware acceleration enabled.')
 const adapter=await navigator.gpu.requestAdapter({powerPreference:'high-performance'})
 checks.set('Graphics adapter',adapter?.info?.vendor||!!adapter)
 if(!adapter)throw Error('No WebGPU adapter found. Enable hardware acceleration or try another device.')
 const requiredLimits={}
 for(const [k,n] of Object.entries({maxStorageBuffersPerShaderStage:11,maxStorageBufferBindingSize:419430400,maxBufferSize:419430400}))
  requiredLimits[k]=Math.min(n,adapter.limits[k])
 const d=await adapter.requestDevice({requiredLimits})
 const wasm=await WebAssembly.instantiate(await (await fetch(new URL('./assets/figures/figures.wasm',import.meta.url))).arrayBuffer(),{math:Math})
 if(!wasm.instance.exports.pack)throw Error('Missing grain packer')
 const out=d.createBuffer({size:4,usage:GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_SRC})
 const read=d.createBuffer({size:4,usage:GPUBufferUsage.COPY_DST|GPUBufferUsage.MAP_READ})
 const module=d.createShaderModule({code:'@group(0) @binding(0) var<storage,read_write> a:u32; @compute @workgroup_size(1) fn run(){a=1850398u;}'})
 const pipeline=await d.createComputePipelineAsync({layout:'auto',compute:{module,entryPoint:'run'}})
 const enc=d.createCommandEncoder(),pass=enc.beginComputePass()
 pass.setPipeline(pipeline);pass.setBindGroup(0,d.createBindGroup({layout:pipeline.getBindGroupLayout(0),entries:[{binding:0,resource:{buffer:out}}]}))
 pass.dispatchWorkgroups(1);pass.end();enc.copyBufferToBuffer(out,0,read,0,4);d.queue.submit([enc.finish()])
 await read.mapAsync(GPUMapMode.READ)
 const ok=new Uint32Array(read.getMappedRange())[0]===1850398
 read.unmap();read.destroy();out.destroy()
 checks.set('GPU compute and readback',ok)
 if(!ok)throw Error('GPU compute self-test failed.')
 checks.set('TRACE graph bindings',supportsTrace(d))
 return d
}
// One aspect-matched, ten-second bake. Let the browser decode it independently
// from WebGPU so even unsupported adapters can play the complete opening.
let composition='',revealed=false,waitingForGesture=false
function selectFilm(){
 if($('intro').hidden)return
 const aspect=innerWidth/innerHeight
 const id=aspect<.69?'phone':aspect<1.07?'tablet':aspect<1.52?'laptop':'wide'
 if(id===composition)return
 const at=film.currentTime||0
 composition=id
 film.onloadedmetadata=()=>{if(at&&Number.isFinite(film.duration))film.currentTime=at%film.duration}
 film.src=new URL('assets/opening-'+id+'.mp4',import.meta.url)
 resumeFilm()
}
function resumeFilm(){
 film.play().then(()=>{waitingForGesture=false}).catch(e=>{
  if(e.name==='AbortError'||$('intro').hidden)return
  waitingForGesture=true;text('sound','▶ Play animation');reveal()
 })
}
function reveal(){
 if(revealed)return
 revealed=true
 $('loading').hidden=true;$('start').hidden=$('sound').hidden=false
}
film.onplaying=reveal
film.onprogress=()=>{
 if(!revealed&&film.buffered.length&&film.duration)progress(Math.min(96,30+65*film.buffered.end(0)/film.duration),'Waking the tabby…')
}
film.onerror=()=>{
 $('intro').classList.add('fallback')
 film.hidden=true;reveal();$('sound').hidden=true
}
function setSound(on){
 film.muted=!on
 text('sound',on?'♪ Mute':'♪ Hear meow')
 $('sound').setAttribute('aria-label',on?'Mute':'Play meow')
 $('sound').setAttribute('aria-pressed',String(on))
}
$('sound').onclick=()=>{
 const on=film.muted||waitingForGesture
 setSound(on)
 if(on&&film.readyState>=1)film.currentTime=.09
 resumeFilm()
}
window.addEventListener('resize',selectFilm)
document.addEventListener('visibilitychange',()=>{
 if($('intro').hidden)return
 if(document.hidden)film.pause()
 else if(!waitingForGesture)resumeFilm()
})
let checked
async function boot(){
 film.muted=true
 selectFilm()
 checked=(async()=>{
  try{
   device=await probe()
   device.onuncapturederror=e=>{if(!problem)fail(e.error)}
   device.lost.then(info=>{
    loaded=false;text('statusText','Device lost');$('status').classList.remove('ok')
    fail(Error('Graphics device disconnected. Reload to reconnect. '+info.message))
   })
   loaded=true
   text('statusText','WebGPU + WASM');$('status').classList.add('ok')
  }catch(e){
   problem=e.message;console.warn(e);text('statusText','Browser check')
  }
  configure()
 })()
 $('start').onclick=async()=>{
  $('start').disabled=true
  await checked
  menu();if(!loaded)diagnostic()
 }
 requestAnimationFrame(frame)
}
function pause(value){
 paused=value;last=0;keys.clear();touches.clear()
 if(value&&active){active.game.squeeze?.(false);active.game.pointer?.('cancel');active.game.mobile?.clear()}
 $('pauseNote').hidden=!value;text('pause',value?'▶':'Ⅱ')
 $('pause').setAttribute('aria-label',value?'Resume':'Pause')
}
$('back').onclick=$('cancel').onclick=menu
$('home').onclick=()=>{if(active)active.cam=camera(active.kind)}
$('pause').onclick=()=>pause(!paused)
$('reset').onclick=()=>{if(active)play(active.kind,active.model)}
function camera(kind){
 const portrait=innerWidth/innerHeight<.77
 if(kind==='bottle')return new Camera([0,.199,0],1,.10)
 if(kind==='cleanup')return new Camera([.04,.052,-.006],1,1.05,portrait?-Math.PI/2:0)
 if(kind==='cat')return new Camera([0,.121,0],1,.54,.349)
 return new Camera([0,.049,0],1,.88,portrait?-Math.PI/2:.22)
}
function sizeCamera(a,w,h){
 const aspect=w/h,c=a.cam
 if(a.kind==='bottle'){
  const reserved=h<540?146:aspect<.78?255:190
  c.dist=Math.max(.88,.39/aspect,.668*h/Math.max(h*.49,h-reserved))
  c.look[1]=aspect<.78?.191:.202
 }else if(a.kind==='cat')c.dist=1.02*Math.max(1,1.23/aspect)
 else{
  const clean=a.kind==='cleanup'
  const wbox=clean?.882:.626,dbox=.462
  const across=Math.abs(Math.cos(c.az))*wbox+Math.abs(Math.sin(c.az))*dbox
  c.dist=Math.max(clean?1.04:.906,(across+.126)/(.635*aspect),aspect<.77&&clean?1.76:1)
 }
 c.update(w,h)
}
async function play(kind,model){
 if(!loaded)return diagnostic()
 if(!device)return
 menu()
 const serial=epoch,small=$('reduced').checked
 problem=''
 const cap=kind==='cat'?6*(small?95744:295168):kind==='bottle'?(small?180224:524288):small?600000:1850398
 $('studio').hidden=$('wait').hidden=canvas.hidden=false;$('menu').hidden=true;document.body.style.overflow='hidden'
 text('stage','Loading '+names[model]+'…');text('title',titles[kind]);text('runningModel',names[model])
 text('stats','');pause(false)
 let game,solver,impact
 try{
  renderer??=await createRenderer(device,canvas,phone)
  if(serial!==epoch)return
  solver=await createSolver(device,model,cap,1,{bottle:kind==='bottle'})
  if(serial!==epoch)return
  if(kind==='cleanup'||kind==='research'){
   text('stage','Unpacking '+num(cap)+' grains…')
   const bed=await loadBed(small)
   if(serial!==epoch)return
   solver.reset(bed.points)
  }
  game=kind==='cat'?new CatDrop(device,solver,small):kind==='cleanup'?new Cleanup(device,solver,small):
    kind==='bottle'?new Bottle(device,solver,small):new Research(small)
  await game.ready
  if(serial!==epoch)return
  if(kind==='research')impact=new Impact(device,solver)
  active={game,solver,kind,model,small,impact,cam:camera(kind),balance:0,maxTicks:phone?3:7}
  sizeCamera(active,innerWidth,innerHeight)
  setup(active);$('wait').hidden=true;frames=elapsed=slowSec=last=0
  problem=''
 }catch(e){
  if(serial===epoch){if(active?.solver===solver)active=null;fail(e)}
 }finally{
  if(active?.solver!==solver){game?.destroy?.();solver?.destroy();impact?.destroy()}
 }
}
function hold(el,handler){
 el.onpointerdown=e=>{if(paused)return;e.preventDefault();el.setPointerCapture(e.pointerId);handler(true)}
 el.onlostpointercapture=()=>handler(false)
 el.onclick=e=>{if(!paused&&!e.detail){handler(true);setTimeout(()=>handler(false),230)}}
}
function setup(a){
 const {kind,game:g}=a,bar=$('topBar'),dock=$('dock'),markers=$('markers')
 dock.className='panel '+kind
 const hint='<span class="hint" id="hint"></span>'
 function marker(label,css=''){
  const b=document.createElement('button')
  b.className=css;b.setAttribute('aria-label',label);markers.append(b);return b
 }
 if(kind==='cat'){
  bar.innerHTML='<label>Next cat <select id="coat">'+['Ginger Tabby','Tuxedo','Calico','Siamese','Silver Tabby'].map((v,i)=>'<option value="'+i+'">'+v+'</option>').join('')+'</select></label>'
  $('coat').onchange=e=>g.coat=+e.target.value
  dock.innerHTML=hint
 }else if(kind==='cleanup'){
  bar.innerHTML='<b id="score"></b><span id="rescued"></span><span id="waste"></span>'
  dock.innerHTML=hint+'<button id="sift">Sift</button><button class="primary" id="dump">Dump</button>'
  $('sift').onclick=()=>{if(!paused)g.sift()}
  $('dump').onclick=()=>{if(!paused)g.phase==='Won'?play(a.kind,a.model):g.dump()}
  a.targets=g.pieces.items.map((item,i)=>{
   const b=marker('Scoop '+item.label+' '+(i+1))
   b.onclick=()=>{if(!paused)g.choose(i)}
   return b
  })
  a.goal=marker('Deliver','destination');a.goal.onclick=()=>{if(!paused)g.dump()}
 }else if(kind==='bottle'){
  bar.innerHTML='<b id="fillLevel"></b>'
  const colors=['White','Black','Coral','Tangerine','Yellow','Jade','Cyan','Cobalt','Violet','Pink']
  dock.innerHTML=hint+'<div class="swatches" aria-label="Grain colors"></div><button id="shake" class="primary">Shake</button>'
  $('shake').onclick=()=>{if(!paused)g.shake()}
  a.swatches=palette.map((hex,i)=>{
   const p=document.createElement('button');p.className='paint'
   p.title=colors[i];p.setAttribute('aria-label',colors[i]);p.style.setProperty('--paint',hex)
   p.onclick=()=>{g.color=i;selectColor()}
   dock.querySelector('.swatches').append(p);return p
  })
  function selectColor(){a.swatches.forEach((el,i)=>el.setAttribute('aria-pressed',g.color===i))}
  selectColor()
  a.bulb=marker('Squeeze to pour','bulb');hold(a.bulb,on=>g.squeeze(on))
 }else{
  bar.innerHTML='<select id="mode" aria-label="Tool"><option value="scoop">Scoop</option><option value="sphere">Sphere impact</option></select><label id="slatLabel">Slats <select id="slats">'+Array.from({length:19},(_,i)=>'<option>'+(5+i)+'</option>').join('')+'</select></label>'
  $('slats').value=12;$('slats').onchange=e=>g.slats=+e.target.value
  $('mode').onchange=e=>{g.mode=e.target.value;$('slatLabel').hidden=g.mode!=='scoop';buildDock()}
  function buildDock(){
   dock.innerHTML=hint
   if(g.mode==='scoop'){
    text('hint',phone?'Drag to scoop. Use two fingers to orbit.':'Drag to scoop · Right drag to orbit · Scroll to zoom')
    for(const action of ['lower','raise','shake','pour']){
     const b=document.createElement('button');b.innerText=action[0].toUpperCase()+action.slice(1);dock.append(b)
     hold(b,on=>g.control(action,on))
    }
   }else text('hint',phone?'Tap to drop a sphere. Use two fingers to orbit.':'Click to launch a sphere · Right drag to orbit · Scroll to zoom')
  }
  buildDock()
 }
}
function place(el,cam,p,diameter=0){
 const [x,y]=cam.project(p)
 el.style.left=x+'px';el.style.top=y+'px'
 if(diameter>0)el.style.width=el.style.height=diameter+'px'
}
function hud(a){
 const {game:g,cam:c,kind}=a
 if(kind==='cat'){
  if(+$('coat').value!==g.coat)$('coat').value=g.coat
  text('hint',g.notice||'Pull red for a cat or green for a surprise. Drag to orbit.')
 }else if(kind==='cleanup'){
  const won=g.phase==='Won',treasure=g.picked?.treasure,can=g.canSend&&!g.sendWhenReady
  text('score',g.points+' pts');text('rescued',g.cleaned+' / 4 cleaned · '+g.rescued+' / 3 saved');text('waste',g.lostGrams.toFixed(1)+' g lost')
  text('hint',won?'All clear!':g.notice||(g.phase==='Aim'?'Choose an item to scoop.':g.phase==='Ready'?'Sift to save litter.':g.phase==='Sift'?'Sifting…':g.phase==='Extract'?'Gathering grains…':g.picked?.label||'Returning…'))
  $('sift').disabled=!can||g.phase==='Sift'||g.sifting
  $('dump').disabled=!can&&!won;text('dump',won?'Again':treasure?'Save':'Dump')
  a.targets.forEach((b,i)=>{
   const item=g.pieces.items[i]
   b.hidden=item.saved||g.phase!=='Aim'||paused
   if(!b.hidden)place(b,c,item.center,Math.max(42,c.focal*.046/c.dist/c.zoom))
  })
  a.goal.hidden=!can||paused
  if(can){
   a.goal.textContent=treasure?'Dish':'Bin'
   place(a.goal,c,treasure?[.385,.032,-.11]:[.384,.15,.063])
  }
 }else if(kind==='bottle'){
  const pos=[g.offset,.36-.005*g.strength,0],p=c.project(pos),q=c.project([pos[0]+.056,.36,0])
  place(a.bulb,c,pos,Math.max(54,Math.abs(q[0]-p[0])*2))
  text('fillLevel',Math.floor(g.count/g.capacity*100)+'% full')
  text('hint',g.notice||'Hold the bulb to pour')
 }else if(+$('slats').value!==g.slats)$('slats').value=g.slats
}
function gesture(){
 const [a,b]=Array.from(touches.values())
 return {x:(a.x+b.x)*.5,y:(a.y+b.y)*.5,d:Math.max(5,Math.hypot(a.x-b.x,a.y-b.y))}
}
function orbit(a,dx,dy){
 if(a.kind==='bottle')return
 a.cam.az-=dx*.006;a.cam.el=clamp(a.cam.el+dy*.005,.12,1.53)
}
canvas.oncontextmenu=e=>e.preventDefault()
canvas.onwheel=e=>{if(active&&!paused){e.preventDefault();active.cam.zoom=clamp(active.cam.zoom*Math.exp(e.deltaY*.0008),.58,1.9)}}
canvas.onpointerdown=e=>{
 if(!active||paused)return
 const {cam,game,kind}=active,x=e.clientX,y=e.clientY
 e.preventDefault();canvas.setPointerCapture(e.pointerId)
 const drag={x,y,action:'orbit'}
 touches.set(e.pointerId,drag)
 if(touches.size>1){game.pointer?.('cancel');for(const t of touches.values())t.action='orbit';return}
 if(e.button!==0||e.altKey)return
 if(kind==='cat'&&game.pointer('down',x,y,cam))drag.action='cord'
 if(kind==='research'){
  drag.action='tool';game.pointer('down',cam.ray(x,y))
 }
}
canvas.onpointermove=e=>{
 const t=touches.get(e.pointerId);if(!t||paused||!active)return
 const {cam,game}=active,x=e.clientX,y=e.clientY,dx=x-t.x,dy=y-t.y
 const old=touches.size>1?gesture():null;t.x=x;t.y=y
 if(old){
  const now=gesture();cam.zoom=clamp(cam.zoom*old.d/now.d,.58,1.9);orbit(active,now.x-old.x,now.y-old.y)
 }else if(t.action==='cord')game.pointer('move',x,y,cam)
 else if(t.action==='tool')game.pointer('move',cam.ray(x,y))
 else orbit(active,dx,dy)
}
canvas.onpointerup=canvas.onpointercancel=canvas.onlostpointercapture=e=>{
 const t=touches.get(e.pointerId);if(!t||!active)return
 touches.delete(e.pointerId)
 const action=e.type==='pointerup'?'up':'cancel'
 if(t.action==='cord')active.game.pointer(action,e.clientX,e.clientY,active.cam)
 if(t.action==='tool')active.game.pointer(action)
}
window.addEventListener('keydown',e=>{
 if($('diagnostics').open)return
 if(!$('intro').hidden&&e.target!==$('sound')&&['Enter','Space'].includes(e.code)){e.preventDefault();$('start').click();return}
 if(!active)return
 if(e.code==='Escape'){menu();return}
 if(e.target.tagName==='SELECT'||e.target.tagName==='BUTTON'&&e.target.matches(':focus-visible')&&['Enter','Space'].includes(e.code))return
 if(e.code==='KeyP'&&!e.repeat){pause(!paused);return}
 if(paused)return
 if(e.code==='Space')e.preventDefault()
 const g=active.game;keys.add(e.code)
 if(e.repeat)return
 if(active.kind==='cat'&&['Space','KeyG'].includes(e.code))g.pull(e.code==='KeyG')
 if(active.kind==='cleanup'){if(e.code==='Enter')g.dump();if(e.code==='Space')g.sift()}
 if(active.kind==='bottle'){if(e.code==='Space')g.squeeze(true);if(e.code==='KeyS')g.shake()}
})
window.addEventListener('keyup',e=>{keys.delete(e.code);if(e.code==='Space')active?.game.squeeze?.(false)})
window.addEventListener('blur',()=>{keys.clear();active?.game.squeeze?.(false);active?.game.mobile?.clear()})
document.addEventListener('visibilitychange',()=>{last=frames=elapsed=slowSec=0;if(document.hidden&&active)pause(true)})
function update(a,dt,encoder){
 const {cam,kind,game:g,solver}=a
 sizeCamera(a,innerWidth,innerHeight)
 a.balance=Math.min(a.balance+480*dt,a.maxTicks+.99)
 const ticks=Math.floor(a.balance);a.balance-=ticks
 if(kind==='research'){
  g.azimuth=cam.az;g.centerRay=cam.ray(cam.w/2,cam.h/2)
  g.step(ticks/480,keys)
  if(g.disturbed&&ticks){
   if(g.mode==='sphere')a.impact.step(encoder,g.sphere,ticks)
   else solver.step(encoder,g.pose,ticks)
  }
  renderer.drawMesh('tray')
  if(g.mode==='scoop')renderer.drawMesh('scoop'+g.slats,center(g.pose),attitude(g.pose))
  if(g.sphere&&g.sphere.radius>0)renderer.drawMesh('sphere',center(g.sphere),undefined,g.sphere.radius)
  renderer.grain(solver.positions,solver.count)
 }else{
  g.step(encoder,dt,ticks)
  g.draw(renderer,cam)
 }
 renderer.render(encoder,cam,kind==='cleanup'?1:kind==='bottle'?3:0)
 hud(a)
}
function performanceSample(a,seconds){
 frames++;elapsed+=seconds
 if(elapsed<1)return
 const fps=frames/elapsed
 slowSec=fps<24?slowSec+elapsed:0
 if(!ignored&&slowSec>=3.5)$('slow').hidden=false
 if(fps<25)a.maxTicks=Math.max(1,a.maxTicks-1)
 else if(fps>47)a.maxTicks=Math.min(phone?6:9,a.maxTicks+1)
 text('stats',num(a.solver.count)+' grains · '+Math.round(fps)+' fps')
 elapsed=frames=0
}
function frame(now){
 requestAnimationFrame(frame)
 if(document.hidden||paused||!active||pending>=2)return
 const a=active
 const seconds=last?Math.max(0,(now-last)*.001):1/60,dt=Math.min(.06,seconds);last=now
 try{
  const encoder=device.createCommandEncoder()
  update(a,dt,encoder)
  device.queue.submit([encoder.finish()]);pending++
  device.queue.onSubmittedWorkDone().finally(()=>pending--)
  if(a){
   a.game.afterSubmit?.()
   a.impact?.readback().catch(e=>{if(active===a)fail(e)})
   performanceSample(a,seconds)
  }
 }catch(e){fail(e)}
}
boot()
