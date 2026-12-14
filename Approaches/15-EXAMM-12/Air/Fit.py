"""Fit a delayed-release model on synthetic DEM columns at 400 Hz."""
import os
os.environ.update(OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_NUM_THREADS='1')
import csv, hashlib, json, sys, shutil
from pathlib import Path
import numpy as np

here=Path(__file__).resolve().parent
e11=here.parents[1]/'14-EXAMM-11'/'Train'
a,b,c=json.loads((e11/'fit.json').read_text())['travel']
packing=json.loads((e11/'packing.json').read_text())['parameters']
edge=json.loads((here.parents[1]/'13-EXAMM-10/Train/DEM/edge.json').read_text())
old_gain=json.loads((e11/'arrival.json').read_text())['sender']
T=48
def load(root):
    all_cases={s:[] for s in ('train','valid','pilot','test')}
    with (here/'index.csv').open('w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(['input','split','seed','trajectory_sha256'])
        for path in sorted(root.glob('*/input.json')):
            spec=json.loads(path.read_text())
            d=here/'Inputs'/spec['name']
            d.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(path,d/'input.json')
            data=path.parent/'trajectory.bin'
            writer.writerow([spec['name'],spec['split'],spec['seed'],hashlib.sha256(data.read_bytes()).hexdigest()])
            r=np.fromfile(data,'<f4').reshape(T+1,144,4).astype(float)
            assert np.all(np.isfinite(r)) and (r[:,:,1]-r[:,:,3]).min()>6
            all_cases[spec['split']].append((spec,r))
    assert [len(x) for x in all_cases.values()]==[72,24,12,12]
    return all_cases

def links(bank,params=None):
    # Reconstruct separation at the last time the delayed receiver was aligned.
    data=[]
    for case,p in bank:
        i=np.nonzero(np.arange(144)%case['depth'])[0]
        d=p[0,i,:3]-p[0,i-1,:3]
        dist=np.linalg.norm(d,axis=-1)
        gap=abs(dist-p[0,i,3]-p[0,i-1,3])
        data.append(np.stack([gap,d[:,1]/dist,np.full(len(i),not case['decoy'])],axis=-1))
    gap,ny,label=np.concatenate(data).T
    target=label.astype(bool)
    if params is None:
        width=(gap[target].max()+gap[~target&(ny>.85)].min())/2
        tilt=(ny[target].min()+ny[~target&(gap<width)].max())/2
        params=dict(width=float(width),tilt=float(tilt))
    active=(gap<params['width'])&(ny>params['tilt'])
    return params,dict(positive=int(target.sum()),decoys=int((~target).sum()),
                       missed=int((~active&target).sum()),accepted_decoys=int((active&~target).sum()))

def trajectories(bank):
    xyz=[];level=[]
    for spec,p in bank:
        if spec['decoy']:continue
        depth=spec['depth']
        n=144//depth*depth
        xyz.append(p[:,:n,1]-p[:1,:n,1])
        level.extend(np.arange(n)%depth)
    return np.array(level),np.concatenate(xyz,axis=1)

def search(bank):
    # A weighted row per depth is sufficient for least squares because the
    # predictions are shared across grains at the same level.
    level,p=trajectories(bank)
    depth=level.max()+1
    y=np.stack([p[:,level==j].mean(1) for j in range(depth)],axis=1)
    weights=np.sqrt(np.bincount(level))
    top=[]
    for mix in np.arange(.90,1.101,.01):
        start=np.zeros(depth)
        for j in range(1,depth):start[j]=b+c+mix*start[j-1]
        # The first prediction must fit inside the observed graph.
        if abs(start).max()>=.50:continue
        for decay in np.arange(.3,.901,.05):
            state=np.zeros((depth,5))
            pred=[state.copy()]
            velocity=state.copy()
            for k in range(T):
                used=np.arange(depth)<=k
                lag=k-np.arange(depth)
                start_now=lag==0
                velocity*=a
                velocity[used,0]+=b
                velocity[start_now,0]+=c+mix*start[start_now]
                impulse=np.where(lag==1,start,0.)
                pulse=np.where(lag>0,start*decay**np.maximum(lag-1,0),0.)
                velocity[:,1:]+=np.stack([impulse,impulse*start,pulse,pulse*start],axis=1)
                state+=velocity
                pred.append(state.copy())
            A=np.array(pred)
            A[:,:,0]-=y
            rows=np.concatenate((A[1:],np.diff(A,axis=0)*3.))*weights[None,:,None]
            m=rows.reshape(-1,5)
            coef=np.linalg.lstsq(m[:,1:],-m[:,0],rcond=None)[0]
            loss=np.mean((m[:,0]+m[:,1:]@coef)**2)
            top.append((float(loss),float(mix),float(decay),coef.tolist()))
    score,mix,decay,coef=min(top)
    # Limit acceptance to the learned downward launch domain. The graph
    # query itself spans .52 mm. Keep half the first-step spacing as margin.
    launch=0.
    for _ in range(depth-1):launch=b+c+mix*launch
    return dict(mix=mix,decay=decay,coefficients=coef,candidates=len(top),min_sender=launch+(b+c)/2)

def replay(bank,cfg=None):
    # Closed-loop CPU surrogate for unsupported vertical columns. Newly moving
    # grains may wake the next touching grain on the following sample.
    p=[];levels=[]
    for s,x in bank:
        if s['decoy']:continue
        n=144//s['depth']*s['depth']
        p.append(x[:,:n]);levels.extend(np.arange(n)%s['depth'])
    p=np.concatenate(p,axis=1)
    levels=np.asarray(levels)
    y=p[0,:,1].copy();r=p[0,:,3];u=np.zeros_like(r)
    active=np.zeros(len(y),bool)
    h=np.zeros((len(y),4))
    history=[y.copy()]
    left=np.where(levels>0)[0]
    right=left-1
    rr=r[left]+r[right]
    edgec=np.array(edge['centers'][0]);edgew=np.array(edge['weights'][0])
    for k in range(T):
        d=y[left]-y[right]
        gap=d-rr
        prior=gap-u[left]+u[right]
        held=np.zeros_like(active)
        held[left]=(~active[right])&(gap<packing['width'])
        wake=np.zeros_like(active)
        wake[left]=active[right]&(gap<.52)
        trigger=active|wake|(k==0)|((k%16)==0)
        active=trigger&~held
        cold=(u==0)&active
        incoming=np.zeros_like(y)
        ok=(gap<packing['width']) if cfg is None else (
            (abs(prior)<cfg['width'])&(u[right]<0)&(u[right]>=cfg['min_sender']))
        incoming[left]=np.where(wake[left]&ok,u[right],0.)
        sender=incoming*cold
        v=a*u+b+c*cold
        if cfg is None:v+=old_gain*sender
        else:
            v+=cfg['mix']*sender+h@np.asarray(cfg['coefficients'])
            h[:,:2]=np.stack([sender,sender*sender],axis=1)
            h[:,2:]=h[:,2:]*cfg['decay']+h[:,:2]
        v[~active]=0.
        for layer in range(2):
            d=y[left]+v[left]-y[right]-v[right]
            assert d.min()>0
            w=(np.maximum(0.,edgec-d[:,None]/rr[:,None])@edgew)*rr
            delta=np.zeros_like(y);amp=np.zeros_like(y)
            delta[left]+=w;delta[right]-=w; amp[left]+=w;amp[right]+=w
            v+=active*delta/(1+edge['band']*amp)
        y+=v;u=v
        history.append(y.copy())
    errors=np.stack(history)-p[:,:,1]
    result=dict(rows=len(r),position_rmse_mm=float(np.mean(errors[1:]**2)**.5),
                velocity_rmse_m_s=float(.4*np.mean(np.diff(errors,axis=0)**2)**.5))
    for k in (20,40,48):
        result[str(k)]=dict(rmse_mm=float(np.mean(errors[k]**2)**.5),worst_mm=float(abs(errors[k]).max()),
            by_level_mm=[float(errors[k,levels==j].mean()) for j in range(levels.max()+1)])
    return result
def export(cfg):
    co=', '.join(f'{x:.10e}f' for x in cfg['coefficients'])
    source=f"""// Generated by Air/Fit.py. Requires the shared trained flight() head.
// Only route 3 senders are eligible. Recover the last observed link in mm.
float4 airSignal(float3 delta, float radii, float3 own, float3 peer){{
    float3 before=delta+peer-own;
    float dist=max(length(before),1.e-7f);
    float evidence=min({cfg['width']:.10e}f-abs(dist-radii),before.y/dist-{cfg['tilt']:.10e}f);
    float w=peer.y<0.f && peer.y>={cfg['min_sender']:.10e}f?max(evidence,0.f):0.f;
    return float4(0.f,w*peer.y,0.f,w);
}}
// Reset state when changing routes. All displacements are in mm per sample.
float3 airMotion(float3 own, float4 sender, inout float4 state){{
    float cold=any(own!=0.f)?0.f:1.f;
    float inputY=cold*sender.y/max(sender.w,1.e-7f);
    float3 stepAir=flight(own,cold);
    stepAir.y+={cfg['mix']:.10e}f*inputY+dot(state,float4({co}));
    float2 signalAir=float2(inputY,inputY*inputY);
    state=float4(signalAir,signalAir+state.zw*{cfg['decay']:.10e}f);
    return stepAir;
}}
"""
    (here/'Release.hlsl').write_text(source)

if __name__=='__main__':
    cases=load(Path(sys.argv[1]))
    cfg=links(cases['train'])[0]
    cfg.update(search(cases['train']))
    print(cfg)
    export(cfg)
    report=dict(parameters=cfg)
    for name,bank in cases.items():
        base=replay(bank)
        new=replay(bank,cfg)
        print(name,base['40'],new['40'])
        report[name]=dict(confidence=links(bank,cfg)[1],previous=base,release=new)
    (here/'fit.json').write_text(json.dumps(report,indent=2)+'\n')
