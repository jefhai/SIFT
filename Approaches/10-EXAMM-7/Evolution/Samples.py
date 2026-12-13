"""Direct local impulses in the contact frame. No teacher or analytical impulse baseline."""
import csv
import hashlib
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT.parent/'08-EXAMM-5'/'Data'
SEEDS = [7101, 7741, 8101]
def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def read_csv(path):
    with path.open(encoding='utf-8-sig',newline='') as file:
        return list(csv.DictReader(file))

def load(split, model=None, cap=None, data=DATA):
    episodes = []
    for case in read_csv(data/'manifest.csv'):
        if case['split'] != split:
            continue
        folder = case['folder']
        path = data/folder/'impulses.csv'
        source = read_csv(path)
        groups = []
        for row in source:
            if int(row['step']) == 0:
                groups.append([])
            assert int(row['step']) == len(groups[-1])
            if groups[-1]:
                assert row['pair'] == groups[-1][0]['pair']
            groups[-1].append(row)
        # Even coverage in two strata protects short impacts and persistent loads.
        if cap and len(groups)>cap:
            keep = []
            for candidates in ([i for i,g in enumerate(groups) if len(g)==1],
                               [i for i,g in enumerate(groups) if len(g)>1]):
                k = min(cap//2,len(candidates))
                keep.extend(candidates[int((j+.5)*len(candidates)/k)] for j in range(k))
            missing = [i for i in range(len(groups)) if i not in keep]
            k = min(cap-len(keep),len(missing))
            keep.extend(missing[int((j+.5)*len(missing)/k)] for j in range(k))
            selected = sorted(keep)
        else:
            selected = range(len(groups))
        for gid in selected:
            group = groups[gid]
            # The full blind audit always uses every record.
            if cap:
                group = group[:16]
            a = np.array([[float(r[field]) for r in group] for field in
                          'dt ra rb mred depth approach slip kn kt zn zt mu jn jt js xi1 xi2'.split()])
            assert np.isfinite(a).all()
            dt,ra,rb,m,d,u,s,kn,kt,zn,zt,mu,jn,jt,js,xi1,xi2=a
            assert (dt>0).all() and (m>0).all() and (s>=-1e-12).all()
            v=np.maximum(1.e-8,np.hypot(u,np.maximum(0,d)/dt))
            x=np.stack([np.minimum(ra,rb)/.0016,np.maximum(ra,rb)/.0016,m/.000013,
                        np.clip(d/(dt*v),-2.,1.),u/v,s/np.hypot(s,v),
                        kn/300.,kt/300.+zt,zn/.25,dt*480.,mu],1)
            y=np.zeros((len(v),2))
            if model is not None:
                friction=np.clip(np.polyval(model,mu),.01,1.)
                limit=np.maximum(0,u+np.hypot(u,np.maximum(0,d)*np.sqrt(kn/m)))
                n=np.minimum(np.minimum(jn/m,limit),2*v)
                t=np.minimum(np.minimum(np.maximum(0.,-jt/m),friction*n),s*(2./3.5))
                y=np.stack([n/(2*v),t/np.maximum(1.e-12,s*(2./3.5))],1)
            episodes.append((folder,gid,group[0]['pair'],x,y,a.T))
    assert episodes
    return episodes

def fit_friction():
    rows=np.concatenate([e[5] for e in load('train')])
    dt,ra,rb,m,d,u,s,kn,kt,zn,zt,mu,jn,jt,js,xi1,xi2=rows.T
    g=(s>.015)&(jn/m>1.e-4)&(s>2*jn/m)
    assert g.sum()>10 and np.std(mu[g])>.01
    response=np.hypot(jt[g],js[g])/jn[g]
    model=np.polyfit(mu[g],response,1)
    return dict(coefficients=list(model),training_rows=int(g.sum()),
                mae=float(np.abs(np.polyval(model,mu[g])-response).mean()))
def write_dataset(path,samples):
    with path.open('w',newline='\n') as f:
        for _,_,_,x,y,p in samples:
            np.savetxt(f,np.column_stack([np.arange(len(x)),x,y,p]),fmt=['%d']+['%.17g']*30)
