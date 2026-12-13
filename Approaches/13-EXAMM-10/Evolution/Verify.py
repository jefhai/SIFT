"""Recheck the native search archive. Optionally evaluate all auxiliary validation windows."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import numpy as np
from Samples import auxiliary, digest, transmission
from Train import verify, material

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
            batches,masks=[],[]
            for name in meta['order']:
                source=meta['materials'][name]
                batch,mask,details=material(samples[name],split,source['used'])
                assert source==details
                batches.append(batch)
                masks.append(mask)
            tensor=np.stack(batches,axis=1).reshape(-1,32,28)
            flags=np.stack(masks,axis=1).reshape(-1,32)
            assert hashlib.sha256(tensor.tobytes()).hexdigest()==meta['selected']
            assert hashlib.sha256(flags.tobytes()).hexdigest()==meta['mask']
            if split=='valid':
                valid=tensor
                receiver=flags.astype(bool)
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
            receiver_term=.25*float(r['transmission_mse'])+.01*float(r['transmission_missed'])
            calculated=(m+.3*late+.15*bias+.025*gate+receiver_term)*(1+.012*state+.004*hidden+.00005*params)+.000001*state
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
            pred=forward(graph,valid,False)
            err=(pred-valid[:,:,20:])**2
            tmse=np.average(err[receiver].mean(0),weights=[1,3,1,1,1,1,1,2])
            missed=np.mean(pred[receiver][:,7]<=0)
            assert abs(tmse-float(row['transmission_mse']))<1.e-10
            assert abs(missed-float(row['transmission_missed']))<1.e-10
        else:
            parity=np.fromfile(folder/'parity.bin',dtype='<f4').reshape(16,8,28)
            test=verify(folder,parity,score=False)
        print(folder.name,'maximum absolute parity error',test['parity_max_abs'])
        best.append((float(row['selection']),folder.name))
    assert count==index['proposals'] and len(ids)==index['unique_graphs']
    assert len(eligible)==index['eligible_graphs'] and min(best)[1]==index['chosen']
    for name in ['winner.json','parity.bin']:
        assert digest(root/name)==digest(root/index['chosen']/name)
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

def validation(root,samples,out,arms):
    rows=[]
    for name,path in samples.items():
        x=np.memmap(path/'valid.bin',mode='r',dtype='<f4').reshape(-1,32,47)
        labels=auxiliary(x)[:,:,20:].astype(float)
        receiver=transmission(x)
        own,peer,target=(x[...,a:a+3] for a in (20,23,44))
        norm=lambda v: np.linalg.norm(v,axis=-1)
        # Compute downstream supervision coverage on the same validation rows.
        motion=((norm(own)<.025)&(norm(peer)>.025)&((peer*target).sum(-1)>0)
                &(norm(target)>.012)&(x[:,:,18]==0))
        for arm in arms:
            model=root/arm
            graph=json.loads((model/'winner.json').read_text())
            for reset in [False,True]:
                pred=forward(graph,x,reset)
                assert np.isfinite(pred).all()
                error=(pred-labels)**2
                tmse=np.average(error[receiver].mean(0),weights=[1,3,1,1,1,1,1,2])
                gate=pred[:,:,7]>0
                actual=labels[:,:,7]>0
                rows.append(dict(source=name,model=arm,reset=int(reset),windows=len(x),steps=receiver.size,
                                 mse=error.mean(),late_mse=error[:,-8:].mean(),gate_error=(gate!=actual).mean(),
                                 events=receiver.sum(),transmission_mse=tmse,
                                 transmission_missed=(~gate[receiver]).mean(),
                                 fit_events=motion.sum(),both_events=(receiver&motion).sum(),
                                 inactive_false_positive_rate=gate[~actual].mean()))
    save(out,rows)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dem',type=Path)
    parser.add_argument('--mpm',type=Path)
    parser.add_argument('--arms',nargs='+',default=['DEM','MPM','Hybrid'])
    parser.add_argument('--root',type=Path,default=HERE)
    parser.add_argument('--out',type=Path,help='Optional post-selection comparison of frozen initializations')
    a=parser.parse_args()
    samples={}
    if a.dem or a.mpm:
        assert a.dem and a.mpm
        samples=dict(DEM=a.dem,MPM=a.mpm)
    for arm in a.arms:
        check(a.root/arm,samples)
    if a.out:
        assert samples
        validation(a.root,samples,a.out,a.arms)
