"""Fit release, free travel and lateral transfer heads. No test data used for fitting."""
import os
os.environ.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
import sys,json,csv,hashlib,shutil
from pathlib import Path
import numpy as np
here=Path(__file__).resolve().parent
root=Path(sys.argv[1])
data=root/'Train'/'Data'
old=root.parent/'Examm10'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def bank(split):
    assert split in ('train','valid')
    return [(p.name,np.fromfile(p/'trajectory.bin','<f4').reshape(97,144,4).astype('d')) for p in sorted(data.glob('*-'+split))]

def new_cases():
    paths=sorted(data.glob('*-*/input.json'))
    assert len(paths)==120
    with (here/'index.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['input','seed','split','sha256_trajectory'])
        for path in paths:
            meta=json.loads(path.read_text())
            dest=here/'Inputs'/path.parent.name
            dest.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(path,dest/path.name)
            w.writerow([path.parent.name,meta['seed'],meta['split'],sha(path.parent/'trajectory.bin')])

# A max over two-channel min units, one unit per potential supporting edge.
# Each training target asks whether the initial position held over four frames.
def support_inputs(cases):
    widths=[];normals=[];labels=[]
    for name,a in cases:
        if 'Arc' in name:continue
        p=a[0,:,:3];r=a[0,:,3]
        d=p[:,None]-p[None,:]
        dist=np.linalg.norm(d,axis=-1)
        gap=dist-r[:,None]-r[None,:]
        np.fill_diagonal(gap,1e5)
        i,j=np.where(gap<.52)
        count=np.bincount(i,minlength=len(r))
        # Floor plus nearby grains. There are no plates in this corpus.
        g=np.full((len(r),12),1e4)
        ny=np.zeros_like(g)
        g[:,0]=p[:,1]-r;ny[:,0]=1.
        k=1+np.arange(len(i))-(np.cumsum(count)-count)[i]
        g[i,k]=gap[i,j];ny[i,k]=d[i,j,1]/dist[i,j]
        widths.append(g);normals.append(ny)
        # A link inside a freely falling column can remain intact. Its lower
        # endpoint must be re-evaluated independently as the column descends.
        moved=a[1:5,:,:3]-p
        held=np.max(np.linalg.norm(moved,axis=-1),axis=0)<.095
        if 'Column' in name:
            held[36:]=np.max(np.linalg.norm(moved[:,36:]-moved[:,:-36],axis=-1),axis=0)<.095
        labels.append(held)
    return np.vstack(widths),np.vstack(normals),np.concatenate(labels)

def calibrate(x):
    g,n,y=x
    # False support strands particles. A false release costs an extra update.
    best=(1e9,)
    for tilt in np.linspace(.015,.45,30):
        nearest=np.where(n>tilt,g,1e4).min(1)
        for cut in np.arange(.01,.191,.005):
            pred=nearest<cut
            wrong=(pred & ~y).sum();miss=(~pred & y).sum()
            best=min(best,(float(3*wrong+miss),float(cut),float(tilt)))
    return best[1:]

def flight(cases):
    # Exclude the last 6 mm and every subsequent frame, including rebounds. Only pre-impact intervals enter free-flight training.
    raw=np.concatenate([a for name,a in cases if 'Drop' in name or 'Arc' in name],axis=1)
    cold=np.concatenate([np.full(144,'Drop' in name) for name,a in cases if 'Drop' in name or 'Arc' in name])
    mask=np.minimum.accumulate((raw[1:,:,1]-raw[1:,:,3])>6.,axis=0)
    # For arcs the first observation supplies launch velocity. Cold releases
    # have no motion history and are scored from the very first prediction.
    x=raw[:,:,:3]
    x[1:,cold]=x[:-1,cold].copy()
    mask[1:,cold]=mask[:-1,cold].copy()
    return x,mask,cold

def rollout(z,examples,fit=False):
    p,ok,cold=examples
    past=p[1]-p[0]
    y=p[1].copy()
    J=np.zeros((*past.shape,3));S=J.copy()
    H=np.zeros((3,3));b=np.zeros(3)
    total=dp=dv=0
    for k in range(1,72):
        J*=z[0];J[:,:,0]+=past;J[:,1,1]+=1
        past=z[0]*past
        past[:,1]+=z[1]
        if k==1:
            past[cold,1]+=z[2]
            J[cold,1,2]+=1
        y+=past;S+=J
        m=ok[k]
        rx=y[m]-p[k+1,m];rv=past[m]-(p[k+1,m]-p[k,m])
        total+=int(m.sum());dp+=(rx**2).sum();dv+=(rv**2).sum()
        if fit:
            for A,r,w in ((S[m],rx,1.),(J[m],rv,25.)):
                a=A.reshape(-1,3);H+=w*(a.T@a);b+=w*(a.T@r.reshape(-1))
    return dict(steps=total,position_mm=float(np.sqrt(dp/total)),velocity_m_s=float(.4*np.sqrt(dv/total))),H,b

# Estimate transfer of small lateral pulses from previously observed neighbour
# displacement. Loss is on accumulated travel, velocity and signed response.
def receivers(split,fit=True,weights=None):
    folder=old/'Evolution'/'Samples'
    raw=np.memmap(folder/(split+'.bin'),mode='r',dtype='<f4').reshape(-1,32,47)
    with (folder/(split+'-windows.csv')).open() as f:
        ids=[int(a['index']) for a in csv.DictReader(f) if 'Pulse' in a['folder']]
    x=raw[ids]
    u=x[:,:,20:23];near=x[:,:,23:26];y=x[:,:,44:]
    mask=(np.linalg.norm(u,axis=-1)<.025)&(np.linalg.norm(near,axis=-1)>.012)&(x[:,:,18]==0)
    A=np.stack((u,near),axis=-1)[:,:,[0,2],:].astype('d')*mask[:,:,None,None]
    t=y[:,:,[0,2]].astype('d')*mask[:,:,None]
    if fit:
        a=A.reshape(-1,2);z=t.ravel()
        c=A.cumsum(1).reshape(-1,2);d=t.cumsum(1).ravel()
        weights=np.linalg.solve(a.T@a+.25*(c.T@c),a.T@z+.25*(c.T@d))
    e=A@weights-t
    return dict(weights=weights.tolist(),steps=int(mask.sum()),lateral_rmse_mm=float(np.sqrt((e**2).sum()/mask.sum())),
                no_transfer_mm=float(np.sqrt((t**2).sum()/mask.sum())),windows=len(ids),
                cumulative_mm=float(np.sqrt(np.mean(np.sum(e.sum(1)**2,axis=-1)))))

if __name__=='__main__':
    new_cases()
    train=bank('train');valid=bank('valid')
    cut,tilt=calibrate(support_inputs(train))
    z=np.array([.98,-.04,0.])
    traces=[]
    a=flight(train)
    for k in range(9):
        stat,H,b=rollout(z,a,True);traces.append([z.tolist(),stat])
        z-=np.linalg.solve(H,b)
    results=dict(cut_mm=cut,tilt=tilt,travel=z.tolist(),trace=traces)
    for label,cases in [('train',train),('valid',valid)]:
        g,n,y=support_inputs(cases)
        s=((n>tilt)&(g<cut)).any(axis=1)
        results[label]=dict(support=dict(rows=len(s),held=int(y.sum()),false_support=int((s&~y).sum()),false_release=int((~s&y).sum())),
                            flight=rollout(z,flight(cases))[0],
                            relay=receivers(label,label=='train',None if label=='train' else np.array(results['train']['relay']['weights'])))
        print(label,results[label],flush=True)
    print(cut,tilt,z,flush=True)
    (here/'fit.json').write_text(json.dumps(results,indent=2)+'\n')
    relay=results['train']['relay']['weights']
    (here/'Learned.hlsl').write_text(f"""// Generated by Train/Fit.py. Millimetres per 2.5 ms sample.
float anchor(float gap,float ny){{return min({cut:.9e}f-gap,ny-{tilt:.9e}f);}}
float3 flight(float3 u,float cold){{
    return {z[0]:.9e}f*u+float3(0.f,({z[1]:.9e}f)+cold*({z[2]:.9e}f),0.f);
}}
float2 relay(float2 prior,float2 nearMotion){{
    return {relay[0]:.9e}f*prior+{relay[1]:.9e}f*nearMotion;
}}
""")
