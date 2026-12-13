"""Recheck the native search archive. Optionally evaluate all auxiliary validation windows."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import numpy as np
from Samples import auxiliary, digest, K
from Train import verify, subset

HERE=Path(__file__).resolve().parent
def read(path):
    with path.open(newline='',encoding='utf8') as f:
        return list(csv.DictReader(f))

def save(path,rows):
    with path.open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def fingerprint(graph):
    # Hidden node order is significant. The signature ignores weights,
    # disabled genes, incidental edge order and upstream innovation numbers.
    v=[];n=0
    for node in graph['nodes']:
        if node['input']>=0:v.append(node['input'])
        elif node['output']>=0:v.append(node['output']+100)
        else:v.append(n+200);n+=1
    keys=sorted((e['lag']<<24)|(v[e['src']]<<12)|v[e['dst']] for e in graph['edges'])
    code=14695981039346656037
    for k in keys:
        for b in k.to_bytes(4,'little'):
            code=((code^b)*1099511628211)&((1<<64)-1)
    return f'{code:016x}'

def check(root,samples):
    index=json.loads((root/'sources.json').read_text())
    if samples:
        for split,meta in index['sources'].items():
            assert digest(samples/(split+'.bin'))==meta['sha256']
            tensor,indices,total=subset(samples,split,meta['used'])
            assert total==meta['total'] and list(indices)==meta['indices']
            assert hashlib.sha256(tensor.tobytes()).hexdigest()==meta['selected']
            if split=='valid':valid=tensor
    best=[];ids=set();eligible=set();count=0
    for folder in sorted(root.glob('Node-*')):
        info=json.loads((folder/'audit.json').read_text())
        for name,sha in info['sha256'].items():
            assert digest(folder/name)==sha
        records=read(folder/'candidates.csv')
        assert len(records)==info['budget']
        for r in records:
            count+=1
            ids.add(r['graph'])
            if float(r['selection'])>=1000:continue
            eligible.add(r['graph'])
            m,late,bias,gate=[float(r[k]) for k in ['valid_mse','late_mse','bias_mse','gate_error']]
            hidden,state,params=[int(r[k]) for k in ['hidden','state_words','parameters']]
            assert int(r['feedback'])==1 and 1<=hidden<=3 and 1<=state<=4 and int(r['depth'])<=3
            calculated=(m+.3*late+.15*bias+.025*gate)*(1+.012*state+.004*hidden+.00005*params)+.000001*state
            assert abs(calculated-float(r['selection']))<1e-12
        row=min(records,key=lambda r:float(r['selection']))
        assert row==info['best'] and int(row['feedback'])==1
        graph=json.loads((folder/'winner.json').read_text())
        assert fingerprint(graph)==row['graph']
        assert graph['parameters']==len(graph['nodes'])+len(graph['edges'])
        assert graph['id']==int(row['id'])
        assert 1<=len(graph['state'])<=4
        if samples:
            test=verify(folder,valid)
        else:
            parity=np.fromfile(folder/'parity.bin',dtype='<f4').reshape(16,8,28)
            test=verify(folder,parity,score=False)
        print(folder.name,'maximum absolute parity error',test['parity_max_abs'])
        best.append((float(row['selection']),folder.name))
    assert count==index['proposals'] and len(ids)==index['unique_graphs']
    assert len(eligible)==index['eligible_graphs'] and min(best)[1]==index['chosen']
    for name in ['winner.json','parity.bin']:
        assert digest(root/name)==digest(root/index['chosen']/name)
        if root==HERE/'Winners':
            assert digest(root.parent/name)==digest(root/name)
    print('Verified',index['chosen'],count,'proposals,',len(ids),'graph signatures')
    return index

def forward(g,x,reset):
    # Vectorized replay of all current and one-step-lag edges for disjoint
    # validation windows. Preserve position in time and reset between windows.
    n=len(g['nodes'])
    features=sorted((node['input'],j) for j,node in enumerate(g['nodes']) if node['input']>=0)
    outputs=sorted((node['output'],j) for j,node in enumerate(g['nodes']) if node['output']>=0)
    ins=[j for i,j in features];outs=[j for i,j in outputs]
    bias=np.array([node['bias'] for node in g['nodes']])
    W=np.zeros((n,2*n));depth=np.zeros(n,dtype=np.int32)
    for e in g['edges']:
        W[e['dst'],e['src']+e['lag']*n]+=e['weight']
    for j in range(n):
        for i in np.flatnonzero(W[j,:n]):
            assert i<j
            depth[j]=max(depth[j],depth[i]+1)
    groups=[[j for j in np.flatnonzero(depth==k) if j not in ins] for k in range(depth.max()+1)]
    groups=[(ids,W[ids].T.copy()) for ids in groups if ids]
    y=np.empty((len(x),32,len(outputs)))
    for begin in range(0,len(x),2048):
        rows=x[begin:begin+2048]
        acc=np.zeros((len(rows),2*n))
        for t in range(32):
            acc[:,:n]=0.
            acc[:,ins]=np.tanh(rows[:,t,:20]+bias[ins])
            for ids,w in groups:
                acc[:,ids]=np.tanh(acc@w+bias[ids])
            y[begin:begin+len(rows),t]=acc[:,outs]
            if not reset:acc[:,n:]=acc[:,:n]
    return y

def validation(root,samples,out,index):
    x=np.memmap(samples/'valid.bin',mode='r',dtype='<f4').reshape(-1,32,47)
    cases=read(samples/'valid-cases.csv')
    assert len(cases)*K==len(x)
    labels=auxiliary(x)[:,:,20:].astype(float)
    families=np.repeat([r['folder'].split('-')[1] for r in cases],K)
    scores=[];losses={}
    unseen=np.ones(len(cases),dtype=bool)
    unseen[np.array(index['sources']['valid']['indices'])//K]=False
    scopes={'all':slice(None),'unseen_validation_cases':np.repeat(unseen,K)}
    scopes.update({family:families==family for family in sorted(set(families))})
    models=[('EXAMM-8',HERE.parents[1]/'11-EXAMM-8/Evolution/winner.json'),
            ('EXAMM-9',root/'winner.json')]
    for name,path in models:
        graph=json.loads(path.read_text())
        for reset in [False,True]:
            y=forward(graph,x,reset)
            assert np.isfinite(y).all()
            if name=='EXAMM-9':
                ids=index['sources']['valid']['indices']
                score=((y[ids]-labels[ids])**2).mean()
                assert abs(score-graph['reset_mse' if reset else 'valid_mse'])<1.e-9
            losses[name,reset]=((y-labels)**2).reshape(len(cases),-1).mean(1)
            for family,ids in scopes.items():
                if family=='unseen_validation_cases' and not unseen.any():continue
                d=y[ids]-labels[ids]
                gate=y[ids,:,7]>0
                actual=labels[ids,:,7]>0
                scores.append(dict(model=name,reset=int(reset),family=family,windows=len(d),
                    mse=float((d*d).mean()),late_mse=float((d[:,-8:,:]**2).mean()),
                    bias_mse=float((d[:,:,:7].mean(1)**2).mean()),gate_error=float((gate!=actual).mean()),
                    false_active=int((gate&~actual).sum()),missed_active=int((~gate&actual).sum())))
    save(out,scores)
    paired=[]
    rng=np.random.default_rng(9007)
    for group,mask in [('all',np.ones(len(cases),dtype=bool)),('unseen_validation_cases',unseen)]:
        n=int(mask.sum())
        if n==0:continue
        samples=rng.integers(0,n,(10000,n))
        a=losses['EXAMM-9',False][mask]
        for baseline,reset in [('EXAMM-9',True),('EXAMM-8',False)]:
            b=losses[baseline,reset][mask]
            reductions=100*(1-a[samples].mean(1)/b[samples].mean(1))
            lo,hi=np.quantile(reductions,[.025,.975])
            paired.append(dict(group=group,control=baseline,control_reset=int(reset),cases=n,
                               better=int((a<b).sum()),reduction_pct=100*(1-a.mean()/b.mean()),
                               lower_pct=lo,upper_pct=hi))
    save(out.with_name(out.stem+'-paired.csv'),paired)
    for row in scores:
        if row['family']=='all': print(row)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=HERE/'Winners')
    p.add_argument('--samples',type=Path)
    p.add_argument('--out',type=Path,help="Optional comparison of the frozen pre-fine-tuning exports on validation")
    a=p.parse_args()
    index=check(a.root.resolve(),a.samples)
    if a.out:
        if not a.samples:p.error("--out requires --samples")
        validation(a.root,a.samples,a.out,index)
