// Run with Node, Playwright, GPU-enabled Edge and Python + NumPy.
// SIFT_WEB overrides the public/ root. Use the same SIFT_GPU scratch directory
// for all runs that belong in one table. Both default to local paths.
// --16 and --17 can run separately. --quick benchmarks only 17 for four seconds
// in its own scratch folder. --score refreshes the table from completed runs.
'use strict'
const fs=require('node:fs'), path=require('node:path'), os=require('node:os')
const {spawnSync}=require('node:child_process')
const {createServer}=require('node:http')
const {createHash}=require('node:crypto')
const args=process.argv.slice(2)
if(args.length>1||args.some(a=>!['--16','--17','--quick','--score'].includes(a)))
 throw Error('Usage: node bench17.cjs [--16|--17|--quick|--score]')
const quick=args.includes('--quick')
const env=process.env
const web=path.resolve(env.SIFT_WEB||path.join(__dirname,'../../../SiftWeb/public'))
const ref=path.resolve(__dirname,'../../Approaches/20-EXAMM-17/Reference')
const output=path.resolve(env.SIFT_GPU||path.join(os.tmpdir(),'SIFT-EXAMM17','GPU'),quick?'quick':'')
const csv=env.SIFT_SCORE_CSV?path.resolve(env.SIFT_SCORE_CSV):path.resolve(quick?output:path.join(ref,'../Train/Native/Results'),'gpu.csv')
const variants=args.includes('--16')?['16-bare']:quick||args.includes('--17')?['17-bare','17-mat']:['16-bare','17-bare','17-mat']

const hash=bytes=>createHash('sha256').update(bytes).digest('hex')
const source=p=>fs.readFileSync(path.join(web,p),'utf8')
const replaceOnce=(s,key,replacement)=>{
 const a=s.split(key)
 if(a.length!==2)throw Error('Unexpected number of matches for '+key)
 return a.join(replacement)
}

// Probe-only changes to the archived JS driver. Leave its WGSL unmodified.
function legacy(){
 let s=source('auger.js')
 s=replaceOnce(s,'const seed=augerSeed(count,weights)','const seed=new Float32Array(count*4)')
 s=replaceOnce(s,'make(count*48)','const state=make(count*48,storage|GPUBufferUsage.COPY_SRC)')
 s=replaceOnce(s,'return {positions,count','return {positions,count,state,liveCount:count')
 return replaceOnce(s,'data[j]=count;','data[j]=this.liveCount;')
}
function filesFor(name){
 const code=name.startsWith('16')?'auger':'auger17'
 const js=code+'.js',shader='solver/'+code+'.wgsl'
 let wgsl=source(shader)
 // Same infinite plane as the independent DEM. Change only the contact ID.
 if(name==='17-mat')wgsl=replaceOnce(wgsl,/\bw\.key\s*=\s*1\.0\s*;/,'w.key=7.0;')
 return {'':'<!doctype html><title>SIFT heap benchmark</title>',
  [js]:code==='auger'?legacy():source(js),[shader]:wgsl,'auger-seed.js':source('auger-seed.js')}
}

