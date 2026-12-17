import {createAuger} from './auger.js?v=36'
import {createAuger17} from './auger17.js?v=36'

const $=id=>document.getElementById(id)
const sizes=['1.6','2.0','2.4','2.8','3.2']
const contacts=['Grain ↔ grain','Basin','Pipe','Blade + shaft','Floor','Rubber mat']
export const defaults=()=>({
 model:'examm17',count:120000,rpm:150,weights:[5,20,40,25,10],
 mat:true,contact:0,material:[.56,.448,.68,.02],
 materials:[
  [.56,.448,.04,.20,36],[.38,.30,.015,.30,36],[.25,.18,.01,.35,48],
  [.32,.24,.01,.4,70],[.42,.32,.025,.45,52],[.85,.7,.08,.05,14]
 ]
})
const format=n=>n.toLocaleString('en-US')
export const legacyProperties=[
 ['Static','Static friction',.25,.95,.01],
 ['Sliding','Sliding friction',0,1,.0001],
 ['Surface','Surface multiplier',.35,1.35,.01],
 ['Rolling','Rolling resistance',0,.12,.001]
]

export const contactProperties=[
 ['Static','Static friction',.1,1.2,.01],
 ['Sliding','Sliding friction',.05,1.2,.001],
 ['Rolling','Rolling resistance',0,.15,.001],
 ['Restitution','Restitution',0,1,.01],
 ['Stiffness','Stiffness (N/m)',10,80,1]
]

// Cumulative rounding keeps every grain accounted for, including small bins.
export function binCounts(count,weights){
 const sum=weights.reduce((a,b)=>a+b,0)
 let subtotal=0,previous=0
 return weights.map(weight=>{
  subtotal+=weight
  const end=sum?Math.round(count*subtotal/sum):0,n=end-previous
  previous=end
  return n
 })
}

