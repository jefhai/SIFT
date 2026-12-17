// Run node SiftWeb/tools/physics/bed17.cjs with Node, Playwright and hardware
// WebGPU. SIFT_WEB selects public/, SIFT_BED_CSV overrides the report path.
// The app's JS, WGSL, seed and materials are used without source changes.
// Each CSV row is a snapshot. Contact counts refer to one solver tick only.
'use strict'
const fs=require('node:fs'),path=require('node:path'),os=require('node:os')
const assert=require('node:assert/strict')
const {createHash}=require('node:crypto'),{createServer}=require('node:http')
const env=process.env
const web=path.resolve(env.SIFT_WEB||path.join(__dirname,'../../../SiftWeb/public'))
const csv=path.resolve(env.SIFT_BED_CSV||path.join(__dirname,'../../Approaches/20-EXAMM-17/Train/Native/Results/bed.csv'))
const jobs=[
 {job:'idle_120k',count:120000,rpm:0,duration:4},
 {job:'drive_120k',count:120000,rpm:150,duration:4},
 {job:'idle_300k',count:300000,rpm:0,duration:2}
]

// The mapped buffer consists of xyzr[n], then velocity/spin/history triples
// of vec4[n]. Stored spin is radius times angular velocity. A solid sphere's
// rotational energy is m |spin|² / 5. Potential uses the maple floor datum.
function measure(a,n){
 let mass=0,ke=0,pe=0,maxV2=0,top=-Infinity
 let fast=0,escaped=0,high=0,mat=0,dropped=0,overflow=0,accepted=0
 for(let i=0;i<n;i++){
  const x=a[i*4],y=a[i*4+1],z=a[i*4+2],r=a[i*4+3],j=n*4+i*12
  const v2=a[j]**2+a[j+1]**2+a[j+2]**2
  const q2=a[j+4]**2+a[j+5]**2+a[j+6]**2
  const m=1600*(4*Math.PI/3)*r*r*r
  if(!(r>0)||!Number.isFinite(x+y+z+r+v2+q2+a[j+3]+a[j+7]))throw Error('Invalid state at grain '+i)
  mass+=m
  ke+=.5*m*(v2+.4*q2)
  pe+=m*9.81*(y+.006)
  maxV2=Math.max(maxV2,v2)
  top=Math.max(top,y)
  if(v2>1)fast++
  if(a[j+7]>0)overflow++
  dropped+=a[j+7]
  accepted+=a[j+3]
  // The same broad tray footprint is used in every test. On the driven
  // job, escapes include expected transport through and out of the tube.
  if(Math.abs(x)>.2||Math.abs(z)>.14)escaped++
  if(y>.42)high++
  const dx=Math.max(0,Math.abs(x-.47)-.187),dz=Math.max(0,Math.abs(z)-.167)
  if(dx*dx+dz*dz<=.023**2&&Math.abs(y+.002-r)<.0002)mat++
 }
 return {
  mass_kg:mass,mean_kinetic_J_per_grain:ke/n,kinetic_J_per_kg:ke/mass,
  mechanical_J_per_kg:(ke+pe)/mass,max_speed_m_s:Math.sqrt(maxV2),max_height_m:top,
  faster_than_1_m_s:fast,above_420_mm:high,escaped_grains:escaped,near_mat_surface:mat,
  accepted_directed_contacts:accepted,dropped_directed_contacts:dropped,grains_with_drops:overflow
 }
}