// This function runs in the page. One snapshot is contiguous little-endian
// Float32 xyzr[n], then [v.xyzw, spin.xyzw, h.xyzw][n] in particle-ID order.
async function replay({old,batches,duration}){
 const adapter=await navigator.gpu?.requestAdapter({powerPreference:'high-performance'})
 if(!adapter||adapter.info?.isFallbackAdapter)throw Error('Hardware WebGPU unavailable')
 const device=await adapter.requestDevice()
 const errors=[]
 device.addEventListener('uncapturederror',e=>errors.push(e.error.message))
 device.lost.then(info=>{if(info.reason!=='destroyed')errors.push(info.message)})
 const create=old?(await import('./auger.js')).createAuger:(await import('./auger17.js')).createAuger17
 const profiles=[[.56,.448,.04,.20,36],[.38,.30,.015,.30,36],[.25,.18,.01,.35,48],
                 [.32,.24,.01,.40,70],[.42,.32,.025,.45,52],[.85,.7,.08,.05,14]]
 for(const fixture of ['cone','pour']){
  const cone=fixture==='cone',n=cone?7557:5043
  const sim=await create(device,n,[5,20,40,25,10],true)
  const read=device.createBuffer({size:64*n,usage:GPUBufferUsage.MAP_READ|GPUBufferUsage.COPY_DST})
  sim.liveCount=0
  function insert(batch){
   const p=new Float32Array(batch.length*4),v=new Float32Array(batch.length*12)
   batch.forEach((a,i)=>{
    p.set(a.slice(0,4),4*i)
    if(old)v.set(a.slice(4),12*i)
    else{
     // Transfer measured speed and spin, never legacy IDs or hidden memories.
     v.set(a.slice(4,7),12*i)
     v.set(a.slice(8,11),12*i+4)
    }
   })
   device.queue.writeBuffer(sim.positions,16*sim.liveCount,p)
   device.queue.writeBuffer(sim.state,48*sim.liveCount,v)
   sim.liveCount+=batch.length
  }
  function step(){
   const encoder=device.createCommandEncoder()
   sim.step(encoder,.025,0,old?[.56,.448,.68,.02]:profiles,false)
   device.queue.submit([encoder.finish()])
  }
  if(cone){
   const r=.0012,s=2*r+.000001,seed=[]
   for(let layer=0;layer<12;layer++){
    const h=layer*s*Math.sqrt(2/3)
    for(let row=-30;row<=30;row++){
     const z=(row+(layer%2)/3)*s*Math.sqrt(.75)
     for(let col=-25;col<=25;col++){
      const x=(col+((row+layer)&1)/2)*s
      if(Math.hypot(x,z)<.052-h/Math.tan(24*Math.PI/180))seed.push([2+x,h+r-.006,z,r])
     }
    }
   }
   insert(seed)
  }else{
   for(const batch of batches){
    if(batch.length)insert(batch)
    step() // Exactly 30 substeps after each batch, including the last.
   }
  }
  if(sim.liveCount!==n)throw Error('Unexpected fixture size')
  for(let frame=0;frame<=duration*40;frame++){
   if(frame)step()
   if(frame%20)continue
   const encoder=device.createCommandEncoder()
   encoder.copyBufferToBuffer(sim.positions,0,read,0,16*n)
   encoder.copyBufferToBuffer(sim.state,0,read,16*n,48*n)
   device.queue.submit([encoder.finish()])
   await read.mapAsync(GPUMapMode.READ)
   if(errors.length)throw Error(errors.join('\n'))
   const bytes=new Uint8Array(read.getMappedRange())
   let s=''
   for(let i=0;i<bytes.length;i+=16384)s+=String.fromCharCode(...bytes.subarray(i,i+16384))
   read.unmap()
   await snapshot(fixture,frame/20,btoa(s))
  }
  read.destroy()
  sim.destroy()
 }
 if(errors.length)throw Error(errors.join('\n'))
 device.destroy()
 const {vendor,architecture,device:id,description}=adapter.info||{}
 return {vendor,architecture,id,description}
}

