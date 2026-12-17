// Material settings persist across restarts during this page session.
// The auger has its own settings and uses the same calibrated input ranges.
import {legacyProperties,contactProperties,defaults} from './auger-ui.js?v=46'
const presets=new Map()
export function materialSettings(id,kind){
 const key=id+':'+kind
 if(!presets.has(key)){
  const s=defaults()
  // Smooth glass sides and the thicker glass foot share a contact profile.
  if(kind==='bottle')s.materials[1]=s.materials[2].slice()
  presets.set(key,s)
 }
 return presets.get(key)
}
export function mountMaterials(game,solver,kind){
 const settings=solver.materials
 const multi=solver.modelId==='examm17'||solver.modelId==='examm18'||solver.modelId==='examm19'||solver.modelId==='examm20'
 const button=document.querySelector('#materialButton')
 const panel=document.querySelector('#gameMaterials')
 button.hidden=!settings
 panel.hidden=true
 button.setAttribute('aria-expanded','false')
 if(!settings)return
 const fields=multi?contactProperties:legacyProperties
 const surfaces=['Grain to grain',kind==='bottle'?'Glass bottle':'Litter box']
 if(kind==='cleanup')surfaces[3]='Scoop'
 panel.innerHTML=`<header><strong>Materials</strong><small>${solver.modelId==='examm20'?'EXAMM-20':solver.modelId==='examm19'?'EXAMM-19':solver.modelId==='examm18'?'EXAMM-18':multi?'EXAMM-17':'EXAMM-16'} · Live</small>
 <button aria-label="Close materials">×</button></header>
 ${multi?`<label class="contactChoice">Contact<select aria-label="Contact surface">
 ${surfaces.map((s,i)=>`<option value="${i}">${s}</option>`).join('')}</select></label>`:''}
 ${fields.map(([,title,low,high,step],i)=>`<label class="frictionRow">${title}
 <input type="range" aria-label="${title}" min="${low}" max="${high}" step="${step}" id="gameValue${i}">
 <output for="gameValue${i}"></output></label>`).join('')}
 <footer><small>${multi?'Changes apply to this contact type.':'One multiplier for all solid surfaces.'}</small>
 <button>Defaults</button></footer>`
 const select=panel.querySelector('select')
 const values=()=>multi?settings.materials[settings.contact]:settings.material
 const sliders=[...panel.querySelectorAll('input')]
 function refresh(){
  const row=values()
  sliders[1].min=multi?'.05':(.35*row[0]).toFixed(4)
  sliders[1].max=row[0]
  sliders.forEach((control,i)=>{
   control.value=row[i]
   row[i]=+control.value
   control.nextElementSibling.value=row[i].toFixed((multi?[2,3,3,2,0]:[2,4,2,3])[i])+(!multi&&i===2?'×':'')
  })
 }
 sliders.forEach((s,i)=>s.oninput=()=>{values()[i]=+s.value;refresh()})
 if(select){
  select.value=settings.contact
  select.onchange=()=>{settings.contact=+select.value;refresh()}
 }
 panel.querySelector('footer button').onclick=()=>{
  const s=defaults()
  const index=kind==='bottle'&&settings.contact===1?2:settings.contact
  values().splice(0,fields.length,...(multi?s.materials[index]:s.material))
  refresh()
 }
 game.closePanel=()=>{
  if(panel.hidden)return false
  panel.hidden=true;button.setAttribute('aria-expanded','false')
  return true
 }
 button.onclick=()=>{
  if(game.closePanel())return
  panel.hidden=false;button.setAttribute('aria-expanded','true')
 }
 panel.querySelector('header button').onclick=game.closePanel
 refresh()
}
