"""Run a resumable, interleaved two-dimensional and three-dimensional EXAMM study."""
import argparse, ctypes, json, os, shutil, subprocess, sys, time, traceback
from pathlib import Path
os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import Data
from Fit import GPU, mutate, metrics, VALID
from Preview import publish

MARKS=(1,6,24,96)
TRAIN_STEPS=300
BATCH=6
POP=10
SCORES=('rmse','future','final','overlap','energy_error','gpu_ms','wall_ms','score','outside')
BASE=json.loads((HERE/'Core.json').read_text())
assert len(BASE)==252

def atomic(path,obj):
    payload=json.dumps(obj,separators=(',',':'),allow_nan=False)
    temp=path.with_suffix('.writing')
    temp.write_text(payload,encoding='ascii')
    for _ in range(20):
        try:
            os.replace(temp,path)
            return
        except PermissionError:time.sleep(.05)
    raise OSError(f'Cannot publish {path}')

def initial(d):
    path=HERE.parent/'Results/Refine'/f'D{d}'/'Selected.json'
    w=json.loads(path.read_text())['genome']+BASE
    return dict(gen=-1,used=0,seen=[],pool=[],islands=[[w,w] for _ in range(4)],best=None)

def child(parent,d,rng,temp,mode):
    # Refit the readout, graph or both. Keep topology and the flight basis.
    head=parent[:33] if mode==0 else mutate(parent[:33],d,rng,temp)
    core=np.array(parent[33:],dtype=float)
    if mode!=1:
        mask=rng.uniform(size=len(core))<rng.uniform(.035,.23)
        # Exercise the two delayed edges often even in sparse mutations.
        mask[-2:]|=rng.uniform(size=2)<.55
        scale=np.maximum(.08,np.minimum(1.5,np.abs(core)*.33+.12))
        core+=mask*scale*rng.standard_normal(len(core))*temp*.32
    return head+np.clip(core,-14,14).tolist()

def cohort(track,n,rng):
    if n<track['used']:raise RuntimeError('Incomplete training cache')
    new=list(range(track['used']+1,n+1))
    rng.shuffle(new)
    pool=new+track['pool']
    if len(pool)<BATCH:
        pool+=rng.permutation(np.arange(1,n+1)).tolist()
    ids=[];later=[]
    for i in pool:
        if len(ids)<BATCH and i not in ids:ids.append(i)
        else:later.append(i)
    track.update(pool=later,used=n,seen=sorted(set(track['seen']).union(ids)))
    assert len(ids)==BATCH
    return ids

def candidates(track,d,gen,rng):
    slot=(gen-1)%4
    parents=track['islands'][slot]
    trials=parents.copy()
    # Migration uses training rankings only. Validation never becomes a parent.
    if gen%13==0:trials[1]=track['islands'][(slot+1)%4][0]
    while len(trials)<POP:
        z=len(trials)
        parent=parents[int(rng.integers(2))]
        temp=(.12,.28,.55,1.0)[(z+slot)%4]
        if z==8:
            a,b=parents
            parent=[a[0]]+[u if r<.5 else v for u,v,r in zip(a[1:],b[1:],rng.random(len(a)-1))]
        trials.append(child(parent,d,rng,temp,(0,2,0,1,2,0,2,2)[z-2]))
    return trials,slot

def score(rows):
    s=metrics(rows)
    # Retain the original terms and add extra loss above 1% overlap.
    s['score']+=.13*max(0,s['overlap']-.01)
    return {k:float(s[k]) for k in SCORES}

def awake(on):
    if os.name=='nt':
        ac=(ctypes.c_ubyte*12)()
        plugged=ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(ac)) and ac[0]==1
        # Thread-local request, automatically released on exit. Leave display policy intact.
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | int(bool(on and plugged)))

