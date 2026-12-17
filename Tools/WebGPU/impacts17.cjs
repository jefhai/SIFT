// Node + Playwright + hardware WebGPU. Use SIFT_WEB for the public/ folder,
// SIFT_GPU for scratch and SIFT_IMPACT_CSV for an alternate report. The
// production JS driver and WGSL run unmodified, with its probe flag enabled.
// Run node impacts17.cjs with TMP and TEMP pointed at a writable directory.
// CHROMIUM_EXECUTABLE and PLAYWRIGHT_MODULE optionally select local installs.
// Every run lasts 0.75 s. peak_mm is clearance above the actual surface
// at the first apex. Predictive contact may begin at positive clearance,
// so e_velocity (outgoing/incoming normal speed) measures the actual
// rebound more directly than e_height. e_rise removes that initial gap.
'use strict'
const fs=require('node:fs'),path=require('node:path'),os=require('node:os')
const {createServer}=require('node:http'),{createHash}=require('node:crypto')
const assert=require('node:assert/strict')
const env=process.env
const web=path.resolve(env.SIFT_WEB||path.join(__dirname,'../../../SiftWeb/public'))
const out=path.resolve(env.SIFT_IMPACT_CSV||path.join(__dirname,'../../Approaches/20-EXAMM-17/Train/Native/Results/impact.csv'))
const tmp=path.resolve(env.SIFT_GPU||path.join(os.tmpdir(),'SIFT-EXAMM17','GPU'))

const playwright=env.PLAYWRIGHT_MODULE||'playwright'
const {chromium}=require(playwright)
const executablePath=env.CHROMIUM_EXECUTABLE||path.join(env['ProgramFiles(x86)']||'C:/Program Files (x86)','Microsoft/Edge/Application/msedge.exe')
const hash=text=>createHash('sha256').update(text).digest('hex')

async function probe(){
 const adapter=await navigator.gpu?.requestAdapter({powerPreference:'high-performance'})
 if(!adapter||adapter.info?.isFallbackAdapter)throw Error('Hardware WebGPU unavailable')
 const d=await adapter.requestDevice()
 const errors=[]
 d.addEventListener('uncapturederror',e=>errors.push(e.error.message))
 d.lost.then(x=>{if(x.reason!=='destroyed')errors.push(x.message)})
 const {createAuger17}=await import('./auger17.js')
 const base=[[.56,.448,.04,.20,36],[.38,.30,.015,.30,36],[.25,.18,.01,.35,48],
             [.32,.24,.01,.40,70],[.42,.32,.025,.45,52],[.85,.7,.08,.05,14]]
 const rows=[]
 const series={}
 // Every trial starts with clean GPU history, at x=.47 over the physical
 // 4 mm pad or the bare floor. q=omega*r. Negative qz rolls towards +X.
 async function trial(mat,test,e,height=0,vx=0,qz=0,change=null){
  const sim=await createAuger17(d,1,[0,0,100,0,0],true)
  const r=.0012,y=mat?-.002:-.006,idx=mat?5:4
  const profile=base.map(a=>a.slice())
  profile[idx][3]=e
  if(change)change(profile)
  const seed=new Float32Array([.47,y+r+height,0,r])
  const state=new Float32Array([vx,0,0,0, 0,0,qz,0, 0,0,0,0])
  d.queue.writeBuffer(sim.positions,0,seed)
  d.queue.writeBuffer(sim.state,0,state)
  // Exact 1200 Hz resolution around impact and the first apex. Other
  // periods advance by full 25 ms frames. No interpolation or frame timer.
  const read=d.createBuffer({size:64*960,usage:GPUBufferUsage.MAP_READ|GPUBufferUsage.COPY_DST})
  const stamps=[]
  let tick=0
  while(tick<900){
   const n=(height?tick>=150&&tick<390:tick<60)?1:30
   const enc=d.createCommandEncoder()
   sim.step(enc,n/1200,0,profile,mat)
   enc.copyBufferToBuffer(sim.positions,0,read,64*stamps.length,16)
   enc.copyBufferToBuffer(sim.state,0,read,64*stamps.length+16,48)
   tick+=n
   stamps.push(tick)
   d.queue.submit([enc.finish()])
  }
  await read.mapAsync(GPUMapMode.READ)
  const a=new Float32Array(read.getMappedRange()).slice()
  read.unmap();read.destroy();sim.destroy()
  if(errors.length||!a.every(Number.isFinite))throw Error(errors.join('\n')||'Nonfinite state')
  const h=i=>(a[16*i+1]-y-a[16*i+3])*1000
  const vel=i=>a[16*i+5]
  let contact=0
  if(height){
   contact=stamps.findIndex((_,i)=>i>0&&vel(i-1)<-.8&&vel(i)>=-1e-5)
   if(contact<0||stamps[contact]-stamps[contact-1]!==1)throw Error('Unresolved impact')
  }
  let apex=contact
  if(height)while(apex+1<stamps.length&&vel(apex+1)>0)apex++
  const last=stamps.length-1
  const vIn=height?-vel(contact-1):0
  const peak=height?h(apex):null
  // Predictive contact can begin just above the plane. Report both the
  // actual elevation and the rise relative to the pre-impact centre.
  const rise=height?Math.max(0,peak-h(contact-1)):null
  const surface=mat?'mat':'bare'
  const key=surface+'/'+test+'/'+e
  series[key]=a
  const [muS,muK,roll,requested,stiffness]=profile[idx]
  rows.push({surface,test,mat_mm:mat?4:0,diameter_mm:2.4,launch_mm:height*1000,
   vx0_mm_s:vx*1000,qz0_mm_s:qz*1000,muS,muK,roll,requested,stiffness,
   pipe_e:profile[2][3],floor_e:profile[4][3],mat_e:profile[5][3],
   impact_tick:height?stamps[contact]:null,impact_gap_mm:height?h(contact-1):null,
   incoming_mm_s:vIn*1000,outgoing_mm_s:vel(contact)*1000,
   peak_mm:peak,rise_mm:rise,e_height:height?Math.sqrt(Math.max(0,peak)/(height*1000)):null,
   e_rise:height?Math.sqrt(rise/(height*1000)):null,e_velocity:height?vel(contact)/vIn:null,
   travel_x_mm:(a[16*last]-seed[0])*1000,final_clearance_mm:h(last),
   final_vx_mm_s:a[16*last+4]*1000,final_vy_mm_s:vel(last)*1000,final_qz_mm_s:a[16*last+10]*1000,
   max_abs_vy_mm_s:Math.max(...stamps.map((_,i)=>Math.abs(vel(i))))*1000})
 }
 for(const mat of [false,true]){
  const e=base[mat?5:4][3]
  await trial(mat,'rest',e)
  for(const target of [0,.05,.2,.45,.8,1])await trial(mat,'drop',target,.1)
  await trial(mat,'slide',e,0,.16)
  await trial(mat,'roll',e,0,.16,-.16)
  await trial(mat,'oblique',e,.1,.16,-.04)
  await trial(mat,'pipe_changed',e,.1,0,0,p=>{p[2]=[.9,.8,.1,.95,14]})
  await trial(mat,'inactive_changed',e,.1,0,0,p=>{p[mat?4:5]=[.9,.8,.1,.95,14]})
  const surface=mat?'mat':'bare'
  const ref=series[surface+'/drop/'+e]
  for(const test of ['pipe_changed','inactive_changed']){
   const check=series[surface+'/'+test+'/'+e]
   if(!ref.every((x,i)=>Object.is(x,check[i])))throw Error(surface+' influenced by '+test)
  }
 }
 if(errors.length)throw Error(errors.join('\n'))
 d.destroy()
 const {vendor,architecture,description}=adapter.info||{}
 return {rows,gpu:{vendor,architecture,description}}
}

