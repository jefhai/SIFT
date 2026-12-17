"""Reuse the frozen 17 fixtures and thresholds for a separately identified solver."""
from pathlib import Path
import sys,os,subprocess,json,hashlib,argparse,shutil
import tempfile
here=Path(__file__).resolve().parent
tools=here.parents[2]/'Tools/WebGPU'
prior=here.parents[1]/'20-EXAMM-17'
parser=argparse.ArgumentParser()
parser.add_argument('directory',type=Path)
parser.add_argument('--model',choices=['18','19'],default='19')
parser.add_argument('--web',type=Path,default=Path(os.environ.get('SIFT_WEB',here.parents[3]/'SiftWeb/public')))
parser.add_argument('--quick',action='store_true',help='Only the four-second pile fixtures')
parser.add_argument('--check',action='store_true')
args=parser.parse_args()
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
        if name=='bed' and v in ('18','19'):
            s=s.replace(f"['auger.js','auger{v}.js'",f"['auger.js','auger17.js','auger{v}.js'")
        if name=='bed' and v=='19':
            # Use the actual production charge layout for the auger checks.
            assert 'augerSeed(n,weights)' in s and 'const {createAuger19}' in s
            s=s.replace('const {createAuger19}', 'const {createAuger19,spatialOrder}').replace('augerSeed(n,weights)','spatialOrder(augerSeed(n,weights))')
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
    assert json.loads((out/(v+'-bare.json')).read_text())['hashes']['solver/auger'+v+'.wgsl']==hashlib.sha256((web/('solver/auger'+v+'.wgsl')).read_bytes()).hexdigest()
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
