"""Train a symmetric message aggregation layer on the net 3D impulse per node."""
import csv, hashlib, io, json, subprocess, sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parent.parent
DATA=ROOT.parent/'08-EXAMM-5'/'Data'

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def load(split, replay, index):
    cases=[]
    start=0
    for case in csv.DictReader((DATA/'manifest.csv').open()):
        if case['split']!=split:
            continue
        f=DATA/case['folder']/'impulses.csv'
        a=np.genfromtxt(f,delimiter=',',names=True)
        if not a.size:
            continue
        a=np.atleast_1d(a)
        index.append(dict(source=case['folder'],split=split,rows=len(a),sha256=digest(f)))
        for end in ('i','j'):
            a[end]+=a['frame']*int(case['grains'])+start
        start+=int(case['frames'])*int(case['grains'])
        cases.append(a)
    a=np.concatenate(cases)
    buf=io.StringIO()
    fields='step dt ra rb mred depth approach slip kn kt zn zt mu'.split()
    np.savetxt(buf,np.stack([a[k] for k in fields],1),fmt=['%d']+['%.12g']*12)
    r=subprocess.run([replay],input=buf.getvalue(),text=True,capture_output=True,check=True)
    pred=np.loadtxt(io.StringIO(r.stdout))
    assert pred.shape==(len(a),3)
    ids=np.unique(np.stack([a['i'],a['j']]),return_inverse=True)[1].reshape(2,-1)
    def xyz(prefix):
        return np.stack([a[prefix+ax] for ax in 'xyz'],axis=1)
    impulse=1e6*a['mred'][:,None]*(xyz('n')*pred[:,0,None]-xyz('t')*pred[:,1,None])
    weights=np.stack([np.ones(len(a)),np.clip(8*a['depth']/(a['ra']+a['rb']),-1,1),
                      np.clip(4*a['approach'],-1,1),np.minimum(4*a['slip'],1),abs(a['ny'])],1)
    i,j=ids
    def sum_nodes(edge):
        return np.bincount(i,edge,minlength=n)-np.bincount(j,edge,minlength=n)
    n=ids.max()+1
    count=np.bincount(ids.ravel(),minlength=n)
    target=np.stack([sum_nodes(v) for v in (1e6*xyz('j')).T],1)
    scale=.06+np.linalg.norm(target,axis=1)
    def evaluate(p=None,baseline=False):
        if p is None:
            w=np.ones(i.shape)
            g=np.ones(n)
        else:
            w=.9+.45*np.tanh(weights@p[:5])
            total=np.bincount(i,w,minlength=n)+np.bincount(j,w,minlength=n)
            g=1+.45*np.tanh(p[5]+p[6]*np.minimum(count/5,2)+p[7]*(total/count-1))
        # Keep degree and work safety caps identical in the no-pooling control.
        g=np.minimum(g,2.45/count)
        gain=np.minimum(1,w*np.minimum(g[i],g[j]))
        prediction=np.stack([sum_nodes(v*gain) for v in impulse.T],1)
        err=np.linalg.norm(prediction-target,axis=1)
        loss=np.mean(err/np.sqrt(scale))
        if baseline:
            return dict(loss=loss,nodes=int(n),edges=len(i),multi_nodes=int((count>1).sum()),
                        mean_nNs=1000*err.mean(),multi_nNs=1000*err[count>1].mean(),
                        gain_min=float(gain.min()),gain_mean=float(gain.mean()),gain_max=float(gain.max()))
        return loss
    return evaluate

def emit(p):
    a,b,c,d,e,f,g,h=[format(x,'.10e')+'f' for x in p]
    return f"""// Generated from the frozen recurrent decoder and 08 DEM cases by Data/Pool.py.
#ifndef SIFT_CONTEXT_7
#define SIFT_CONTEXT_7
#ifdef __cplusplus
#include <cmath>
#define CTX_TANH std::tanh
#else
#define CTX_TANH tanh
#endif
float ctxLow(float a,float b){{return a<b?a:b;}}
float ctxClamp(float x){{return x< -1.f?-1.f:ctxLow(1.f,x);}}
float messageWeight(float overlapRatio,float approach,float slip,float vertical){{
    return .9f+.45f*CTX_TANH(({a})+({b})*ctxClamp(8.f*overlapRatio)
         +({c})*ctxClamp(4.f*approach)+({d})*ctxLow(1.f,4.f*slip)+({e})*vertical);
}}
float poolGain(float total,float degree){{
    if(degree<1.f)return 1.f;
    float gate=1.f+.45f*CTX_TANH(({f})+({g})*ctxLow(2.f,degree/5.f)+({h})*(total/degree-1.f));
    return ctxLow(2.45f/degree,gate);
}}
#undef CTX_TANH
#endif
"""

def main():
    index=[]
    train,valid=[load(split,sys.argv[1],index) for split in ('train','valid')]
    p=np.array([.1,.15,.1,0.,0.,.15,-.2,.2])
    def objective(x):
        return train(x)+.00003*np.dot(x,x)
    best=(valid(p),p.copy(),0)
    history=[]
    for iteration,step in enumerate([.6]*4+[.3]*4+[.15]*5+[.075]*5+[.03]*5+[.01]*5,1):
        for k in range(8):
            choices=[p.copy() for _ in range(3)]
            choices[0][k]-=step
            choices[2][k]+=step
            p=min(choices,key=objective)
        loss=valid(p)
        history.append([iteration,train(p),loss])
        if loss<best[0]:
            best=(loss,p.copy(),iteration)
    p=best[1]
    (ROOT/'Context.h').write_text(emit(p),encoding='utf8',newline='\n')
    test=load('test',sys.argv[1],index)
    results=dict(weights=p.tolist(),iteration=best[2],history=history,
                 decoder=digest(ROOT/'Evolution'/'Pair.h'),context=digest(ROOT/'Context.h'))
    for split,evaluate in zip(['train','valid','test'],[train,valid,test]):
        results[split]=dict(control=evaluate(None,True),attention=evaluate(p,True))
    with (ROOT/'Data'/'sources.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,list(index[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(index)
    (ROOT/'Data'/'fit.json').write_text(json.dumps(results,indent=2,allow_nan=False)+'\n',newline='\n')
    print(results['test'])
    print(p)

if __name__=='__main__':
    main()
