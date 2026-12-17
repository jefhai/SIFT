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
    x[...,3:5]-=.5
    x[...,13:15]*=.5
    return x
def metrics(g,a,memory=True,*,deployed=False):
    out=replay(g,a,memory)
    if deployed:out[...,2:]=np.clip(out[...,2:],-.5,.5)
    err=(out-a[...,11:])*np.array([.5,.5,1,1])
    return np.sqrt((err**2).mean(axis=(0,1)))
def score(g,a):
    x=metrics(g,a)
    return float((x*x)@[1,1.2,16,6]),x
def prepare(work,base,cc):
    # Build against the isolated native engine and RNN object from the 17 study.
    out=work/'17'
    out.mkdir(parents=True)
    for f in ['Common.hpp','Graph.h']:shutil.copyfile(base/'17'/f,out/f)
    code=(NATIVE/'Search.cpp').read_text()
    old='net.hidden<=22&&net.levels<=6'
    assert old in code
    code=code.replace(old,'net.hidden<=10&&net.levels<=4&&net.parameters<=224')
    code=code.replace('.00008*net.parameters','.00065*net.parameters')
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
        manifest[split]=save(d,split,encode(obs))
    (d/'manifest.json').write_text(json.dumps(manifest,indent=2))
def evolve(work,i):
    seed=18020+17*i
    width=[5,6,7,8,9,10,7,8][i]
    folder=work/'Search'/str(seed)
    launch(work,17,folder,seed,width,224,3,256,192,.009)
    resume=folder/'winner.bin'
    for j,(lr,epochs) in enumerate([(.002,4),(.00065,4),(.0002,4),(.000065,4)]):
        dest=work/'Fit'/str(seed)/str(j)
        launch(work,17,dest,seed+100*(j+1),width,0,epochs,0,0,lr,resume)
        resume=dest/'winner.bin'
def rank(work):
    a=np.fromfile(work/'data/17/valid.bin','<f4').reshape(-1,16,15).transpose(1,0,2)
    rows=[]
    for path in sorted((work/'Fit').glob('*/*/winner.bin')):
        g,delta=compare(path.parent)
        val,x=score(g,a)
        rows.append([path.parent.relative_to(work).as_posix(),val*(1+.0005*g['parameters']),val,g['parameters'],delta,*x])
    rows.sort(key=lambda r:r[1])
    assert len(rows)==32
    with (work/'validation.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow('run fitness loss parameters native_delta sliding rolling rebound recovery'.split());w.writerows(rows)
    print(rows[:3])
if __name__=='__main__':
    root=Path(sys.argv[1]).resolve()
    prepare(root,Path(sys.argv[2]).resolve(),sys.argv[3])
    with ThreadPoolExecutor(8) as pool:list(pool.map(lambda i:evolve(root,i),range(8)))
    rank(root)