async function runBrowser(jobs){
 const adapter=await navigator.gpu?.requestAdapter({powerPreference:'high-performance'})
 if(!adapter||adapter.info?.isFallbackAdapter)throw Error('Hardware WebGPU unavailable')
 const d=await adapter.requestDevice(),errors=[],rows=[]
 d.addEventListener('uncapturederror',e=>errors.push(e.error.message))
 d.lost.then(e=>{if(e.reason!=='destroyed')errors.push(e.message)})
 const {createAuger17}=await import('./auger17.js')
 const {augerSeed}=await import('./auger-seed.js')
 const {Auger}=await import('./auger-ui.js')
 const {weights,materials,mat}=new Auger().settings
 if(!mat||materials.length!==6)throw Error('Expected EXAMM-17 defaults with rubber mat')
 for(const {job,count:n,rpm,duration} of jobs){
  const sim=await createAuger17(d,n,weights,true)
  const read=d.createBuffer({size:64*n,usage:GPUBufferUsage.COPY_DST|GPUBufferUsage.MAP_READ})
  d.queue.writeBuffer(sim.positions,0,augerSeed(n,weights))
  try{
   // 30 solver ticks per 25 ms submission. Resolve the initial impact,
   // then sample every 100 ms. Flight uses simulated time exclusively.
   for(let frame=0;frame<=duration*40;frame++){
    const encoder=d.createCommandEncoder()
    if(frame)sim.step(encoder,1/40,rpm,materials,mat)
    const snapshot=frame<=4||frame%4===0
    if(snapshot){
     encoder.copyBufferToBuffer(sim.positions,0,read,0,16*n)
     encoder.copyBufferToBuffer(sim.state,0,read,16*n,48*n)
    }
    d.queue.submit([encoder.finish()])
    if(!snapshot)continue
    await read.mapAsync(GPUMapMode.READ)
    if(errors.length)throw Error(errors.join('\n'))
    const values=globalThis.measure(new Float32Array(read.getMappedRange()),n)
    read.unmap()
    rows.push({job,grains:n,rpm,tick:frame*30,time_s:frame/40,...values})
   }
   console.log('Completed '+job)
  }finally{
   read.destroy()
   sim.destroy()
  }
 }
 if(errors.length)throw Error(errors.join('\n'))
 d.destroy()
 return rows
}

async function main(){
 const files=new Map(['auger.js','auger17.js','auger-seed.js','auger-ui.js','solver/auger17.wgsl']
  .map(name=>['/'+name,fs.readFileSync(path.join(web,name))]))
 const hash=createHash('sha256').update(files.get('/solver/auger17.wgsl')).digest('hex')
 if(process.argv[2]==='--self-test'){
  const a=new Float32Array([.25,.5,0,.001,3,4,0,8,0,0,5,2,0,0,0,0])
  const m=measure(a,1)
  assert.equal(m.max_speed_m_s,5)
  assert.ok(Math.abs(m.kinetic_J_per_kg-17.5)<1e-10)
  assert.deepEqual([m.escaped_grains,m.above_420_mm,m.accepted_directed_contacts,m.dropped_directed_contacts,m.grains_with_drops],[1,1,8,2,1])
  assert.throws(()=>measure(new Float32Array(16),1))
  return console.log('Bed metric self-test passed. WGSL',hash)
 }
 if(process.argv.length!==2)throw Error('Usage: node bed17.cjs [--self-test]')

 const playwright=env.PLAYWRIGHT_MODULE||'playwright'
 const {chromium}=require(playwright)
 const executablePath=env.CHROMIUM_EXECUTABLE||path.join(env['ProgramFiles(x86)']||'C:/Program Files (x86)','Microsoft/Edge/Application/msedge.exe')
 const server=createServer((req,res)=>{
  const name=req.url.split('?')[0]
  if(name==='/'){
   res.writeHead(200,{'content-type':'text/html'})
   return res.end('<!doctype html><link rel="icon" href="data:,"><title>Auger bed validation</title>')
  }
  if(!files.has(name)){res.writeHead(404);return res.end()}
  res.writeHead(200,{'content-type':name.endsWith('.js')?'text/javascript':'text/plain'})
  res.end(files.get(name))
 })
 let browser
 try{
  await new Promise((resolve,reject)=>server.once('error',reject).listen(0,'127.0.0.1',resolve))
  browser=await chromium.launch({executablePath,headless:true,ignoreDefaultArgs:['--disable-gpu']})
  const page=await browser.newPage()
  page.on('console',m=>{if(m.type()==='log'||m.type()==='error')console.log(m.text())})
  await page.goto('http://127.0.0.1:'+server.address().port+'/')
  await page.addScriptTag({content:'globalThis.measure='+measure.toString()})
  const rows=await page.evaluate(runBrowser,jobs)
  for(const {job,duration} of jobs){
   const group=rows.filter(r=>r.job===job)
   assert.equal(group.length,duration*10+4)
   assert.equal(group.at(-1).time_s,duration)
   assert.equal(group[0].escaped_grains,0)
   assert.equal(group[0].max_speed_m_s,0)
  }
  const keys=Object.keys(rows[0])
  const text=[keys.join(',')+',wgsl_sha256',...rows.map(r=>keys.map(k=>r[k]).join(',')+','+hash)].join('\n')+'\n'
  fs.mkdirSync(path.dirname(csv),{recursive:true})
  fs.writeFileSync(csv,text)
  console.log(csv,rows.length,'snapshots')
 }finally{
  await browser?.close()
  server.close()
 }
}
main().catch(e=>{console.error(e);process.exitCode=1})
