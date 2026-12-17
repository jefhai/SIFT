"""Reuse the frozen 17 fixtures and thresholds for a separately identified solver."""
from pathlib import Path
import sys,os,subprocess,json,hashlib,argparse,shutil
import tempfile
here=Path(__file__).resolve().parent
tools=here.parents[2]/'Tools/WebGPU'
prior=here.parents[1]/'20-EXAMM-17'
parser=argparse.ArgumentParser()
parser.add_argument('directory',type=Path)
parser.add_argument('--model',choices=['19','20'],default='20')
parser.add_argument('--web',type=Path,default=Path(os.environ.get('SIFT_WEB',here.parents[3]/'SiftWeb/public')))
parser.add_argument('--quick',action='store_true',help='Only the four-second pile fixtures')
parser.add_argument('--check',action='store_true')
parser.add_argument('--fast',action='store_true',help='EXAMM-20 with automatic release refinement')
args=parser.parse_args()
if args.fast and args.model!='20':parser.error('Fast is available only on EXAMM-20')
hz=420 if args.fast else 1200
out=args.directory.resolve()
web=args.web.resolve()
out.mkdir(exist_ok=True,parents=True)
temp=tempfile.TemporaryDirectory() if args.check else None
scratch=Path(temp.name) if temp else out/'raw'
scratch.mkdir(exist_ok=True)
v=args.model
env=dict(os.environ,SIFT_WEB=str(web),SIFT_GPU=str(scratch),PYTHON=sys.executable,SIFT_SCORE_CSV=str(out/'gpu.csv'),
    SIFT_IMPACT_CSV=str(out/'impact.csv'),SIFT_BED_CSV=str(out/'bed.csv'))
if not args.check:
    for name in (['bench'] if args.quick else ['bench','impacts','bed']):
        s=(tools/(name+'17.cjs')).read_text()
        if name=='bench':
            starts=s.index('const ref=path.resolve(')
            s=s[:starts]+'const ref='+json.dumps(str(prior/'Reference'))+s[s.index('\n',starts):]
        for token in ['auger17','Auger17','17-bare','17-mat']:
            s=s.replace(token,token.replace('17',v))
        if name=='bed':
            s=s.replace(f"['auger.js','auger{v}.js'",f"['auger.js','auger17.js','auger{v}.js'")
            s=s.replace('const {createAuger'+v+'}', 'const {createAuger'+v+',spatialOrder}').replace('augerSeed(n,weights)','spatialOrder(augerSeed(n,weights))')
        if args.fast:
            line,=[x for x in s.splitlines() if 'const sim=await create' in x]
            assert line.endswith(',true)')
            s=s.replace(line,line[:-1]+',true)')
            s=s.replace('auger20.wgsl','auger20fast.wgsl').replace("shader='solver/'+code+'.wgsl'","shader='solver/'+code+'fast.wgsl'")
            s=s.replace('hz=1200,','hz='+str(hz)+',').replace('30 substeps',str(hz/40)+' mean substeps')
            if name=='impacts':
                s=s.replace('tick<900',f'tick<{hz*3//4}').replace('1200 Hz',str(hz)+' Hz')
                # One nominal interval per sample. Two half steps during the first 250 ms.
                s=s.replace('const n=(height?tick>=150&&tick<390:tick<60)?1:30','const n=1')
                s=s.replace('n/1200','n/'+str(hz)).replace('Exact 420 Hz','420 Hz sample')
                # The release uses two physical updates per nominal interval.
                # End the compute pass after Advance so that velocity just before
                # and after impact is sampled without an extra gravity increment.
                # Replay every original dispatch, pipeline and parameter offset.
                start=s.index('   sim.step(enc,n/420')
                end=s.index('   d.queue.submit',start)
                s=s[:start]+"""   let dispatches=0,pass
   const recorded={beginComputePass(){
    return {
     setBindGroup(...a){pass??=enc.beginComputePass();pass.setBindGroup(...a)},
     setPipeline(p){pass.setPipeline(p)},
     dispatchWorkgroups(...a){
      pass.dispatchWorkgroups(...a)
      if(++dispatches%7!==0)return
      pass.end();pass=null
      enc.copyBufferToBuffer(sim.positions,0,read,64*stamps.length,16)
      enc.copyBufferToBuffer(sim.state,0,read,64*stamps.length+16,48)
      stamps.push(stamps.length+1)
     },
     end(){if(pass)throw Error('Unfinished physical update')}
    }
   }}
   sim.step(recorded,n/420,0,profile,mat)
   if(dispatches!==(tick<105?14:7)||sim.totalSteps!==stamps.length)throw Error('Unexpected step count')
   tick+=n
"""+s[end:]
                s=s.replace('gpu,edge:browser.version(),wgsl_sha256,','gpu,release_hz:840,nominal_hz:420,release_seconds:.25,edge:browser.version(),wgsl_sha256,')
            if name=='bed':s=s.replace('tick:frame*30','tick:Math.floor(frame*'+str(hz)+'/40),physical_updates:sim.totalSteps')
        # The original --17 flag selects the multi-contact fixture group.
        path=scratch/(name+v+'.cjs')
        path.write_text(s,encoding='utf8')
        with (scratch/(name+'.log')).open('w') as log:
            subprocess.run(['node',path,*(['--quick' if args.quick else '--17'] if name=='bench' else [])],env=env,stdout=log,check=True)
        print('Completed',name,flush=True)
    if args.quick:
        for surface in ['bare','mat']:shutil.copyfile(scratch/'quick'/f'{v}-{surface}.json',out/f'{v}-{surface}.json')
        sys.exit()
    for name in ['impact-info','%s-bare'%v,'%s-mat'%v]:
        shutil.copyfile(scratch/(name+'.json'),out/(name+'.json'))
    shader='solver/auger'+v+('fast' if args.fast else '')+'.wgsl'
    assert json.loads((out/(v+'-bare.json')).read_text())['hashes'][shader]==hashlib.sha256((web/shader).read_bytes()).hexdigest()
# Dispatch the same scoring program with only its model filter and root set.
s=(prior/'check.py').read_text().replace("r['model'] == 'EXAMM-17'","r['model'] == 'EXAMM-"+v+"'")
s=s.replace('root = Path(__file__).resolve().parent','root = Path('+repr(str(prior))+')')
scorer=scratch/'score.py'
scorer.write_text(s)
proc=subprocess.run([sys.executable,'-B',scorer,'--results',out],text=True,capture_output=True)
if proc.stderr:print(proc.stderr,file=sys.stderr)
(out/'checks.txt').write_text(proc.stdout)
print(proc.stdout)
sys.exit(proc.returncode)
