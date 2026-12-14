"""Software shader to PyTorch parity of the supported motion proposal on validation trajectories."""
from pathlib import Path
import subprocess, argparse, json, hashlib, sys, shutil, ctypes as ct, csv
import torch as t
import numpy as np

scene=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(scene/'Train'))
from Core import Motion, norm
from CoreTransfer import Transport
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

@t.no_grad()
def check_model(folder,features,work):
    model=Motion(folder/'motion.json')
    params=json.loads((folder/'transport.json').read_text())
    w=params['width']
    center=params['center']
    runner=work/'Proposal.exe'
    records=work/'features.f32'
    result=work/'result.f32'
    for include in ('Bed.hlsl','Motion.hlsl'):
        shutil.copyfile(folder/include,work/include)
    subprocess.run([runner,work/'Proposal.hlsl',records,result],check=True,cwd=work)
    shader=np.fromfile(result,'<f4').reshape(64,len(features),12)
    assert np.isfinite(shader).all()
    # Use the actual graph and the separately stored transport weights. Keep state
    # between frames only when the rollout's receiver decision is active.
    expected=np.zeros_like(shader)
    h=None
    scale=t.ones(len(features))
    for step in range(64):
        x=features[:,step]
        u,mean,wall=x[:,20:23],x[:,23:26],x[:,38:41]
        active=(norm(u)>.0247424338)|(norm(mean)>.04501089454)|(norm(wall)>.01107318886)
        raw,logit,h=model(x[:,None],scale,prev=h)
        h=h*active[:,None]
        raw=raw[:,0]*((logit[:,0]>0)&active)[:,None]
        if params.get('mode') in ('surface','shared','local','broad','pooled','middle'):
            sq=w*w+center[1]*norm(mean).square()+center[2]*norm(wall).square()
            v=raw*(1+(norm(raw).square()/sq).square()).pow(-.25)[:,None]
        else:
            shift=center[0]*u+center[1]*mean+center[2]*wall
            d=raw-shift
            v=shift+d*(1+((d*d).sum(-1,keepdim=True)/(w*w)).square()).pow(-.25)
        nonzero=(raw!=0).any(-1)
        v=v*nonzero[:,None]
        expected[step,:,:3]=raw.numpy()
        expected[step,:,3]=active.numpy()
        expected[step,:,4:7]=v.numpy()
        expected[step,:,7]=nonzero.numpy()
        expected[step,:,8:8+h.shape[-1]]=h.numpy()
    diff=shader-expected
    raw_error=np.linalg.norm(diff[:,:,:3],axis=2)
    final_error=np.linalg.norm(diff[:,:,4:7],axis=2)
    hidden_error=np.abs(diff[:,:,8:]).max()
    active_mismatch=np.count_nonzero(diff[:,:,3])
    gate_mismatch=np.count_nonzero(diff[:,:,7])
    row=dict(model=folder.name,histories=len(features),steps=len(features)*64,active=int(shader[:,:,3].sum()),
             nonzero=int(shader[:,:,7].sum()),receiver_mismatch=active_mismatch,nonzero_mismatch=gate_mismatch,
             raw_max_mm=float(raw_error.max()),proposal_max_mm=float(final_error.max()),
             proposal_mean_mm=float(final_error.mean()),hidden_max=float(hidden_error),
             passed=bool(active_mismatch==0 and gate_mismatch==0 and raw_error.max()<1e-4 and final_error.max()<1e-4 and hidden_error<1e-4))
    print(row,flush=True)
    row.update({key:digest(work/file) for key,file in [
        ('features_sha256','Features.h'),('network_sha256','Motion.hlsl'),('head_sha256','Bed.hlsl')]})
    row['json_network_sha256']=digest(folder/'motion.json')
    row['json_transport_sha256']=digest(folder/'transport.json')
    return row

def main(args):
    work=args.work.resolve()
    work.mkdir(parents=True,exist_ok=True)
    t.set_num_threads(2)
    t.set_num_interop_threads(1)
    assert (work/'Proposal.exe').is_file()
    dll=ct.CDLL(str((args.legacy/'Evolution'/'Window.dll').resolve()))
    valid=Transport(args.data,'valid',dll)
    x=valid.rows.reshape(-1,64,47)[:,:,:44].contiguous()
    assert x.shape==(9216,64,44)
    del valid
    x.transpose(0,1).contiguous().numpy().tofile(work/'features.f32')
    shutil.copyfile(scene.parent/'13-EXAMM-10'/'Features.h',work/'Features.h')
    shutil.copyfile(scene/'Test'/'Proposal.hlsl',work/'Proposal.hlsl')
    rows=[check_model(model.resolve(),x,work) for model in args.models]
    with args.out.open('w',newline='') as f:
        csvout=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        csvout.writeheader()
        csvout.writerows(rows)
    if not all(row['passed'] for row in rows):
        raise RuntimeError('Proposal parity criteria failed')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('legacy',type=Path)
    p.add_argument('data',type=Path)
    p.add_argument('work',type=Path)
    p.add_argument('models',type=Path,nargs='+')
    p.add_argument('--out',type=Path,default=Path('Proposal.csv'))
    main(p.parse_args())
