"""Fit two Sand readouts on original training scenes and select on validation only."""
from pathlib import Path
from statistics import fmean,median
import argparse, csv, json, subprocess, time
import numpy as np

HERE = Path(__file__).resolve().parent
FIELDS="particles wall_ms gpu_ms rmse future first early final energy_error peak_ratio tail_ratio overlap pairs_per_particle outside".split()
TRAIN={2:48,3:20}
VALID={2:12,3:6}
class GPU:
    def __init__(self, folder, data, d, test=None, queue=None):
        self.d=d
        self.p=subprocess.Popen([folder/"Runner.exe",data,test if test else folder/"disabled",str(d),folder/f"seed{d}.tmp"]+([queue] if queue else []),
                              stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
        info=self.p.stdout.readline().strip()
        assert info.startswith("ready "),info
        self.adapter=info[6:]
    def run(self,split,i,h,w,stride=75,capture=-1):
        self.p.stdin.write(f"{split} {i} {h} {stride} "+" ".join(map(str,w))+f" {capture}\n")
        self.p.stdin.flush()
        line=self.p.stdout.readline().strip()
        if line=="unstable":
            return dict.fromkeys(FIELDS,1000.)
        vals=list(map(float,line.split()))
        if len(vals)!=len(FIELDS) or not np.isfinite(vals).all():
            raise ValueError(f"Invalid response {line!r} in {split} {self.d}D {i}")
        return dict(zip(FIELDS, vals))
    def finish(self):
        self.p.stdin.close()
        assert self.p.wait()==0

def initialize(data,d):
    # Fit the vertical intercept from coherent local motion in early training frames.
    # Take one median for each scene so large scenes cannot dominate the estimate.
    diameter=.0072 if d==2 else .0136
    offsets=[]
    for i in range(1,TRAIN[d]+1):
        p=data/"train"/f"D{d}-{i}.bin"
        _,idx,n,t=np.fromfile(p,dtype="<u4",count=4)
        assert idx==i and t==302
        xyz=np.fromfile(p,dtype="<f4",offset=16,count=8*int(n)*4).reshape(8,n,4)
        offsets.append(float(np.median(np.diff(xyz[:,:,1].astype(float),n=2,axis=0))/diameter))
    return [2, 1.,median(offsets),.965,.29 if d==2 else .205,
            .72,.34,.26,1.72, .35,.96,.24 if d==2 else .42,1.22,
            .85,.08,.018,.04, .086,-.12,.12,.07,-.17,.1,.08,-.07,
            .21,-.29,.55,-.15, .24,.12,.3,0.]

# Directly optimize the autoregressive GPU task. Keep stateful connections of
# the EXAMM core frozen. Mutate the readout and number of exchange layers.
def mutate(parent,d,rng,temp):
    sd=np.array([0,.0008,.00021,.034,.064, .19,.18,.10,.13,
        .125,.075,.12,.22,.17,.12,.026,.08]+[.18]*12+[.15,.13,.13,0])
    lo=np.array([1,.996,-.011,.86,.09, .12,-.08,.045,1.12,
        .08,.78,.015,.68,.42,-.33,-.02,-.08]+[-1.3]*12+[-.25,-.4,-.55,0])
    hi=np.array([3,1.001,-.003,1.09,.49 if d==2 else .32,1.03,.95,.82,1.84,
        .69,1.12,.71,2.1,1.35,.33,.15,.4]+[1.3]*12+[1.3,.4,.55,0])
    child=np.array(parent)+rng.normal(size=len(parent))*sd*temp*(rng.random(len(parent))<.54)
    if rng.random()<.28:child[0]+=rng.choice([-1,1])
    x=np.clip(child,lo,hi).tolist()
    x[0]=int(x[0])
    return x

def metrics(rows):
    m={k:fmean(item[k] for item in rows) for k in FIELDS}
    m['escaped']=fmean(min(1,item['outside']/max(item['particles'],1)) for item in rows)
    # Average losses over scenes. Cap cost's influence under transient GPU load.
    m['score']=(m['rmse']+.12*m['final']+.14*m['energy_error']+.07*m['overlap']
                +.16*m['escaped']+.035*min(1,m['tail_ratio'])+.004*min(.75,median(r['gpu_ms'] for r in rows)))
    return m

def sink(path,record):
    with path.open('a',newline='',encoding='utf8') as f:
        writer=csv.DictWriter(f,list(record),lineterminator='\n')
        if f.tell()==0:writer.writeheader()
        writer.writerow(record)

def evolve(g,data,out,seed):
    d=g.d
    rng=np.random.default_rng(seed)
    order=(rng.permutation(TRAIN[d])+1).tolist()
    start=initialize(data,d)
    parents=[start]
    proposed=[(0,start)]
    cursor=0
    for gen in range(1,10):
        steps=(96,120,144,180,210,240,270,300,300)[gen-1]
        count=4 if d==2 else 3
        batch=[order[(cursor+i)%len(order)] for i in range(count)]
        cursor+=count
        children=list(parents)
        if gen==1:
            # Explore distinct initial radii and transfer profiles.
            for radius,gain,drag,share in [(1.035,.37,.085,.89),(.925,.24,.10,.55)]:
                x=start.copy()
                x[3],x[4],x[11],x[5]=radius,gain*(.68 if d==3 else 1),drag,share
                children.append(x)
        while len(children)<6:
            parent=parents[int(rng.integers(len(parents)))]
            children.append(mutate(parent,d,rng,1.38-.073*gen))
        results=[]
        for i,w in enumerate(children):
            q=metrics([g.run('train',j,steps,w,max(1,steps//3)) for j in batch])
            rec=dict(dim=d,seed=seed,generation=gen,child=i,horizon=steps,scenes=' '.join(map(str,batch)),**q,
                     layers=w[0],weights=json.dumps(w[1:],separators=(',',':')))
            sink(out/'Search.csv',rec)
            results.append((q['score'],w))
        results.sort(key=lambda item:item[0])
        parents=[w for loss,w in results[:2]]
        print(d,seed,gen,steps,round(results[0][0],6),flush=True)
        if gen in (3,6,9):proposed.append((gen,parents[0]))
    return proposed

def fit(args,d):
    g=GPU(args.bin,args.data,d)
    out=args.out/f'D{d}'
    out.mkdir(parents=True,exist_ok=False)
    candidates=[]
    for seed in (14011,14029):
        for gen,w in evolve(g,args.data,out,seed):
            if gen==0 and candidates:continue
            candidates.append((seed,gen,w))
    ranking=[]
    for seed,gen,w in candidates:
        rows=[]
        for i in range(1,VALID[d]+1):
            row=g.run('valid',i,300,w,60)
            sink(out/'Validation.csv',dict(dim=d,seed=seed,generation=gen,scene=i,**row))
            rows.append(row)
        r=metrics(rows)
        sink(out/'Candidates.csv',dict(dim=d,seed=seed,generation=gen,**r,layers=w[0],weights=json.dumps(w[1:],separators=(',',':'))))
        ranking.append((r['score'],seed,gen,w))
    score,seed,gen,w=min(ranking)
    assert score<1
    best=dict(dim=d,adapter=g.adapter,seed=seed,generation=gen,validation_score=score,genome=w)
    (out/'Selected.json').write_text(json.dumps(best,indent=2)+'\n',encoding='utf8',newline='\n')
    print('selected',d,seed,gen,score,flush=True)
    g.finish()

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('bin','data','out'):p.add_argument(name,type=Path)
    p.add_argument('--dim',type=int,choices=(2,3))
    args=p.parse_args()
    for d in ([args.dim] if args.dim else (2,3)):fit(args,d)