export class Auger{
 constructor(settings=defaults()){
  this.settings=settings
  this.legacy=settings.model==='examm16'
 }
 async load(device){
  const {count,weights}=this.settings
  // app.js owns the solver lifetime, including cancellation during scene changes.
  const fast=this.settings.model==='examm20' && !this.controlRate
  const create=this.settings.model==='examm20'?(await import('./auger20.js?v=46')).createAuger20:
    this.settings.model==='examm19'?(await import('./auger19.js?v=45')).createAuger19:
    this.settings.model==='examm18'?(await import('./auger18.js?v=44')).createAuger18:
    this.legacy?createAuger:createAuger17
  this.sim=await create(device,count,weights,false,fast)
  return this.sim
 }
 step(encoder,dt){
  const {rpm,material,materials,mat}=this.settings
  if(this.legacy)this.sim.step(encoder,dt,rpm,material)
  else this.sim.step(encoder,dt,rpm,materials,mat)
 }
 draw(renderer){
  renderer.auger(this.sim.phase,!this.legacy&&this.settings.mat)
  renderer.grain(this.sim.positions,this.sim.count,null,[0,0,0],1,true)
 }
 mount(bar,dock,refill){
  const s=this.settings

  const properties=this.legacy?legacyProperties:contactProperties
  const panelTitle=this.legacy?'Friction':'Materials'
  bar.innerHTML=`
   <label><span class="unit">AI Model</span>
    <select id="augerModel" aria-label="AI Model">
     <option value="examm20">EXAMM-20</option><option value="examm19">EXAMM-19</option><option value="examm18">EXAMM-18</option><option value="examm17">EXAMM-17</option><option value="examm16">EXAMM-16</option>
    </select>
   </label>
   <label><select id="augerCount" aria-label="Grain count"></select><span class="unit">grains</span></label>
   <label class="matSwitch" ${this.legacy?'hidden':''}>
    <input type="checkbox" id="augerMat" aria-label="Rubber mat"><span>Rubber mat</span>
   </label>`
  $('augerModel').value=s.model
  $('augerModel').onchange=e=>refill({...s,model:e.target.value})
  $('augerMat').checked=s.mat&&!this.legacy
  $('augerMat').onchange=e=>refill({...s,mat:e.target.checked})
  for(const n of [25,60,120,180,300])$('augerCount').add(new Option(format(n*1000),n*1000))
  $('augerCount').value=s.count
  $('augerCount').onchange=e=>refill({...s,count:+e.target.value})
  dock.innerHTML=`
   <label class="throttle">
    <output id="augerSpeed" for="augerRpm"></output>
    <input id="augerRpm" type="range" aria-label="Screw speed in RPM" min="0" max="240" value="${s.rpm}">
   </label>
   <button id="augerFriction" aria-controls="frictionPanel" aria-expanded="false">${panelTitle}</button>
   <button id="augerMix" aria-controls="mixPanel" aria-expanded="false">Grain mix</button>
   <section class="panel augerPanel" id="frictionPanel" hidden>
    <header><strong>${panelTitle}</strong><small>${this.legacy?'EXAMM-16':s.model==='examm20'?'EXAMM-20':s.model==='examm19'?'EXAMM-19':s.model==='examm18'?'EXAMM-18':'EXAMM-17'} · Live</small><button aria-label="Close ${panelTitle.toLowerCase()}">×</button></header>
    ${this.legacy?'':`<label class="contactChoice">Contact
     <select id="augerContact">${contacts.map((name,i)=>`<option value="${i}">${name}</option>`).join('')}</select>
    </label>`}
    ${properties.map(([id,label,min,max,step])=>`
     <label class="frictionRow">${label}
      <input type="range" min="${min}" max="${max}" step="${step}" id="auger${id}" aria-label="${label}">
      <output for="auger${id}"></output>
     </label>`).join('')}
    ${this.legacy?'<p>Sliding friction stays within 35–100% of static friction.</p>':''}
   </section>
   <section class="panel augerPanel" id="mixPanel" hidden>
    <header><strong>Grain mix</strong><small>Diameter in mm</small><button aria-label="Close grain mix">×</button></header>
    <div class="bins">${sizes.map((size,i)=>`
     <label><output for="augerBin${i}"></output>
      <input id="augerBin${i}" type="range" min="0" max="100" value="${s.weights[i]}" aria-label="${size} mm relative weight">
      ${size}
     </label>`).join('')}</div>
    <div class="mixActions"><p id="mixNote" aria-live="polite"></p><button class="primary" id="augerApply">Apply &amp; refill</button></div>
   </section>`
  const speed=$('augerRpm')
  speed.oninput=()=>{
   s.rpm=+speed.value
   $('augerSpeed').value=s.rpm+' RPM'
  }
  speed.oninput()

  const activeMaterial=()=>this.legacy?s.material:s.materials[s.contact]
  const decimals=this.legacy?[2,4,2,3]:[2,3,3,2,0]
  const controls=properties.map(([id])=>$('auger'+id))
  const refresh=()=>{
   const material=activeMaterial()
   controls[1].min=this.legacy?(.35*material[0]).toFixed(4):'.05'
   controls[1].max=material[0]
   controls.forEach((el,i)=>{
    el.value=material[i]
    material[i]=+el.value
    el.nextElementSibling.value=material[i].toFixed(decimals[i])+(this.legacy&&i===2?'×':'')
   })
  }
  if(!this.legacy){
   $('augerContact').value=s.contact
   $('augerContact').onchange=e=>{s.contact=+e.target.value;refresh()}
  }
  controls.forEach((el,i)=>el.oninput=()=>{
   activeMaterial()[i]=+el.value
   refresh()
  })
  refresh()

  const weights=s.weights.slice(),apply=$('augerApply')
  const bins=sizes.map((_,i)=>$('augerBin'+i))
  function preview(){
   const counts=binCounts(s.count,weights)
   bins.forEach((el,i)=>{
    const label=format(counts[i])
    el.previousElementSibling.value=label
    el.setAttribute('aria-valuetext',weights[i]+' parts, '+label+' grains')
    el.style.setProperty('--weight',weights[i]+'%')
   })
   apply.disabled=!weights.some(Boolean)
   $('mixNote').textContent=apply.disabled?'Raise at least one bar.':'Drag to set relative amounts.'
  }
  bins.forEach((el,i)=>el.oninput=()=>{weights[i]=+el.value;preview()})
  preview()
  apply.onclick=()=>{if(!apply.disabled)refill({...s,weights})}

  let current
  this.closePanel=()=>{
   if(!current)return false
   $(current.getAttribute('aria-controls')).hidden=true
   current.setAttribute('aria-expanded','false')
   current=null
   return true
  }
  for(const button of [$('augerFriction'),$('augerMix')]){
   const panel=$(button.getAttribute('aria-controls'))
   panel.querySelector('header button').onclick=this.closePanel
   button.onclick=()=>{
    const open=panel.hidden
    this.closePanel()
    if(open){
     panel.hidden=false
     current=button
     button.setAttribute('aria-expanded','true')
    }
   }
  }
 }
}
