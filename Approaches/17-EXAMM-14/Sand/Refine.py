"""Refine Sand checkpoints and update an offline, read-only training dashboard."""
from Fit import *
import os
from statistics import fmean

GEN=20
POP=8
BATCH=5

class Status:
    def __init__(self,base,out,page):
        self.file=page/'Progress.js'
        self.out=out
        self.start=time.time()
        self.previous=0
        self.s=dict(hardware='RTX 5070 Ti',generations=GEN,done=0,total=GEN*(POP*BATCH*2+sum(VALID.values()))+130,
                    history=[],test=[],phase='Ready',activity='Starting refinement')
        for d in (2,3):
            ck=base/f'D{d}'
            selected=json.loads((ck/'Selected.json').read_text())
            self.s['hardware']=selected['adapter']
            with (ck/'Candidates.csv').open() as f:
                row=next(r for r in csv.DictReader(f) if int(r['seed'])==selected['seed'] and int(r['generation'])==selected['generation'])
            self.record(d,0,{k:float(row[k]) for k in (*FIELDS,'score')})
        self.update(True)
    def record(self,d,gen,r,test=False):
        self.s['test' if test else 'history'].append(dict(d=d,gen=gen,**{k:r[k] for k in ('rmse','energy_error','overlap','gpu_ms','score')}))
    def update(self,force=False):
        now=time.time()
        if not force and now-self.previous<1:return
        self.previous=now
        s=self.s
        s['time']=now
        s['elapsed']=now-self.start
        s['eta']=s['elapsed']*(s['total']-s['done'])/s['done'] if s['done']>30 and s['phase'] in ('Training','Testing') else 0
        temp=self.file.with_suffix('.part')
        temp.write_text('window.siftProgress('+json.dumps(s,allow_nan=False,separators=(',',':'))+');\n',encoding='utf8',newline='\n')
        for i in range(10):
            try:
                os.replace(temp,self.file)
                break
            except PermissionError:
                time.sleep(.04)
    def get(self,g,split,i,w,stride=60):
        capture=self.capture_generation if split=='valid' and i==1 else -1
        r=g.run(split,i,300,w,stride,capture)
        self.s['done']+=1
        self.update()
        return r

def train(args,status,d):
    out=args.out/f'D{d}'
    out.mkdir()
    seed=14100+d
    rng=np.random.default_rng(seed)
    base=json.loads((args.initial/f'D{d}'/'Selected.json').read_text())
    best=(base['validation_score'],0,base['genome'])
    parents=[base['genome'],initialize(args.data,d)]
    scenes=[]
    g=GPU(args.bin,args.data,d,queue=args.queue)
    try:
        if args.queue:g.run('valid',1,300,base['genome'],capture=0)
        for gen in range(1,GEN+1):
            status.s['activity']=f'{d}D-Sand · Generation {gen} of {GEN} · Training'
            if len(scenes)<BATCH:
                scenes+=list(map(int,rng.permutation(TRAIN[d])+1))
            ids=list(dict.fromkeys(scenes))[:BATCH]
            for i in ids:scenes.remove(i)
            children=parents.copy()
            while len(children)<POP:
                donor=parents[int(rng.integers(2))]
                if len(children)==7 and gen%3==0:donor=initialize(args.data,d)
                w=mutate(donor,d,rng,(1.6 if len(children)==6 else 1.0)*(1.35-.95*gen/GEN))
                children.append(w)
            ranking=[]
            for j,w in enumerate(children):
                met=metrics([status.get(g,'train',i,w) for i in ids])
                sink(out/'Search.csv',dict(dim=d,generation=gen,child=j,scenes=' '.join(map(str,ids)),**met,genome=json.dumps(w,separators=(',',':'))))
                ranking.append((met['score'],j))
            ranking.sort()
            parents=[children[j] for _,j in ranking[:2]]
            status.s['activity']=f'{d}D-Sand · Generation {gen} of {GEN} · Validation'
            status.capture_generation=gen
            rows=[]
            for i in range(1,VALID[d]+1):
                row=status.get(g,'valid',i,parents[0])
                sink(out/'Validation.csv',dict(dim=d,generation=gen,scene=i,**row))
                rows.append(row)
            result=metrics(rows)
            sink(out/'Candidates.csv',dict(dim=d,generation=gen,**result,genome=json.dumps(parents[0],separators=(',',':'))))
            if result['score']<best[0]:best=(result['score'],gen,parents[0])
            status.record(d,gen,result)
            status.update(True)
        score,gen,w=best
        (out/'Selected.json').write_text(json.dumps(dict(dim=d,seed=seed,generation=gen,validation_score=score,genome=w),indent=2)+'\n',encoding='utf8',newline='\n')
    finally:g.finish()

def test(args,status,d):
    ck=json.loads((args.out/f'D{d}'/'Selected.json').read_text())
    rows=[]
    g=GPU(args.bin,args.data,d,args.test)
    try:
        for i in range(1,(30 if d==2 else 100)+1):
            status.s['activity']=f'Frozen {d}D-Sand · Testing scene {i} of {30 if d==2 else 100}'
            r=status.get(g,'test',i,ck['genome'],1)
            if r['outside']==1000 and r['rmse']==1000:raise ValueError('Diverged on test')
            sink(args.out/'Test.csv',dict(dim=d,scene=i,generation=ck['generation'],**r))
            rows.append(r)
        status.record(d,ck['generation'],metrics(rows),True)
    finally:g.finish()

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('bin','data','test','initial','out','page'):p.add_argument(name,type=Path)
    p.add_argument("--no-previews",action="store_true")
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    from Preview import launch,close
    status=Status(args.initial,args.out,args.page)
    args.queue=None if args.no_previews else args.out/"queue"
    if args.queue:bg=launch(args.data,args.queue,args.page,"recorded")
    try:
        status.s['phase']='Training'
        for d in (2,3):train(args,status,d)
        status.s['phase']='Testing'
        for d in (2,3):test(args,status,d)
        assert status.s['done']==status.s['total']
        status.s.update(phase='Complete',activity='Training and held-out evaluation complete')
    except BaseException:
        status.s.update(phase='Stopped',activity='Run interrupted · see the training log')
        raise
    finally:
        status.update(True)
        if args.queue:close(args.queue,bg)
