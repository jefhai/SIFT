// Measure completed SIFT frames with real rendering, normal frame pacing and controls.
const fs=require('node:fs'),http=require('node:http'),path=require('node:path'),os=require('node:os')
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||path.join(os.homedir(),'.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright'))
const root=path.resolve(process.env.SIFT_WEB||path.join(__dirname,'../../../../SiftWeb/public'))
const fixed=process.argv.includes("--fixed")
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
   const {Auger}=await import('./auger-ui.js?v=45')
   const original=Auger.prototype.step,submit=GPUQueue.prototype.submit
   let next
   window.samples=[]
   Auger.prototype.step=function(...args){
    const phi=this.sim.phase
    if(fixed)args[1]=1/60 // same twenty ticks for both models
    original.apply(this,args)
    if(this.settings.model==='examm'+v&&this.sim.count===count){
     next={ticks:Math.round(((1+this.sim.phase-phi)%1)*72000/this.settings.rpm),rpm:this.settings.rpm}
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
   await page.selectOption('#augerModel','examm'+v)
   await page.waitForFunction(v=>document.querySelector('#augerModel')?.value==='examm'+v&&document.querySelector('#wait').hidden,v)
  }
  if(count!==120000)await page.selectOption('#augerCount',String(count))
  await page.waitForFunction(()=>samples.length>=57)
  const values=await page.evaluate(()=>samples.slice(16,57))
  if(errors.length||values.some(s=>s.rpm!==150||s.ticks<0||s.ticks>30||(fixed&&s.ticks!==20)))throw Error('Invalid frame trace '+JSON.stringify(errors))
  const seconds=(values.at(-1).ms-values[0].ms)/1000
  const ticks=values.slice(1).reduce((s,a)=>s+a.ticks,0)
  return {model:v,count,trial,fps:40/seconds,sim_ms_per_second:ticks/1.2/seconds,ticks,seconds,values}
 }finally{await page.close()}
}
async function run(){
 await new Promise(r=>server.listen(0,'127.0.0.1',r))
 let b
 try{
  b=await chromium.launch({executablePath:process.env.CHROMIUM_EXECUTABLE||path.join(process.env['ProgramFiles(x86)'],'Microsoft/Edge/Application/msedge.exe'),headless:true,ignoreDefaultArgs:['--disable-gpu'],args:['--disable-background-timer-throttling']})
  const rows=[]
  fs.mkdirSync(out,{recursive:true})
  for(const n of [120000,300000])for(const i of [0,1])for(const v of i?[19,18]:[18,19]){
   const row=await trial(b,v,n,i)
   console.log(v,n,i,row.fps.toFixed(2),row.sim_ms_per_second.toFixed(2))
   rows.push(row)
   fs.writeFileSync(path.join(out,fixed?'fixed-frames.json':'frames.json'),JSON.stringify({browser:b.version(),width:1366,height:768,rows},null,2)+'\n')
  }
 }finally{await b?.close();server.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1})
