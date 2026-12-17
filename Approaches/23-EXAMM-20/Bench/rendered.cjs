// Measure completed SIFT frames with real rendering, normal frame pacing and controls.
const fs=require('node:fs'),http=require('node:http'),path=require('node:path'),os=require('node:os')
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||path.join(os.homedir(),'.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright'))
const root=path.resolve(process.env.SIFT_WEB||path.join(__dirname,'../../../../SiftWeb/public'))
const endurance=process.argv.includes("--endurance")
const fixed=endurance||process.argv.includes("--fixed")
const out=path.resolve(process.argv[2]||path.join(__dirname,'../Results'))
const server=http.createServer((req,res)=>{
 const name=req.url.split('?')[0]
 const file=path.resolve(root,'.'+(name==='/'?'/index.html':name))
 if(!file.startsWith(root+path.sep)||!fs.statSync(file,{throwIfNoEntry:false})?.isFile()){res.writeHead(404);return res.end()}
 const mime={wav:'audio/wav',webp:'image/webp',js:'text/javascript',html:'text/html',css:'text/css',png:'image/png',svg:'image/svg+xml',wasm:'application/wasm'}
 res.setHeader('Content-Type',mime[path.extname(file).slice(1)]||'application/octet-stream')
 fs.createReadStream(file).pipe(res)
})
async function trial(browser,v,count,trial){
 const page=await browser.newPage({viewport:{width:1366,height:768},deviceScaleFactor:1})
 page.setDefaultTimeout(90000)
 const errors=[]
 page.on('pageerror',e=>errors.push(e.message))
 try{
  await page.goto('http://127.0.0.1:'+server.address().port)
  await page.locator('#start').click()
  await page.evaluate(async({v,count,fixed})=>{
   const {Auger}=await import('./auger-ui.js?v=46')
   const original=Auger.prototype.step,submit=GPUQueue.prototype.submit
   // The 1200 Hz development control is outside the product menu.
   if(v===20)Auger.prototype.controlRate=true
   const id=v==='20fast'?'examm20':'examm'+v
   let next
   window.samples=[]
   Auger.prototype.step=function(...args){
    const phi=this.sim.phase,steps=this.sim.totalSteps,started=performance.now()
    if(fixed)args[1]=1/60 // same elapsed simulation time
    original.apply(this,args)
    if(this.settings.model===id&&this.sim.count===count){
     const hz=this.sim.hz||1200
     next={hz,started,updates:steps==null?20:this.sim.totalSteps-steps,ticks:Math.round(((1+this.sim.phase-phi)%1)*hz*60/this.settings.rpm),rpm:this.settings.rpm}
    }
   }
   GPUQueue.prototype.submit=function(...args){
    submit.apply(this,args)
    if(next){
     const frame=next;next=null
     this.onSubmittedWorkDone().then(()=>samples.push({...frame,ms:performance.now()}))
    }
   }
  },{v,count,fixed})
  await page.locator('button[data-scene=auger]').click()
  await page.locator('#wait').waitFor({state:'hidden'})
  if(v!==17){
   const option=v==='20fast'?20:v
   await page.selectOption('#augerModel','examm'+option)
   await page.waitForFunction(v=>document.querySelector('#augerModel')?.value==='examm'+v&&document.querySelector('#wait').hidden,option)
  }
  if(count!==120000)await page.selectOption('#augerCount',String(count))
  const size=endurance?600:57
  await page.waitForFunction(size=>samples.length>=size,size)
  const values=await page.evaluate(size=>samples.slice(size===600?0:16,size),size)
  if(endurance)values.unshift({...values[0],ms:values[0].started,updates:0})
  if(fixed&&values.slice(1).some((s,i)=>s.updates!==(v==='20fast'?(endurance&&i<15?14:7):20)))throw Error('Unexpected physical step count')
  if(errors.length||values.some(s=>s.rpm!==150||s.ticks<0||s.ticks>30||(fixed&&s.ticks!==s.hz/60)))throw Error('Invalid frame trace '+JSON.stringify(errors))
  const seconds=(values.at(-1).ms-values[0].ms)/1000
  const ticks=values.slice(1).reduce((s,a)=>s+a.ticks,0)
  return {model:v,count,hz:values[0].hz,trial,fps:(values.length-1)/seconds,sim_ms_per_second:ticks*1000/values[0].hz/seconds,ticks,seconds,values}
 }finally{await page.close()}
}
async function run(){
 await new Promise(r=>server.listen(0,'127.0.0.1',r))
 let b
 try{
  b=await chromium.launch({executablePath:process.env.CHROMIUM_EXECUTABLE||path.join(process.env['ProgramFiles(x86)'],'Microsoft/Edge/Application/msedge.exe'),headless:true,ignoreDefaultArgs:['--disable-gpu'],args:['--disable-background-timer-throttling']})
  const rows=[]
  fs.mkdirSync(out,{recursive:true})
  for(const n of endurance?[300000]:[120000,300000])for(const i of endurance?[0]:[0,1])for(const v of endurance?['20fast']:i?['20fast',20,19]:[19,20,'20fast']){
   const row=await trial(b,v,n,i)
   console.log(v,n,i,row.fps.toFixed(2),row.sim_ms_per_second.toFixed(2))
   rows.push(row)
   fs.writeFileSync(path.join(out,endurance?'endurance.json':fixed?'fixed-frames.json':'frames.json'),JSON.stringify({browser:b.version(),width:1366,height:768,rows},null,2)+'\n')
  }
 }finally{await b?.close();server.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1})
