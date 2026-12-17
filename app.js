import {materialSettings,mountMaterials} from './game-materials.js?v=46'
import {opening} from './intro.js?v=31'
import {bin,binTarget,dishTarget} from './patrol-layout.js?v=14'
import {compact,camera,sizeCamera,zoomBy} from './layout.js?v=33'
import {FreeCamera,bindFlightPad} from './free-camera.js?v=27'
import {createRenderer,center,attitude,clamp} from './render.js?v=38'
import {loadBed,figureCount} from './assets/figures/figures.js?v=23'
import {createSolver,supportsTrace,supportsEarly,supportsSubsteps} from './solver/index.js?v=46'
import {CatDrop,coats,dropSlots} from './cat.js?v=27'
import {Cleanup} from './cleanup.js?v=42'
import {Bottle,palette,bottleCapacity} from './bottle.js?v=30'
import {Research} from './research.js?v=13'
import {Impact} from './impact.js?v=8'

const $=id=>document.getElementById(id), canvas=$('view')
const phone=matchMedia('(pointer:coarse)').matches||navigator.userAgentData?.mobile||/Android|iPhone|iPad|Mobile/i.test(navigator.userAgent)
const names={grain:'GPU',trace:'Compact TRACE',examm1:'EXAMM-1',examm2:'EXAMM-2',examm3:'EXAMM-3',examm4:'EXAMM-4',examm5:'EXAMM-5',examm6:'EXAMM-6',examm7:'EXAMM-7',examm8:'EXAMM-8',examm9:'EXAMM-9',examm10:'EXAMM-10 Hybrid',
 examm10dem:'EXAMM-10 DEM',examm10mpm:'EXAMM-10 MPM',examm11:'EXAMM-11',examm12:'EXAMM-12',examm13:'EXAMM-13',examm14:'EXAMM-14'}
