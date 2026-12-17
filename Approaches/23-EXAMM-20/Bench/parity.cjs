// Frozen-model inference only. Execute both runtime WGSL exports in Edge.
const path=require('node:path'),fs=require('node:fs')
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||path.join(require('node:os').homedir(),'.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright'))
const web=path.resolve(process.env.SIFT_WEB||path.join(__dirname,'../../../../SiftWeb/public'))
const root=path.resolve(process.argv[2])
async function test(){
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_EXECUTABLE||path.join(process.env['ProgramFiles(x86)'],'Microsoft/Edge/Application/msedge.exe'),headless:true,ignoreDefaultArgs:['--disable-gpu']})
 const server=require('node:http').createServer((req,res)=>res.end('ok'))
 await new Promise(r=>server.listen(0,'127.0.0.1',r))
 try{
 const p=await browser.newPage()
 await p.goto('http://127.0.0.1:'+server.address().port)
 await p.evaluate(async()=>{window.d=await(await navigator.gpu.requestAdapter()).requestDevice()})
 const results={}
 for(const model of ['auger20','game20','auger20fast']){
   const v=20,L=16,n=16*L
   const read=f=>Array.from(new Float32Array(Uint8Array.from(fs.readFileSync(path.join(root,'D3D',String(v),f+'.bin'))).buffer))
   const code=fs.readFileSync(path.join(web,'solver',model+'.wgsl'),'utf8')
   const replay=code+`
struct InputRow { x:vec4f, y:vec4f, z:vec4f }
@group(1) @binding(0) var<storage,read> rows:array<InputRow>;
@group(1) @binding(1) var<storage,read_write> pred:array<vec4f>;
@compute @workgroup_size(16) fn Verify(@builtin(global_invocation_id) id:vec3u){
 var h=vec4f();
 for(var t=0u;t<${L}u;t++){
   let idx=id.x*${L}u+t;let r=rows[idx];
   let a=response20(r.x,r.y,vec4f(r.z.xyz,h.x));h.x=a.h;pred[idx]=a.law;
 }
}`
   const measured=await p.evaluate(async ({code,x,n})=>{
     d.pushErrorScope('validation')
     const module=d.createShaderModule({code})
     const errors=(await module.getCompilationInfo()).messages.filter(m=>m.type==='error')
     if(errors.length)throw Error(errors.map(e=>e.message+' at '+e.lineNum).join('\n'))
     const pipe=await d.createComputePipelineAsync({layout:'auto',compute:{module,entryPoint:'Verify'}})
     const b=(size,usage)=>d.createBuffer({size,usage})
     const input=b(n*48,GPUBufferUsage.COPY_DST|GPUBufferUsage.STORAGE)
     const output=b(n*16,GPUBufferUsage.COPY_SRC|GPUBufferUsage.STORAGE)
     const read=b(n*16,GPUBufferUsage.MAP_READ|GPUBufferUsage.COPY_DST)
     d.queue.writeBuffer(input,0,new Float32Array(x))
     const enc=d.createCommandEncoder(),pass=enc.beginComputePass()
     pass.setPipeline(pipe)
     pass.setBindGroup(0,d.createBindGroup({layout:pipe.getBindGroupLayout(0),entries:[]}))
     pass.setBindGroup(1,d.createBindGroup({layout:pipe.getBindGroupLayout(1),entries:[input,output].map((buffer,binding)=>({binding,resource:{buffer}}))}))
     pass.dispatchWorkgroups(1);pass.end()
     enc.copyBufferToBuffer(output,0,read,0,n*16);d.queue.submit([enc.finish()])
     const err=await d.popErrorScope();if(err)throw Error(err.message)
     await read.mapAsync(GPUMapMode.READ)
     const values=Array.from(new Float32Array(read.getMappedRange()))
     read.unmap();input.destroy();output.destroy();read.destroy()
     return values
   },{code:replay,x:read('input'),n})
   const expected=read('expected')
   const max=Math.max(...expected.map((e,i)=>Math.abs(e-measured[i])))
   if(!(max<1e-4))throw Error(model+' max abs '+max)
   results[model]={max_error:max,steps:L,sequences:16}
   console.log(model,max)
 }
 fs.writeFileSync(path.join(root,'web-parity.json'),JSON.stringify(results,null,2)+'\n')
 }finally{await browser.close();server.close()}
}
test().catch(e=>{console.error(e);process.exitCode=1})