async function capture(){
 const playwright=env.PLAYWRIGHT_MODULE||'playwright'
 const {chromium}=require(playwright)
 const executablePath=env.CHROMIUM_EXECUTABLE||path.join(env['ProgramFiles(x86)']||'C:/Program Files (x86)','Microsoft/Edge/Application/msedge.exe')
 const pour=fs.readFileSync(path.join(ref,'pour.json'))
 if(hash(pour)!=='da46d4efd160edcb3d5a9058eac15eeceaeefb8b7b5f75dbfc1780cc3b8247af')throw Error('Pour recording changed')
 const duration=quick?4:10, batches=JSON.parse(pour)
 const browser=await chromium.launch({executablePath,headless:true,ignoreDefaultArgs:['--disable-gpu'],
  args:['--no-first-run','--disable-background-timer-throttling']})
 try{
  for(const name of variants){
   const files=filesFor(name)
   const server=createServer((req,res)=>{
    const f=req.url.split('?')[0].slice(1)
    if(!Object.hasOwn(files,f))return res.writeHead(404).end()
    res.writeHead(200,{'content-type':f.endsWith('.js')?'text/javascript':f?'text/plain':'text/html'})
    res.end(files[f])
   })
   await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve))
   const page=await browser.newPage()
   try{
    const frames={cone:[],pour:[]}
    await page.exposeFunction('snapshot',(key,idx,s)=>{
     const data=Buffer.from(s,'base64')
     if(frames[key].length!==idx||data.length!==64*(key==='cone'?7557:5043))throw Error('Invalid readback')
     frames[key].push(data)
    })
    await page.goto('http://127.0.0.1:'+server.address().port+'/')
    const gpu=await page.evaluate(replay,{old:name==='16-bare',batches,duration})
    for(const [key,data] of Object.entries(frames)){
     if(data.length!==duration*2+1)throw Error('Incomplete '+key)
     fs.writeFileSync(path.join(output,name+'-'+key+'.f32'),Buffer.concat(data))
    }
    const hashes=Object.fromEntries(Object.entries(files).filter(([p])=>p).map(([p,v])=>[p,hash(v)]))
    fs.writeFileSync(path.join(output,name+'.json'),JSON.stringify({gpu,edge:browser.version(),hashes,duration},null,2))
    console.log(name,gpu.vendor,gpu.architecture,duration+' s per fixture',output)
   }finally{await page.close();server.close()}
  }
 }finally{await browser.close()}
}

function score(){

 const py=env.PYTHON||'python'
 const script=String.raw`
import csv,sys,numpy as np
from pathlib import Path
from run import cone,pour
from metrics import stats,ballistic_center
root,output,duration=Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3])
rows=[]
for key,batches in [("cone",cone()),("pour",pour())]:
    center=(2.,0.) if key=="cone" else ballistic_center(batches)
    init=np.concatenate(batches).astype(np.float32)
    n=len(init)
    for name in ["16-bare","17-bare","17-mat"]:
        file=root/(name+"-"+key+".f32")
        if not file.exists():continue
        model,surface=name.split("-")
        data=np.fromfile(file,"<f4").reshape(duration*2+1,16*n)
        for i,d in enumerate(data):
            p=d[:4*n].reshape(n,4)
            state=d[4*n:].reshape(n,12)
            if not np.array_equal(p[:,3],init[:,3]):raise ValueError("Radii changed")
            if key=="cone" and i==0 and not np.array_equal(p,init[:,:4]):raise ValueError("Incorrect cone")
            previous=data[i-2,:4*n].reshape(n,4) if i>=2 else None
            values=stats(p,state[:,:3],state[:,4:7],center,previous)
            rows.append(dict(case=key,surface=surface,model="EXAMM-"+model,hz=1200,kScale=1,t=i*.5,**values))
        print(key,name,rows[-1],flush=True)
if not rows:raise ValueError("No GPU snapshots to score")
output.parent.mkdir(parents=True,exist_ok=True)
with output.open("w",newline="") as f:
    table=csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator="\n")
    table.writeheader()
    table.writerows(rows)
`
 const proc=spawnSync(py,['-B','-c',script,output,csv,quick?'4':'10'],{cwd:ref,stdio:'inherit'})
 if(proc.error)throw proc.error
 if(proc.status!==0)throw Error('Scoring failed')
 console.log(csv)
}
async function main(){
 fs.mkdirSync(output,{recursive:true})
 if(!args.includes('--score'))await capture()
 score()
}
main().catch(e=>{console.error(e);process.exitCode=1})