class Study:
    def __init__(self,args):
        self.args=args
        self.root=args.work
        self.run=self.root/'Run'
        self.queue=self.root/'Queue'
        self.page=self.root/'Dashboard'
        self.cache=self.root/'Cache'
        self.bin=self.root/'Bin'
        self.statefile=self.run/'Latest.json'
        for p in [self.run,self.page,self.queue,self.root/'Logs']:p.mkdir(parents=True,exist_ok=True)
        self.limit=args.hours*3600
        self.marks=sorted(set([m for m in MARKS if m<=args.hours]+[args.hours]))
        if self.statefile.exists():
            self.s=json.loads(self.statefile.read_text())
            if self.s['hours']!=args.hours:raise ValueError('Resume must use original duration')
        else:
            self.s=dict(hours=args.hours,started=time.time(),elapsed=0,done=0,marks=[],next=2,history=[],test=[],
                        models={str(d):initial(d) for d in (2,3)},hardware='D3D11')
        self.last=time.monotonic()
        self.previous=0
        self.gpus={}
        self.worker=None
        self.phase='Training'
        self.activity='Initializing recurrent models'

    def tick(self):
        t=time.monotonic()
        self.s['elapsed']+=min(30.,t-self.last)
        self.last=t
    def counts(self):
        return {str(d):Data.available(self.cache,d) for d in (2,3)}
    def show(self,force=False):
        self.tick()
        if not force and self.last-self.previous<4:return
        self.previous=self.last
        s=self.s
        payload={k:s[k] for k in ('hardware','done','elapsed','history','test','marks')}
        payload.update(activity=self.activity,phase=self.phase,time=time.time(),total=0,
                       eta=max(0,self.limit-s['elapsed']),counts=self.counts(),
                       generations=max(0,*[m['gen'] for m in s['models'].values()]))
        publish(self.page/'Progress.js','siftProgress',payload)

    def images(self):
        if self.worker and self.worker.poll() is None:return
        if self.worker:print('Restarting preview process',flush=True)
        if (self.queue/'done').exists():(self.queue/'done').unlink()
        with (self.root/'Logs/images.log').open('ab') as log:
            self.worker=subprocess.Popen([sys.executable,'-B','-u',HERE/'Images.py',self.args.data,self.queue,self.page],
                stdout=log,stderr=log,creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS if os.name=='nt' else 0)
    def open(self):
        self.images()
        for d in (2,3):
            self.gpus[d]=GPU(self.bin,self.args.data,d,self.args.test,self.queue)
            self.s['hardware']=self.gpus[d].adapter
        self.last=time.monotonic()
        self.show(True)
    def evaluate(self,d,split,i,w,gen=-1):
        self.show()
        obs=self.gpus[d].run(split,i,TRAIN_STEPS,w,1 if split=='test' else 60,gen)
        self.s['done']+=1
        return obs
    def upload(self,d,scene):
        proc=self.gpus[d].p
        raw=Data.binary(self.cache,d,scene)
        proc.stdin.write(f'upload {scene}\n')
        proc.stdin.flush()
        proc.stdin.buffer.write(raw)
        proc.stdin.buffer.flush()
        if proc.stdout.readline().strip()!=f'loaded {scene}':raise IOError('Upload failed')

    def save(self):
        atomic(self.statefile,self.s)
    def generation(self,d):
        track=self.s['models'][str(d)]
        gen=track['gen']+1
        rng=np.random.default_rng([140096,d,gen])
        batch=[]
        ranked=[]
        if gen>0:
            batch=cohort(track,Data.available(self.cache,d),rng)
            self.activity=f'{d}D-Sand · Generation {gen} · Loading {len(batch)} training scenes'
            for i in batch:self.upload(d,i)
            trials,slot=candidates(track,d,gen,rng)
            for j,w in enumerate(trials):
                self.activity=f'{d}D-Sand · Generation {gen} · Candidate {j+1} of {len(trials)}'
                rows=[self.evaluate(d,'train',i,w) for i in batch]
                ranked.append((score(rows)['score'],j))
            ranked.sort()
            if ranked[0][0]>100:raise RuntimeError('No usable training forecast')
            chosen=[trials[j] for _,j in ranked[:2]]
            if ranked[1][0]>100:chosen[1]=chosen[0]
            track['islands'][slot]=chosen
            w=chosen[0]
        else:w=track['islands'][0][0]
        self.activity=f'{d}D-Sand · Generation {gen} · Validating'
        self.tick()
        self.images()
        while len(list(self.queue.glob('*.raw')))>16:
            if self.worker.poll() is not None:raise RuntimeError('Renderer unavailable')
            time.sleep(.4)
        rows=[self.evaluate(d,'valid',i,w,gen if i==1 else -1) for i in range(1,VALID[d]+1)]
        result=score(rows)
        if result['score']>100:raise RuntimeError('Unstable validation')
        self.tick()
        better=track['best'] is None or result['score']<track['best']['score']
        if better:
            track['best']=dict(gen=gen,genome=w,**result)
        track['gen']=gen
        hours=self.s['elapsed']/3600
        line=dict(d=d,gen=gen,hours=hours,selected=better,**result)
        # Bound browser history while retaining the complete append-only record.
        history=self.s['history']
        history.append(line)
        if len(history)>500:
            picked=[]
            for dim in (2,3):
                a=[r for r in history if r['d']==dim]
                best=min(a,key=lambda r:r['score']) if a else None
                picked.extend(r for j,r in enumerate(a) if j==0 or j%2 or r is best or j>=len(a)-20)
            self.s['history']=sorted(picked,key=lambda r:r['hours'])
        self.s['next']=5-d
        with (self.run/f'D{d}.jsonl').open('a',encoding='ascii') as f:
            f.write(json.dumps(dict(**line,batch=batch,train=ranked),separators=(',',':'))+'\n')
        # Fixed-size archive of every winner, useful for regenerating a missing clip.
        buf=np.asarray(w,dtype='<f4').tobytes()
        path=self.run/f'D{d}.weights'
        with path.open('r+b' if path.exists() else 'w+b') as f:
            f.seek(gen*len(buf));f.write(buf)
        if gen<=1 or gen%100==0:
            print(time.strftime('%Y-%m-%d %H:%M:%S'),d,gen,round(result['rmse'],6),'done',self.s['done'],flush=True)
        if all(m['best'] for m in self.s['models'].values()):
            for mark in self.marks:
                if hours>=mark and mark not in self.s['marks']:
                    for k,m in self.s['models'].items():
                        (self.queue/f"D{k}-{m['gen']}.keep").touch()
                    self.s['marks'].append(mark)
                    atomic(self.run/f'Checkpoint-{mark:g}h.json',self.s)
                    print('Checkpoint',mark,flush=True)
        self.save()
        self.show(True)

    def execute(self):
        if self.s.get('finished'):return
        self.open()
        while self.s['elapsed']<self.limit or not all(m['best'] for m in self.s['models'].values()):
            if (self.root/'PAUSE').exists():
                self.phase='Paused'
                self.activity='Paused after checkpoint'
                self.show(True)
                return
            if shutil.disk_usage(self.root).free<4_000_000_000:raise RuntimeError('Low free disk space')
            awake(True)
            self.generation(self.s['next'])
        self.phase='Testing'
        self.s['test']=[]
        for d,total in ((2,30),(3,100)):
            ck=self.s['models'][str(d)]['best']
            rows=[]
            for i in range(1,total+1):
                self.activity=f'Frozen {d}D test · {i} of {total}'
                r=self.evaluate(d,'test',i,ck['genome'])
                if r['rmse']>=100:raise RuntimeError('Invalid test forecast')
                rows.append(r)
            atomic(self.run/f'Test-D{d}.json',rows)
            self.s['test'].append(dict(d=d,gen=ck['gen'],**score(rows)))
        self.s['finished']=True
        self.save()
        self.phase='Complete'
        self.activity='Training and frozen evaluation complete'
        self.show(True)
    def close(self):
        awake(False)
        for g in self.gpus.values():
            try:g.finish()
            except Exception:traceback.print_exc()
        if self.worker:
            (self.queue/'done').touch()
            self.worker.wait(timeout=120)

def main():
    parser=argparse.ArgumentParser()
    for name in ('work','data','test'):parser.add_argument(name,type=Path)
    parser.add_argument('--hours',type=float,default=96.)
    args=parser.parse_args()
    assert args.hours>0
    import msvcrt
    lock=(args.work/'trainer.lock').open('a+b')
    lock.seek(0)
    msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
    failures=0
    while True:
        engine=Study(args)
        try:
            engine.execute()
            break
        except Exception:
            traceback.print_exc()
            failures+=1
            engine.phase='Stopped' if failures>=8 else 'Recovering'
            engine.activity='See Logs/train.err' if failures>=8 else 'Retrying from last completed generation'
            engine.show(True)
            if failures>=8:raise
        finally:engine.close()
        time.sleep(10*failures)
    lock.close()
if __name__=='__main__':main()
