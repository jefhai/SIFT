"""Audit the frozen deployment and matched controls against withheld trajectories."""
import csv, sys, json, re, subprocess, tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'Teacher'))
from Fit import *

EV=ROOT/'Evolution'
def save(path,rows):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def audit(exe,compiler,dest,winners,teacher):
    dest.mkdir(parents=True,exist_ok=False)
    info=json.loads((winners/'Small/winner.json').read_text())
    label=info['arm']+'-'+str(info['seed'])
    controls=json.loads((teacher/'training.json').read_text())
    for name,folder in [(label,winners/label),('Small',winners/'Small')]:
        assert digest(folder/'winner.bin')==info['sha256'] and digest(folder/'Genome.hlsl')==info['shader']
    for name,stats in controls.items():
        assert stats['sha256']==digest(teacher/(name+'.pt'))
    assert info['data_manifest']==digest(DATA/'manifest.csv')
    samples=load('test')
    cases=read_csv(DATA/'manifest.csv')
    families={c['folder']:c['family'] for c in cases if c['split']=='test'}
    keys=np.array([f for f,_,_,x,*_ in samples for _ in x])
    results=[]
    local=[]
    latent={}
    def record(name,arr):
        latent[name]=arr
        results.append(dict(model=name,**metrics(samples,arr)))
        for f in sorted(set(keys)):
            subset=[r for r in samples if r[0]==f]
            local.append(dict(model=name,folder=f,family=families[f],**metrics(subset,arr[keys==f])))
    record('Analytical',np.zeros((len(keys),2)))
    for name in controls:
        record(name,predict(restore(teacher/(name+'.pt')),samples))
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        work=Path(tmp)
        write_dataset(work/'test.txt',samples)
        for name in [arm+'-'+str(seed) for arm in ['DEM','Blend'] for seed in SEEDS]:
            folder=winners/name
            info=json.loads((folder/'winner.json').read_text())
            assert digest(folder/'winner.bin')==info['sha256']
            subprocess.run([exe,'--audit',folder/'winner.bin','test.txt','out.csv','audit.hlsl'],check=True,cwd=work)
            assert digest(work/'audit.hlsl')==info['shader']==digest(folder/'Genome.hlsl')
            record(name,np.loadtxt(work/'out.csv',delimiter=',',skiprows=1))
        code=(winners/'Small/Genome.hlsl').read_text().replace('inout float2 hidden','float2& hidden')
        code=re.sub(r'(?<![\w.])(\d+\.\d*|\.\d+)([eE][-+]?\d+)?(?![\w.])',r'\1\2f',code)
        (work/'Replay.inc').write_text(code)
        subprocess.run([compiler,'-I.',EV/'Rollout.cpp','-std=c++20','-O2','-static','-o','Rollout.exe'],check=True,cwd=work)
        subprocess.run([work/'Rollout.exe',DATA,dest/'rollouts.csv'],check=True,cwd=work)
        subprocess.run([work/'Rollout.exe',DATA,dest/'stabilized.csv','--stabilized'],check=True,cwd=work)
        subprocess.run([compiler,'-I.',EV/'Replay.cpp','-std=c++20','-O2','-static','-o','Replay.exe'],check=True,cwd=work)
        subprocess.run([work/'Replay.exe','test.txt','cpu.txt'],check=True,cwd=work)
        cpu=np.loadtxt(work/'cpu.txt')
        reference=1+latent[label]*[.35,.50]
        parity=dict(winner=label,steps=len(keys),float_max_abs_scale=float(np.abs(cpu[:,:2]-reference).max()),
                    packed_max_abs_scale=float(np.abs(cpu[:,2:]-reference).max()))
        assert parity['float_max_abs_scale']<.0001
        print(parity)
        record('Deployed-FP16-state',(cpu[:,2:]-1)/[.35,.50])
        (dest/'parity.json').write_text(json.dumps(parity,indent=2)+'\n')
    save(dest/'heldout.csv',results)
    save(dest/'cases.csv',local)

if __name__=='__main__':
    audit(Path(sys.argv[1]).resolve(),sys.argv[2],Path(sys.argv[3]).resolve(),
          Path(sys.argv[4]).resolve() if len(sys.argv)>4 else EV/'Winners',
          Path(sys.argv[5]).resolve() if len(sys.argv)>5 else ROOT/'Teacher')
