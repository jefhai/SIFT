"""Regression checks for EXAMM-19 export, response wiring and dataset identity."""
import argparse, csv, hashlib, json, os
from pathlib import Path
root=Path(__file__).resolve().parents[1]
unity=root.parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--web',type=Path,default=Path(os.environ.get('SIFT_WEB',unity.parent/'SiftWeb/public')))
parser.add_argument('--results',type=Path)
options=parser.parse_args()
web=options.web
net=root/'Train'
resources=unity/'Assets/Resources'
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path):return path.read_text(encoding='utf-8-sig')
def require(ok,msg):
    if not ok:raise RuntimeError(msg)
require(read(net/'Cell.hlsl')==read(resources/'Auger19Net.cginc'),'Unity cell differs from native export')
require(sha(net/'winner.bin')==json.loads(read(net/'audit.json'))['sha256'],'model checksum')
with (net/'validation.csv').open() as f:rank=list(csv.DictReader(f))
require(len(rank)==40 and min(rank,key=lambda r:float(r['fitness']))['run']=='Fit/19113/4','unexpected winner')
with (net/'bounds.csv').open() as f:bounds=list(csv.DictReader(f))
best=min(bounds,key=lambda r:(int(r['endpoint_failures']),float(r['mean_relative_rmse'])))
require(len(bounds)==24 and best['run']=='5/2' and int(best['endpoint_failures'])==0,'invalid endpoint selection')
logs=list((net/'Search').glob('*/candidates.csv'))
require(len(logs)==8 and all(len(read(f).splitlines())==321 for f in logs),'missing CPU search log')
for name in ('Auger19','Game19'):
    unity_path=resources/(name+'.compute')
    web_path=web/'solver'/(name.lower()+'.wgsl')
    for path in (unity_path,web_path):
        text=read(path).replace(':Edge=', '=')
        require(text.count('response19(x,y,obs)')==1,path)
        require(text.count('prop.w')==1 and '(prop.w-0.5)*0.3' in text,path)
        for term in ['(prop.y-prop.x)*net.law.x','prop.z*net.law.y','net.law.z*approach',
                     '1200.0*net.law.w','net.h','pairEdge=contact(id,activeSlot','c=contact(id,slot']:
            require(term in text,(path,term))
        require('response18(' not in text and 'response17(' not in text,path)
if options.results:
    out=options.results
    bench=json.loads(read(out/'performance.json'))
    for name,digest in bench['hashes'].items():
        require(sha(web/name)==digest,'source changed since timing '+name)
    for v in ['18','19']:
        digest=bench['hashes'][f'solver/auger{v}.wgsl']
        for test in ('impact','bed'):
            with (out/v/(test+'.csv')).open() as f:hashes={r['wgsl_sha256'] for r in csv.DictReader(f)}
            require(hashes=={digest},(v,test))
    for name in ('d3d','web-parity'):
        data=json.loads(read(out/(name+'.json')))
        for entry in ([data] if name=='d3d' else data.values()):
            require(entry['sequences']==16 and entry['steps']==16 and entry['max_error']<1e-4,name)
print('PASS | Native winner, two shader targets, four learned outputs and contact memory')
