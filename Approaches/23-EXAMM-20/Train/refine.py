"""Native CPU EXAMM refit on mixed-frequency and settling sequences."""
from train import *
import prepare as physical

def samples(seed,n):
    saved=physical.DT
    try:
        physical.DT=1/420
        a=fixtures(seed,n)
        # A second population spans slow motion with persistent normal load.
        part=a[:,1::2]
        part[...,8:11]*=.04
        part[...,11]*=.7
        return encode(pack17(a))
    finally:
        physical.DT=saved

def fit(base,work):
    folder=work/'data/17'
    folder.mkdir(parents=True)
    (work/'17').mkdir()
    shutil.copyfile(base/'17/EXAMM.exe',work/'17/EXAMM.exe')
    shutil.copyfile(base/'data/17/schema.csv',folder/'schema.csv')
    manifest={}
    for split,seed,n,m in [('train',205101,8800,4100),('valid',205102,1100,450)]:
        normal=np.fromfile(base/'data/17'/(split+'.bin'),'<f4').reshape(-1,16,15).transpose(1,0,2)
        added=samples(seed,n)
        ends=boundaries(seed+1000,m)
        ends[...,13]*=1.012
        seq=np.concatenate((normal,added,ends),axis=1)
        manifest[split]=save(folder,split,seq)
    (work/'manifest.json').write_text(json.dumps(manifest,indent=2))
    starts=[NATIVE.parent/'22-EXAMM-19/Train',HERE,base/'Fit/20169/3',base/'Fit/20095/1']
    def job(i):
        resume=work/'17'/f'seed-{i}.bin'
        shutil.copyfile(starts[i%4]/'winner.bin',resume)
        for j,lr in enumerate(([.00015,.000043,.000012] if i<4 else [.00054,.00008,.000017])):
            dest=work/'Runs'/str(i)/str(j)
            launch(work,17,dest,205400+10*i+j,6,0,5,0,0,lr,resume)
            resume=dest/'winner.bin'
    with ThreadPoolExecutor(8) as pool:list(pool.map(job,range(8)))
    rank(base,work)

def rank(base,work):
    regular=np.fromfile(base/'data/17/held.bin','<f4').reshape(-1,16,15).transpose(1,0,2)
    low=samples(205203,2800)
    edge=boundaries(205204,4000)
    goal=decode(edge[0,:,11:])[:,2]
    prior=NATIVE.parent/'22-EXAMM-19/Train'
    def errors(g):
        return np.concatenate([metrics(g,regular),metrics(g,low)])
    reference=errors(compare(prior)[0])
    rows=[]
    for p in sorted((work/'Runs').glob('*/*/winner.bin')):
        g,delta=compare(p.parent)
        endpoint=np.abs(decode(replay(g,edge)[0])[:,2]-goal)
        err=errors(g)
        ratio=err/reference
        rows.append([p.parent.relative_to(work).as_posix(),int((endpoint>=1e-5).sum()),float(.60*ratio.mean()+.4*ratio.max()+.00007*g['parameters']),g['parameters'],delta,*err])
    rows.sort(key=lambda r:(r[1],r[2]))
    with (work/'rank.csv').open('w',newline='') as f:
        out=csv.writer(f)
        out.writerow('run misses score parameters native_error sliding rolling rebound recovery slow_sliding slow_rolling slow_rebound slow_recovery'.split())
        out.writerows(rows)
    print('baseline',reference,'best',rows[0],flush=True)

def promote(root):
 # Import the approach-specific freeze module, ahead of NativeContacts.
 sys.path.insert(0,str(HERE))
 import freeze as f
 fit=sys.modules[__name__]

 t=f.HERE
 row=next(csv.DictReader((root/'rank.csv').open()))
 src=root/row['run']
 assert int(row['misses'])==0 and int(row['parameters'])<=160
 first=t/'Initial'
 first.mkdir(exist_ok=True)
 for name in ['winner.bin','winner.json','reference.bin','audit.json','Cell.hlsl']:
    if not (first/name).exists():shutil.copyfile(t/name,first/name)
 for name in ['winner.bin','winner.json','reference.bin']:shutil.copyfile(src/name,t/name)
 dest=t/'Refit'
 dest.mkdir(exist_ok=True)
 for file in ['rank.csv','manifest.json']:shutil.copyfile(root/file,dest/file)
 for file in (root/'Runs').glob('*/*/*'):
    if file.suffix not in {'.log','.json'} or file.name=='winner.json':continue
    target=dest/file.relative_to(root)
    target.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(file,target)
 (t/'Cell.hlsl').write_text(f.emit(f.compare(t)[0]))
 report=f.audit(t)
 (t/'audit.json').write_text(json.dumps(report,indent=2)+'\n')
 data=fit.samples(205896,5000)
 result={k:f.metrics(f.compare(v)[0],data).tolist() for k,v in zip(['19','first','refit'],[NATIVE.parent/'22-EXAMM-19/Train',first,t])}
 (dest/'fresh420.json').write_text(json.dumps(result,indent=2)+'\n')
 print(result,report['fresh']['20'])

if __name__=='__main__':
    if sys.argv[1]=='--promote':
        promote(Path(sys.argv[2]).resolve())
    else:
        fit(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