const titles={cat:'Cat Drop',cleanup:'Poop Patrol',bottle:'Bottle',research:'Research',auger:'Auger'}
const modelLabel=id=>id==='examm20'?'EXAMM-20':id==='examm19'?'EXAMM-19':id==='examm18'?'EXAMM-18':id==='examm17'?'EXAMM-17':id==='examm16'?'EXAMM-16':names[id]
const notes={examm8:'Research only. Dropped shapes can stall.',examm10mpm:'Research only. Dropped shapes can stall.'}
const keys=new Set(), touches=new Map(), checks=new Map()
const stillCamera=matchMedia('(prefers-reduced-motion: reduce)')
let intro,alternative,sceneTime=0,pan=0,alternativePending=false
const warningKey='sift.hideSlow.v1'
let grainShadows=true
let device,renderer,active,problem='',loaded=false,epoch=0,paused=false,ignored=false,last=0,frames=0,elapsed=0,slowSec=0,pending=0
try{ignored=localStorage.getItem(warningKey)==='yes'}catch{}
$('dismiss').onclick=()=>{ignored=true;$('slow').hidden=true;try{localStorage.setItem(warningKey,'yes')}catch{}}
const num=n=>n.toLocaleString('en-US')
function text(id,s){const el=$(id);if(el&&el.textContent!==s)el.textContent=s}
function progress(n,s){$('progress').value=n;text('loadingText',s)}
function sceneProgress(n,s){$('sceneProgress').value=n;text('stage',s)}
// Fullscreen belongs to the whole page so switching scenes keeps the controls.
const screenButton=$('fullscreen')
const inFullscreen=()=>!!(document.fullscreenElement||document.webkitFullscreenElement)
if(phone){
 const root=document.documentElement,tip=$('screenTip')
 const standalone=matchMedia('(display-mode: standalone)')
 const apple=/iPhone|iPad|iPod/.test(navigator.userAgent)||(navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1)
 let hideTip
 function syncScreen(){
  const full=inFullscreen()
  tip.hidden=true
  const supported=(root.requestFullscreen&&document.fullscreenEnabled!==false)||(root.webkitRequestFullscreen&&document.webkitFullscreenEnabled!==false)
  screenButton.hidden=!full&&!supported&&(standalone.matches||!!navigator.standalone)
  screenButton.title=full?'Exit fullscreen':'Enter fullscreen'
  screenButton.setAttribute('aria-label',screenButton.title)
  screenButton.setAttribute('aria-pressed',String(full))
 }
 function unavailable(){
  syncScreen()
  tip.textContent=inFullscreen()?'Use your browser’s fullscreen control to exit.':
   apple?'In Safari, open the page menu and choose Hide Toolbar under More. Or tap Share → Add to Home Screen and enable Open as Web App if shown.':
   'Fullscreen is unavailable here. Try opening Sift directly in your browser.'
  tip.hidden=false
  clearTimeout(hideTip)
  hideTip=setTimeout(()=>tip.hidden=true,10000)
 }
 screenButton.onclick=async()=>{
  tip.hidden=true
  try{
   if(document.fullscreenElement)await document.exitFullscreen()
   else if(document.webkitFullscreenElement)await document.webkitExitFullscreen()
   else if(root.requestFullscreen&&document.fullscreenEnabled!==false)await root.requestFullscreen({navigationUI:'hide'})
   else if(root.webkitRequestFullscreen&&document.webkitFullscreenEnabled!==false)await root.webkitRequestFullscreen()
   else unavailable()
  }catch{unavailable()}
 }
 for(const event of ['fullscreenchange','webkitfullscreenchange'])document.addEventListener(event,syncScreen)
 for(const event of ['fullscreenerror','webkitfullscreenerror'])document.addEventListener(event,unavailable)
 document.addEventListener('pointerdown',()=>tip.hidden=true)
 standalone.addEventListener('change',syncScreen)
 syncScreen()
}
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
function toggleResearch(){
 const open=$('researchToggle').getAttribute('aria-expanded')!=='true'
 $('researchToggle').setAttribute('aria-expanded',String(open))
 $('library').classList.toggle('open',open)
}
$('researchToggle').onclick=toggleResearch
function adapt(){
 document.body.classList.toggle('compact',compact.matches)
 if(active){active.cam.refit=true;if(paused)pause(true)}
}
compact.addEventListener('change',adapt)
adapt()
new ResizeObserver(()=>{if(active)active.cam.refit=true}).observe($('studio'))
function configure(){
 const pick=$('model'), count=$('grainCount')
 for(const [id,name] of Object.entries(names)){
  const btn=document.createElement('button')
  btn.textContent=name;btn.dataset.scene='research';btn.dataset.model=id
  $('models').append(btn)
  if(!notes[id]&&(!device||supported(id,300000)))pick.add(new Option(name,id))
 }
 for(const id of ['examm16','examm17','examm18','examm19','examm20'])pick.add(new Option(modelLabel(id),id))
 pick.value='examm13'
 function updateLimit(){
  const limit=Number(count.value)
  for(const btn of document.querySelectorAll('[data-model]')){
   btn.disabled=!!device&&!supported(btn.dataset.model,limit)
   btn.title=btn.disabled?'Insufficient GPU resources for this grain count.':notes[btn.dataset.model]||''
  }
  for(const opt of pick.options)opt.disabled=!!device&&!supported(opt.value,limit)
  if(pick.selectedOptions[0]?.disabled)pick.value='examm13'
  text('scaleInfo',num(figureCount(limit))+' per drop · '+num(bottleCapacity(limit))+' in Bottle')
 }
 count.onchange=updateLimit
 updateLimit()
 for(const el of document.querySelectorAll('[data-scene]'))el.onclick=()=>play(el.dataset.scene,el.dataset.model||pick.value)
}
function menu(){
 $('options').close()
 if(active?.flight)setFreeCamera(false)
 epoch++
 const old=active;active=null
 old?.impact?.destroy();old?.game.destroy?.();old?.solver.destroy()
 $('materialButton').onclick=null
 $('materialButton').hidden=$('gameMaterials').hidden=true
 $('gameMaterials').replaceChildren()
 closeOpening();renderer?.clear()
 keys.clear();touches.clear()
 $('studio').hidden=canvas.hidden=$('intro').hidden=$('slow').hidden=true
 $('menu').hidden=false;document.body.style.overflow=''
 if(phone)$('menu').querySelector('footer').prepend(screenButton)
 $('dock').replaceChildren();$('markers').replaceChildren();$('topBar').replaceChildren()
}
function fail(error){
 console.error(error);problem=error.message||String(error)
 if(!$('intro').hidden){useAlternative().then(reveal);return}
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
 const wasm=await WebAssembly.instantiate(await (await fetch(new URL('./assets/figures/figures.wasm?v=13',import.meta.url))).arrayBuffer(),{math:Math})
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
// Real-time animation. Only the initial shape, rig and materials are baked.
// Three calls from Luke100000's "Kitten meows" (CC0), kept at natural speed.
// https://freesound.org/people/Luke100000/sounds/476918/
let audio,voices,voice,soundOn=false,queued=0,nextVoice=0,lastCall=-10
const mouthHz=50
function prepareVoice(buffer){
 // Use a short moving RMS window so individual harmonics don't shake the jaw.
 const pcm=buffer.getChannelData(0),step=buffer.sampleRate/mouthHz
 const shape=new Float32Array(Math.ceil(buffer.duration*mouthHz)+1)
 for(let i=1;i<shape.length-1;i++){
  let energy=0
  const end=Math.min(pcm.length,Math.round((i+2)*step))
  for(let j=Math.max(0,Math.round((i-2)*step));j<end;j++)energy+=pcm[j]*pcm[j]
  shape[i]=Math.sqrt(energy/(4*step))
 }
 const peak=Math.max(...shape)||1
 for(let i=0;i<shape.length;i++)shape[i]=Math.sqrt(Math.max(0,(shape[i]/peak-.04)/.96))
 return {buffer,shape}
}
function silence(){
 voice?.source.stop();voice=null
}
function playVoice(){
 silence()
 const {buffer,shape}=voices[nextVoice]
 nextVoice=(nextVoice+1)%voices.length
 const source=audio.createBufferSource()
 source.buffer=buffer;source.connect(audio.destination)
 voice={source,shape,start:audio.currentTime}
 lastCall=sceneTime
 source.start(voice.start)
}
function mouthOpening(){
 if(!soundOn)return undefined
 if(!voice)return 0
 const frame=(audio.currentTime-voice.start)*mouthHz
 const i=Math.floor(frame),curve=voice.shape
 if(i<0||i+1>=curve.length)return 0
 return curve[i]+(curve[i+1]-curve[i])*(frame-i)
}
function closeOpening(){
 intro?.destroy();intro=null
 alternative?.destroy();alternative=null
 $('glview')?.remove();silence()
 if(audio){audio.close().catch(()=>{});audio=null}
 soundOn=false;queued++
}
$('sound').onclick=async()=>{
 const n=++queued
 if(soundOn){
  soundOn=false;silence();text('sound','♪ Hear meow')
 }else{
  try{
   audio??=new AudioContext()
   await audio.resume()
   voices??=await Promise.all([0,1,2].map(async i=>{
    const response=await fetch(new URL('assets/mew'+i+'.wav?v=18',import.meta.url))
    if(!response.ok)throw Error('Meow unavailable')
    return prepareVoice(await audio.decodeAudioData(await response.arrayBuffer()))
   }))
   if(n!==queued||$('intro').hidden)return
   soundOn=true
   text('sound','♪ Mute');playVoice()
  }catch(e){
   if(!$('intro').hidden)text('sound','Retry sound')
   return
  }
 }
 $('sound').setAttribute('aria-label',soundOn?'Mute':'Play meow')
 $('sound').setAttribute('aria-pressed',String(soundOn))
}
function reveal(){
 if($('intro').hidden||$('loading').hidden)return
 progress(100,'Ready')
 $('loading').hidden=true;$('siftTitle').hidden=$('start').hidden=false
 $('sound').hidden=!intro&&!alternative
}
async function useAlternative(){
 if(alternative||alternativePending||$('intro').hidden)return
 alternativePending=true
 intro?.destroy();intro=null;canvas.hidden=true
 const other=document.createElement('canvas');other.id='glview'
 $('intro').prepend(other)
 try{
  const {fallback}=await import('./gl-intro.js?v=31')
  const scene=await fallback(other)
  if($('intro').hidden){scene.destroy();return}
  alternative=scene;checks.set('Opening renderer','WebGL 2')
 }catch(e){
  other.remove()
  $('intro').classList.add('fallback')
  checks.set('Opening renderer','Unavailable')
  console.warn(e)
 }
 last=0
}
async function boot(){
 try{
  progress(12,'Checking WebGPU and WebAssembly…')
  device=await probe()
  // The room and the cat load in parallel. Either can finish first.
  let completed=24
  progress(completed,'Loading the bedroom and tabby…')
  const ready=result=>{
   completed+=34
   progress(completed,completed===92?'Preparing the first frame…':'Finishing the scene…')
   return result
  }
  const both=await Promise.all([createRenderer(device,canvas,phone).then(ready),opening(device).then(ready)])
  renderer=both[0];intro=both[1]
  device.lost.then(info=>{
    loaded=false;text('statusText','Device lost');$('status').classList.remove('ok')
    fail(Error('Graphics device disconnected. Reload to reconnect. '+info.message))
  })
  device.onuncapturederror=e=>{if(!problem)fail(e.error)}
  loaded=true;checks.set('Opening renderer','WebGPU')
  text('statusText','WebGPU + WASM');$('status').classList.add('ok')
  await Promise.allSettled([...document.querySelectorAll('#siftTitle img,#start img')].map(img=>img.decode()))
 }catch(e){
  problem=e.message;console.warn(e);text('statusText','Browser check')
  progress(Math.max(30,$('progress').value),'Preparing the opening scene…')
  await useAlternative()
 }
 configure()
 $('start').onclick=()=>{menu();if(!loaded)diagnostic()}
 if(!intro&&!alternative)reveal()
 requestAnimationFrame(frame)
}
const flyPad=bindFlightPad($('flyStick'),$('flyUp'),$('flyDown'))
const flyButton=$('freeCamera')
$('flightTouch').hidden=!phone
function clearInput(){
 keys.clear();touches.clear();flyPad.clear()
 active?.game.squeeze?.(false)
 active?.game.pointer?.('cancel')
 active?.game.mobile?.clear()
}
function setFreeCamera(on){
 if(!active)return
 clearInput()
 active.flight=on?new FreeCamera(active.cam):null
 $('studio').classList.toggle('flying',on)
 flyButton.setAttribute('aria-pressed',String(on))
 flyButton.title=on?'Exit free camera (F)':'Free camera (F)'
 $('flightControls').hidden=!on||paused
}
flyButton.onclick=()=>{if(!paused)setFreeCamera(!active?.flight)}
function pause(value){
 paused=value;last=0;clearInput()
 flyButton.disabled=value
 $('flightControls').hidden=value||!active?.flight
 const options=$('options')
 $('pauseNote').hidden=!value||compact.matches
 text('pause',value?'▶':'Ⅱ')
 $('pause').setAttribute('aria-label',value?'Resume':'Pause')
 if(value&&compact.matches&&active){
  const {kind,model,game,solver}=active
  text('pauseTitle',titles[kind]+' paused')
  text('pauseModel','AI Model · '+modelLabel(model))
  text('pauseStats',$('stats').textContent||num(solver.count)+' grains')
  text('help',active.flight?(phone?'Move with the thumbstick. Drag to look and use the arrows for height.':'Move with WASD. Drag to look and use Q or E for height.'):
   kind==='cleanup'?'Tap a clump or treasure. Sift to save litter, then tap the bin or dish.':
   kind==='cat'?'Pull red for cats. Green drops the tree, Kringle, then Nari. Drag to orbit.':
   kind==='bottle'?'Choose a color. Hold the bulb to pour and tap Shake to settle the grains.':
   kind==='auger'?'Adjust RPM and contact properties live. Changing the model, mat or grain count refills the basin. Drag to orbit, pinch to zoom.':
   (game.mode==='scoop'?'Drag to scoop. ':'Tap to drop a sphere. ')+'Use two fingers to orbit or pinch to zoom.')
  if(!options.open)options.showModal()
 }else options.close()
}
$('back').onclick=$('cancel').onclick=$('leave').onclick=menu
$('home').onclick=$('centerView').onclick=()=>{
 if(!active)return
 if(active.flight)setFreeCamera(false)
 active.cam=camera(active.kind)
 sizeCamera(active,canvas.clientWidth,canvas.clientHeight)
 if($('options').open)pause(false)
}
$('pause').onclick=()=>pause(!paused)
// Resume on click so the gesture finishes before exposing a control underneath.
$('pauseNote').onclick=()=>pause(false)
$('options').onclick=e=>{
 if(!e.target.closest('.actions button'))pause(false)
}
$('options').oncancel=e=>{e.preventDefault();pause(false)}
$('reset').onclick=$('startOver').onclick=()=>{if(active)play(active.kind,active.model,active.game.settings)}
async function play(kind,model,settings,view){
 if(!loaded)return diagnostic()
 if(!device)return
 if(kind==='auger')model=settings?.model||'examm17'
 menu()
 if(phone)document.body.append(screenButton)
 const serial=epoch,limit=Number($('grainCount').value)
 problem=''
 const cap=kind==='cat'?dropSlots*figureCount(limit):kind==='bottle'?bottleCapacity(limit):limit
 $('studio').hidden=$('wait').hidden=canvas.hidden=false;$('menu').hidden=true;document.body.style.overflow='hidden'
 sceneProgress(8,'Loading '+modelLabel(model)+'…');text('title',titles[kind]);text('runningModel',modelLabel(model))
 text('stats','');pause(false)
 let game,solver,impact
 try{
  renderer??=await createRenderer(device,canvas,phone)
  if(serial!==epoch)return
  sceneProgress(20,'Preparing '+modelLabel(model)+'…')
  if(kind==='auger'){
   const {Auger}=await import('./auger-ui.js?v=46')
   if(serial!==epoch)return
   game=new Auger(settings)
   solver=await game.load(device)
  }else solver=await createSolver(device,model,cap,1,{bottle:kind==='bottle'})
  if(serial!==epoch)return
  if(solver.materials)Object.assign(solver.materials,materialSettings(model,kind))
  if(kind==='cleanup'||kind==='research'){
   sceneProgress(52,'Unpacking '+num(cap)+' grains…')
   const bed=await loadBed(limit)
   if(serial!==epoch)return
   solver.reset(bed.points)
  }
  sceneProgress(kind==='cleanup'||kind==='research'?82:60,'Preparing '+titles[kind]+'…')
  game??=kind==='cat'?new CatDrop(device,solver,limit):kind==='cleanup'?new Cleanup(device,solver,limit):
    kind==='bottle'?new Bottle(device,solver,limit):new Research(limit)
  await game.ready
  if(serial!==epoch)return
  if(kind==='research')impact=new Impact(device,solver)
  active={game,solver,kind,model,impact,cam:view||camera(kind),balance:0,maxTicks:phone?3:7}
  sizeCamera(active,canvas.clientWidth,canvas.clientHeight)
  setup(active);sceneProgress(95,'Drawing the first frame…');frames=elapsed=slowSec=last=0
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
 $('studio').dataset.scene=kind
 mountMaterials(g,a.solver,kind)
 dock.className='panel '+kind
 const hint='<span class="hint" id="hint"></span>'
 function marker(label,css=''){
  const b=document.createElement('button')
  b.className=css;b.setAttribute('aria-label',label);markers.append(b);return b
 }
 if(kind==='auger'){
  g.mount(bar,dock,settings=>play(kind,a.model,settings,a.cam))
 }else if(kind==='cat'){
  bar.innerHTML='<label class="nextCat"><span>Next cat</span><select id="coat"></select></label>'
  coats.forEach((name,i)=>$('coat').add(new Option(name,i)))
  $('coat').onchange=e=>g.coat=+e.target.value
  dock.innerHTML=hint
 }else if(kind==='cleanup'){
  bar.innerHTML=`<b id="score"></b>
   <span class="metric"><svg role="img" aria-label="Poops cleaned" viewBox="0 0 24 24"><path fill="#965037" d="M6 21a4 4 0 0 1-2-7.5 3.7 3.7 0 0 1 2.8-6C9 7.4 11 6 10 2c6 1 7.4 3.4 7.1 6a3.7 3.7 0 0 1 2.9 5.6A4 4 0 0 1 18 21Z"/><path d="M7 13h10M10 8h4" stroke="#d49b6e" stroke-width="1.6" stroke-linecap="round"/></svg><span id="cleaned"></span></span>
   <span class="metric"><svg role="img" aria-label="Treasures saved" viewBox="0 0 24 24"><path fill="#1a9a8a" d="M1 9l5-6h12l5 6-11 13Z"/><path fill="none" stroke="#baf3dd" stroke-width="1.6" d="M2 9h20M12 3 8 9l4 12 4-12-4-6Z"/></svg><span id="rescued"></span></span>
   <span id="waste" title="Litter lost"></span>`
  dock.innerHTML=hint+'<button id="sift">Sift</button><button class="primary" id="dump">Dump</button>'
  $('sift').onclick=()=>{if(!paused)g.sift()}
  $('dump').onclick=()=>{if(!paused)g.phase==='Won'?play(a.kind,a.model):g.dump()}
  a.targets=g.pieces.items.map((item,i)=>{
   const b=marker('Scoop '+item.label+' '+(i+1))
   b.onclick=()=>{if(!paused)g.choose(i)}
   return b
  })
  a.pedal=marker('Toss trash into the air')
  a.pedal.title='Toss trash into the air'
  a.pedal.onclick=()=>{if(!paused)g.pedal()}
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
  text('hint',g.notice||(compact.matches?'Red for cats · Green for surprises':'Pull red for a cat or green for a surprise. Drag to orbit.'))
  $('dock').classList.toggle('idle',!g.notice)
 }else if(kind==='cleanup'){
  const won=g.phase==='Won',treasure=g.picked?.treasure,can=g.canSend&&!g.sendWhenReady
  const mini=compact.matches
  text('score',g.points+' pts')
  text('cleaned',g.cleaned+(mini?'/4':' / 4 cleaned'))
  text('rescued',g.rescued+(mini?'/5':' / 5 saved'))
  text('waste',g.lostGrams.toFixed(1)+(mini?'g':' g lost'))
  $('dock').classList.toggle('choosing',g.phase==='Aim'||g.phase==='Return')
  $('dock').classList.toggle('won',won)
  text('hint',won?'All clear!':g.notice||(g.phase==='Aim'?(mini?'Tap an item to scoop':'Choose an item to scoop.'):g.phase==='Ready'?'Sift to save litter.':g.phase==='Sift'?'Sifting…':g.phase==='Extract'?'Gathering grains…':g.picked?.label||'Returning…'))
  $('sift').disabled=!can||g.phase==='Sift'||g.sifting
  $('dump').disabled=!can&&!won;text('dump',won?'Again':treasure?'Save':'Dump')
  a.targets.forEach((b,i)=>{
   const item=g.pieces.items[i]
   b.hidden=item.saved||g.phase!=='Aim'||paused
   if(!b.hidden)place(b,c,item.center,Math.max(42,c.focal*.046/c.dist/c.zoom))
  })
  a.pedal.hidden=paused
  place(a.pedal,c,[bin[0],bin[1]+.013,bin[2]-.088],Math.max(42,c.focal*.055/c.dist/c.zoom))
  a.goal.hidden=!can||paused
  if(can){
   a.goal.textContent=treasure?'Dish':'Bin'
   place(a.goal,c,treasure?dishTarget:binTarget)
  }
 }else if(kind==='bottle'){
  const pos=[g.offset,.36-.005*g.strength,0],p=c.project(pos),q=c.project([pos[0]+.056,.36,0])
  place(a.bulb,c,pos,Math.max(54,Math.abs(q[0]-p[0])*2))
  text('fillLevel',Math.floor(g.count/g.capacity*100)+'% full')
  text('hint',g.notice||'Hold the bulb to pour')
 }else if(kind==='research'&&+$('slats').value!==g.slats)$('slats').value=g.slats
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
canvas.onwheel=e=>{
 if(!active||paused)return
 e.preventDefault()
 if(active.flight)active.flight.move(0,1,0,clamp(-e.deltaY*.00025,-.12,.12))
 else zoomBy(active.cam,Math.exp(e.deltaY*.0008),phone)
}
canvas.onpointerdown=e=>{
 if(!active||paused)return
 const {cam,game,kind}=active,x=e.clientX,y=e.clientY
 e.preventDefault();canvas.setPointerCapture(e.pointerId)
 const drag={x,y,action:'orbit'}
 touches.set(e.pointerId,drag)
 if(active.flight)return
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
 if(active.flight){
  if(old)active.flight.move(0,1,0,.16*Math.log(gesture().d/old.d))
  else active.flight.turn(dx,dy)
  return
 }
 if(old){
  const now=gesture();zoomBy(cam,old.d/now.d,phone);orbit(active,now.x-old.x,now.y-old.y)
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
 if($('options').open){
  if(e.code==='KeyP'&&!e.repeat)pause(false)
  return
 }
 if(e.code==='Escape'&&inFullscreen())return
 if(e.target===screenButton&&['Enter','Space'].includes(e.code))return
 if(!$('intro').hidden&&e.target!==$('sound')&&['Enter','Space'].includes(e.code)){e.preventDefault();$('start').click();return}
 if(!active)return
 if(e.target.tagName==='OPTION'||(e.target.tagName==='SELECT'&&CSS.supports('selector(:open)')&&e.target.matches(':open')))return
 if(e.code==='Escape'){if(active.flight)setFreeCamera(false);else if(!active.game.closePanel?.())menu();return}
 if(e.target.tagName==='SELECT'||e.target.tagName==='BUTTON'&&e.target.matches(':focus-visible')&&['Enter','Space'].includes(e.code))return
 if(e.code==='KeyP'&&!e.repeat){pause(!paused);return}
 if(paused)return
 if(e.code==='KeyF'){
  if(!e.repeat&&!e.ctrlKey&&!e.altKey&&!e.metaKey)setFreeCamera(!active.flight)
  return
 }
 if(active.flight){
  if(e.code==='Space')e.preventDefault()
  keys.add(e.code)
  return
 }
 if(e.code==='Space')e.preventDefault()
 const g=active.game;keys.add(e.code)
 if(e.repeat)return
 if(active.kind==='cat'&&['Space','KeyG'].includes(e.code))g.pull(e.code==='KeyG')
 if(active.kind==='cleanup'){if(e.code==='Enter')g.dump();if(e.code==='Space')g.sift()}
 if(active.kind==='bottle'){if(e.code==='Space')g.squeeze(true);if(e.code==='KeyS')g.shake()}
})
window.addEventListener('keyup',e=>{keys.delete(e.code);if(e.code==='Space')active?.game.squeeze?.(false)})
window.addEventListener('blur',clearInput)
document.addEventListener('visibilitychange',()=>{
 last=frames=elapsed=slowSec=0
 if(document.hidden&&active)pause(true)
 if(soundOn&&audio)(document.hidden?audio.suspend():audio.resume()).catch(()=>{})
})
function update(a,dt,encoder){
 const {kind,game:g,solver,flight}=a,cam=flight||a.cam
 if(flight)flight.step(dt,keys,flyPad,canvas.clientWidth,canvas.clientHeight)
 else sizeCamera(a,canvas.clientWidth,canvas.clientHeight)
 a.balance=Math.min(a.balance+480*dt,a.maxTicks+.99)
 const ticks=Math.floor(a.balance);a.balance-=ticks
 if(kind==='research'){
  if(!flight){g.azimuth=cam.az;g.centerRay=cam.ray(cam.w/2,cam.h/2)}
  g.step(ticks/480,flight?undefined:keys)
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
  g.draw(renderer,cam,!flight)
 }
 renderer.render(encoder,cam,kind==='cleanup'?1:kind==='bottle'?3:0,grainShadows)
 if(!flight)hud(a)
}
function performanceSample(a,seconds){
 frames++;elapsed+=seconds
 if(elapsed<1)return
 const fps=frames/elapsed
 slowSec=fps<24?slowSec+elapsed:0
 // Keep the cheaper path across scene changes, even if the warning is muted.
 // A new page load measures the device again.
 if(slowSec>=3.5){
  grainShadows=false
  if(!ignored)$('slow').hidden=false
 }
 if(fps<25)a.maxTicks=Math.max(1,a.maxTicks-1)
 else if(fps>47)a.maxTicks=Math.min(phone?6:9,a.maxTicks+1)
 text('stats',num(a.solver.count)+' grains · '+Math.round(fps)+' fps')
 elapsed=frames=0
}
function frame(now){
 requestAnimationFrame(frame)
 if(document.hidden||paused||pending>=2)return
 const a=active,openingNow=!!(intro||alternative)
 if(!a&&!openingNow)return
 if(openingNow&&last&&now-last<(phone?1000/30-1:1000/60-1))return
 const seconds=last?Math.max(0,(now-last)*.001):1/60,dt=Math.min(.06,seconds);last=now
 try{
  if(openingNow){
   const prior=sceneTime%10
   sceneTime+=Math.min(seconds,.2);pan+=Math.min(seconds,.12)
   const tick=sceneTime%10
   // Leave a quiet gap after the first tap and across the animation loop.
   if(soundOn&&sceneTime-lastCall>=5&&prior<8.75&&tick>=8.75)playVoice()
   if(alternative){
    alternative.draw(sceneTime,$('intro').clientWidth,$('intro').clientHeight,mouthOpening());reveal();return
   }
  }
  const encoder=device.createCommandEncoder()
  if(intro)intro.draw(renderer,encoder,sceneTime,canvas.clientWidth,canvas.clientHeight,stillCamera.matches?0:pan,mouthOpening())
  else update(a,dt,encoder)
  device.queue.submit([encoder.finish()]);pending++
  device.queue.onSubmittedWorkDone().then(()=>{
   if(openingNow)reveal()
   else if(a===active&&!$('wait').hidden){
    sceneProgress(100,'Ready')
    $('wait').hidden=true
   }
  }).catch(fail).finally(()=>pending--)
  if(a){
   a.game.afterSubmit?.()
   a.impact?.readback().catch(e=>{if(active===a)fail(e)})
   performanceSample(a,seconds)
  }
 }catch(e){if(alternative){alternative.destroy();alternative=null;$('glview')?.remove();$('intro').classList.add('fallback');reveal()}else fail(e)}
}
boot()
