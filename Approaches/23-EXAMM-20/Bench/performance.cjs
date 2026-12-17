// Fixed physical time per frame. Record work and duration separately. Hardware timestamps exclude JS, queue waits and rendering.
'use strict'
const fs=require('node:fs'),path=require('node:path'),os=require('node:os')
const {createHash}=require('node:crypto'),{createServer}=require('node:http')
const env=process.env
const {chromium}=require(env.PLAYWRIGHT_MODULE||path.join(os.homedir(),'.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright'))
const web=path.resolve(env.SIFT_WEB||path.join(__dirname,'../../../../SiftWeb/public'))
const hash=b=>createHash('sha256').update(b).digest('hex')
async function profile({models,counts,trials,frames}){
 const adapter=await navigator.gpu?.requestAdapter({powerPreference:'high-performance'})
 if(!adapter||adapter.info.isFallbackAdapter||!adapter.features.has('timestamp-query'))throw Error('A hardware WebGPU device with timestamp-query is required')
 const d=await adapter.requestDevice({requiredFeatures:['timestamp-query']})
 const errors=[]
 d.onuncapturederror=e=>errors.push(e.error.message)
 const {defaults}=await import('./auger-ui.js')
 const {weights,materials,mat}=defaults(),rpm=150
 const rows=[],profiles=[],seeds={}
 const stamp=d.createQuerySet({type:'timestamp',count:512})
 const resolve=d.createBuffer({size:4096,usage:GPUBufferUsage.QUERY_RESOLVE|GPUBufferUsage.COPY_SRC})
 const read=d.createBuffer({size:4096,usage:GPUBufferUsage.MAP_READ|GPUBufferUsage.COPY_DST})
 const start=(enc,i)=>enc.beginComputePass({timestampWrites:{querySet:stamp,beginningOfPassWriteIndex:i*2,endOfPassWriteIndex:i*2+1}})
 async function measure(sim,profile){
  let n=0
  const enc=d.createCommandEncoder()
  const proxy={beginComputePass(){
   if(!profile)return start(enc,n++)
   let group,offset,pipeline
   return {setBindGroup(i,g,o){group=g;offset=o},setPipeline(p){pipeline=p},
    dispatchWorkgroups(blocks){
     const pass=start(enc,n++);pass.setPipeline(pipeline);pass.setBindGroup(0,group,offset);pass.dispatchWorkgroups(blocks);pass.end()
    },end(){}}
  }}
  const t=performance.now()
  sim.step(proxy,1/60,rpm,materials,mat)
  enc.resolveQuerySet(stamp,0,2*n,resolve,0)
  enc.copyBufferToBuffer(resolve,0,read,0,16*n)
  d.queue.submit([enc.finish()])
  await read.mapAsync(GPUMapMode.READ)
  const wall=performance.now()-t
  const times=new BigUint64Array(read.getMappedRange())
  const ms=Array.from({length:n},(_,i)=>Number(times[2*i+1]-times[2*i])*1e-6)
  read.unmap()
  if(errors.length||ms.some(x=>!Number.isFinite(x)||x<0)||!ms.some(x=>x>0))throw Error('Invalid timestamps '+errors)
  return {ms,wall}
 }
 for(const count of counts){
  for(let trial=0;trial<trials;trial++)for(const model of trial%2?[...models].reverse():models){
   const fast=model==='20fast',id=fast?20:model
   const api=await import('./auger'+id+'.js')
   const sim=await api['createAuger'+id](d,count,weights,false,fast)
   const copy=d.createBuffer({size:16*count,usage:GPUBufferUsage.COPY_DST|GPUBufferUsage.MAP_READ})
   async function positionDigest(){
    const enc=d.createCommandEncoder();enc.copyBufferToBuffer(sim.positions,0,copy,0,16*count)
    d.queue.submit([enc.finish()]);await copy.mapAsync(GPUMapMode.READ)
    const p=new Float32Array(copy.getMappedRange())
    for(let i=0;i<count;i++)if(!(p[i*4+3]>0)||!Number.isFinite(p[4*i]+p[4*i+1]+p[4*i+2]))throw Error('Invalid grain '+i)
    const data=p.slice();copy.unmap()
    // Hash the entire unordered multiset, including the radius at each centre.
    const indices=Uint32Array.from({length:count},(_,i)=>i)
    indices.sort((i,j)=>data[4*i]-data[4*j]||data[4*i+1]-data[4*j+1]||data[4*i+2]-data[4*j+2]||data[4*i+3]-data[4*j+3])
    const ordered=new Float32Array(count*4)
    for(let i=0;i<count;i++)for(let a=0;a<4;a++)ordered[4*i+a]=data[4*indices[i]+a]
    return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',ordered))).join('-')
   }
   const seed=await positionDigest()
   if(seeds[count]&&seeds[count]!==seed)throw Error('Different initial conditions')
   seeds[count]=seed
   for(let j=0;j<16;j++)await measure(sim,false)
   for(let j=0;j<frames;j++){
    const {ms,wall}=await measure(sim,false)
    if(ms.length!==1)throw Error('Unexpected pass count')
    rows.push({model,count,trial,frame:j,gpu_ms:ms[0],wall_ms:wall})
   }
   const {ms}=await measure(sim,true)
   const k=ms.length/(fast?7:20)
   if(!Number.isInteger(k)||k!==(model===19?9:7))throw Error('Substep count changed')
   const phases=[0,0,0,0]
   ms.forEach((x,i)=>{const j=i%k;phases[j===k-1?3:Math.min(j,2)]+=x})
   profiles.push({model,count,trial,ticks:fast?7:20,passes:k-3,bin:phases[0],gather:phases[1],relax:phases[2],advance:phases[3]})
   if(seed===await positionDigest())throw Error('Static output')
   copy.destroy();sim.destroy()
  }
 }
 if(errors.length)throw Error(errors)
 d.destroy()
 return {hardware:[adapter.info.vendor,adapter.info.architecture],frames,trials,seeds,rows,profiles}
}
async function main(){
 const target=path.resolve(process.argv[2]||path.join(__dirname,'../Results'))
 fs.mkdirSync(target,{recursive:true})
 const models=(env.SIFT_MODELS||'19,20,20fast').split(',').map(v=>v==='20fast'?v:Number(v))
 const counts=(env.SIFT_COUNTS||'120000,300000').split(',').map(Number)
 const trials=Number(env.SIFT_TRIALS||4),frames=Number(env.SIFT_FRAMES||30)
 const files=new Map(),hashes={}
 for(const file of ['auger-ui.js','auger.js','auger-seed.js','solver/auger20fast.wgsl',...new Set([17,...models,19,20].flatMap(m=>['auger'+m+'.js','solver/auger'+m+'.wgsl']))]){
  if(!fs.existsSync(path.join(web,file)))continue
  const data=fs.readFileSync(path.join(web,file));files.set('/'+file,data);hashes[file]=hash(data)
 }
 const server=createServer((req,res)=>{
  const u=req.url.split('?')[0]
  if(u==='/')return res.end('<!doctype html><title>Fixed work GPU benchmark</title>')
  if(!files.has(u)){res.writeHead(404);return res.end()}
  res.setHeader('Content-Type',u.endsWith('.js')?'text/javascript':'text/plain');res.end(files.get(u))
 })
 await new Promise(r=>server.listen(0,'127.0.0.1',r))
 let browser
 try{
  browser=await chromium.launch({executablePath:env.CHROMIUM_EXECUTABLE||path.join(env['ProgramFiles(x86)'],'Microsoft/Edge/Application/msedge.exe'),headless:true,ignoreDefaultArgs:['--disable-gpu']})
  const page=await browser.newPage()
  await page.goto('http://127.0.0.1:'+server.address().port)
  const raw=await page.evaluate(profile,{models,counts,trials,frames})
  const q=(a,p)=>a.sort((a,b)=>a-b)[Math.ceil(a.length*p)-1]
  const summary=[]
  for(const count of counts)for(const model of models){
   const key=r=>r.count===count&&r.model===model
   const rows=raw.rows.filter(key),gpu=rows.map(r=>r.gpu_ms)
   const stage=raw.profiles.filter(key)
   const median=q(gpu,.5)
   const stage_ms=Object.fromEntries(['bin','gather','relax','advance'].map(k=>[k,q(stage.map(r=>r[k]),.5)]))
   summary.push({model,count,median_ms:median,p95_ms:q(gpu,.95),solver_fps:1000/median,wall_ms:q(rows.map(r=>r.wall_ms),.5),...stage_ms})
  }
  console.table(summary)
  fs.writeFileSync(path.join(target,'performance.json'),JSON.stringify({edge:browser.version(),hashes,...raw,summary},null,2)+'\n')
 }finally{await browser?.close();server.close()}
}
main().catch(err=>{console.error(err);process.exitCode=1})
