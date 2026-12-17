"""CPU-only native EXAMM search. Uses the same observations and labels as EXAMM-17."""
import csv, json, sys, shutil, subprocess, hashlib
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np
HERE=Path(__file__).resolve().parent
NATIVE=HERE.parents[1]/'NativeContacts'
sys.path.insert(0,str(NATIVE))
from launch import launch
from prepare import save,fixtures,pack17,SEED
from compile_cell import replay,compare,shader
from impact import impacts

def encode(a):
    # Only sensor inputs. Undo the monotone speed compression on the stored
    # input columns. No target, future impulse or solver ID enters these ratios.
    x=a.copy().astype(float)
    def speed(j,w):
        u=x[...,j]
        return w*u/(1-np.abs(u))
    v,slip,roll,last=[speed(i,w) for i,w in [(5,.1),(6,.04),(7,.04),(8,.02)]]
    pressure=np.maximum(last,np.maximum(v,0))+.0002
    shearScale=3.5*x[...,0]*pressure
    rollScale=2.5*(x[...,2]/6)*pressure
    x[...,9]=(slip-shearScale)/(slip+shearScale+1e-7)
    x[...,10]=(roll-rollScale)/(roll+rollScale+1e-7)
    # Same observables as 18. Center and rescale the input and regression
    # coordinates, without copying any coefficient into a prediction.
    x[...,3:5]=(x[...,3:5]-.5)*.60
    x[...,12]=(x[...,12]-.8)*2.
    x[...,13:15]*=.30
    x[...,3]*=.5
    x[...,13]*=.5
    return x
OFFSET=np.array([.5,.9,.5,.5])
SCALE=np.array([.5,.25,10/3,5/3])
def decode(raw):
    return np.clip(OFFSET+raw*SCALE,0.,1.)
def metrics(g,a,memory=True):
    out=replay(g,a,memory)
    err=decode(out)-decode(a[...,11:])
    return np.sqrt((err**2).mean(axis=(0,1)))
def prepare(work,base,cc):
    # Build against the isolated native engine and RNN object from the 17 study.
    out=work/'17'
    out.mkdir(parents=True)
    for f in ['Common.hpp','Graph.h']:shutil.copyfile(base/'17'/f,out/f)
    code=(NATIVE/'Search.cpp').read_text()
    old='net.hidden<=22&&net.levels<=6'
    assert old in code
    code=code.replace(old,'net.hidden<=7&&net.levels<=4&&net.parameters<=160')
    code=code.replace('.00008*net.parameters','.00105*net.parameters')
    (out/'Search.cpp').write_text(code)
    lib=base/'engine/libs'
    src=base/'engine/derived'
    link=['examm/libexamm_strategy.a','time_series/libexact_time_series.a','common/libexact_common.a','weights/libexact_weights.a','rnn/libexamm_nn.a']
    subprocess.run([cc,'-std=gnu++20','-O3','-DNDEBUG','-static','-include',NATIVE.parents[1]/'Research/EXAMM-pilot/WindowsCompat.h',
        '-I',src,'-I',src/'rnn','-I',out,out/'Search.cpp',base/'rnn.o','-Wl,--threads=1','-Wl,--start-group',
        *(lib/l for l in link),'-Wl,--end-group','-lpthread','-o',out/'EXAMM.exe'],check=True)
    d=work/'data/17'
    d.mkdir(parents=True)
    ds=base/'Impact/data/17'
    shutil.copyfile(ds/'schema.csv',d/'schema.csv')
    source=json.loads((NATIVE.parent/'20-EXAMM-17/Train/Native/impact-data.json').read_text())
    manifest={}
    for split in ['train','valid']:
        path=ds/(split+'.bin')
        assert hashlib.sha256(path.read_bytes()).hexdigest()==source[split]['sha256']
        obs=np.fromfile(path,'<f4').reshape(-1,16,15).transpose(1,0,2)
        a=encode(obs)
        if split=='valid':save(d,'held',a)
        extra=boundaries(207031 if split=='train' else 207033,9000 if split=='train' else 640)
        extra[...,13]*=1.020
        manifest[split]=save(d,split,np.concatenate((a,extra),axis=1))
    (d/'manifest.json').write_text(json.dumps(manifest,indent=2))

def boundaries(seed,n):
    a=impacts(seed,n)
    sign=np.where(np.arange(n)%2==0,1.,-1.)
    a[...,3]=(sign+1)*.5
    a[...,13]=sign
    return encode(a)

def evolve(work,i):
    seed=20021+i*37
    width=[4,5,6,7,5,6,7,6][i]
    folder=work/'Search'/str(seed)
    launch(work,17,folder,seed,width,280,4,384,192,.007)
    resume=folder/'winner.bin'
    for j,(epochs,lr) in enumerate([(5,.0013),(6,.00043),(6,.00014),(5,.00004),(5,.000009)]):
        dest=work/'Fit'/str(seed)/str(j)
        launch(work,17,dest,seed+500*(j+1),width,0,epochs,0,0,lr,resume)
        resume=dest/'winner.bin'

def rank(work):
    val=np.fromfile(work/'data/17/held.bin','<f4').reshape(-1,16,15).transpose(1,0,2)
    reference=metrics(compare(NATIVE.parent/'22-EXAMM-19/Train')[0],val)
    edge=boundaries(2012389,4000)
    goal=decode(edge[0,:,11:])[:,2]
    rows=[]
    for path in sorted((work/'Fit').glob('*/*/winner.bin')):
        g,delta=compare(path.parent)
        err=metrics(g,val)
        endpoint=np.abs(decode(replay(g,edge)[0])[:,2]-goal)
        score=float(np.mean(err/reference))*(1+.001*g['parameters'])
        rows.append([path.parent.relative_to(work).as_posix(),int((endpoint>=1e-5).sum()),score,g['parameters'],delta,*err])
    rows.sort(key=lambda r:(r[1],r[2]))
    assert len(rows)==40
    with (work/'validation.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow('run boundary_misses fitness parameters native_delta sliding rolling rebound recovery'.split());w.writerows(rows)
    print(rows[:2])

if __name__=='__main__':
    root=Path(sys.argv[1]).resolve()
    prepare(root,Path(sys.argv[2]).resolve(),sys.argv[3])
    with ThreadPoolExecutor(8) as pool:list(pool.map(lambda i:evolve(root,i),range(8)))
    rank(root)