async function main(){
 const files={'':'<!doctype html><title>SIFT isolated impacts</title>'}
 for(const name of ['auger17.js','solver/auger17.wgsl','auger-seed.js'])files[name]=fs.readFileSync(path.join(web,name))
 const server=createServer((req,res)=>{
  const key=req.url.split('?')[0].slice(1)
  if(!Object.hasOwn(files,key))return res.writeHead(404).end()
  res.writeHead(200,{'content-type':key.endsWith('.js')?'text/javascript':key?'text/plain':'text/html'})
  res.end(files[key])
 })
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve))
 let browser
 try{
  fs.mkdirSync(tmp,{recursive:true})
  browser=await chromium.launch({executablePath,headless:true,ignoreDefaultArgs:['--disable-gpu'],
   args:['--no-first-run','--disable-background-timer-throttling']})
  const page=await browser.newPage()
  await page.goto('http://127.0.0.1:'+server.address().port+'/')
  const {rows,gpu}=await page.evaluate(probe)
  assert.equal(rows.length,24)
  const wgsl_sha256=hash(files['solver/auger17.wgsl'])
  for(const row of rows){
   row.wgsl_sha256=wgsl_sha256
   if(row.test==='rest'){
    assert.ok(Math.abs(row.travel_x_mm)<.001&&Math.abs(row.final_clearance_mm)<.001)
    assert.ok(row.max_abs_vy_mm_s<.01)
   }
  }
  for(const surface of ['bare','mat']){
   const drops=rows.filter(r=>r.surface===surface&&r.test==='drop')
   assert.deepEqual(drops.map(r=>r.requested),[0,.05,.2,.45,.8,1])
   assert.ok(Math.abs(drops[0].e_velocity)<1e-5&&Math.abs(drops.at(-1).e_velocity-1)<1e-5)
   assert.ok(drops.every((r,i)=>i===0||r.e_velocity>drops[i-1].e_velocity),
    surface+' rebound speed must increase with target restitution')
  }
  for(const test of ['slide','roll']){
   const [bare,mat]=rows.filter(r=>r.test===test)
   assert.ok(bare.travel_x_mm>mat.travel_x_mm&&mat.travel_x_mm>0,
    'Expected the default mat to shorten '+test+' travel')
  }
  for(const name of ['auger17.js','solver/auger17.wgsl','auger-seed.js'])
   assert.ok(files[name].equals(fs.readFileSync(path.join(web,name))),name+' changed during measurement')
  fs.mkdirSync(path.dirname(out),{recursive:true})
  const csv=[Object.keys(rows[0]),...rows.map(Object.values)].map(a=>a.join(',')).join('\n')+'\n'
  fs.writeFileSync(out,csv)
  fs.writeFileSync(path.join(tmp,'impact-info.json'),JSON.stringify({gpu,edge:browser.version(),wgsl_sha256,
   driver_sha256:hash(files['auger17.js']),rows:rows.length},null,2))
  console.log('PASS rest, finite outputs and bitwise material isolation',gpu,wgsl_sha256)
  for(const a of rows.filter(r=>['drop','slide','roll','oblique'].includes(r.test)))
   console.log(a.surface,a.test,a.requested,...[a.peak_mm,a.e_height,a.e_velocity,a.travel_x_mm].map(x=>x?.toFixed(5)??'-'))
 }finally{await browser?.close();server.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1})

