"""Evaluate the released TRACE checkpoints with their original state update."""
import argparse,hashlib,sys,json,time,platform,types
from pathlib import Path
import numpy as np
import torch

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]/'09-EXAMM-6'/'Paper'))
from records import index_test,read_scene,SPLITS,sha256
from metrics import metrics,rmse
ap=argparse.ArgumentParser()
ap.add_argument('reference',type=Path)
ap.add_argument('data',type=Path)
ap.add_argument('output',type=Path)
ap.add_argument('dim',type=int,choices=[2,3])
ap.add_argument('cases',nargs='+',type=int)
ap.add_argument('--threads',type=int,default=3)
ap.add_argument('--device',default='cpu')
ap.add_argument('--steps',type=int,default=300)
ap.add_argument('--tree',action='store_true',help='Use sorted CPU candidates with the original distance test')
args=ap.parse_args()
torch.set_num_threads(args.threads)
torch.set_num_interop_threads(1)
d=args.dim;device=args.device
source=args.reference.resolve()
for name,digest in json.loads((here/'files.json').read_text()).items():
    assert digest==sha256(source/name),name
sys.path.insert(0,str(source/'trace'))
import tracegnn,torch_geometric
assert Path(tracegnn.__file__).resolve().is_relative_to(source)
assert 0<args.steps<=300
file=source/f'checkpoints/sand{d}d/trace_{d}d_final.pt'
ck=torch.load(file,weights_only=True,map_location='cpu')
cfg=ck['config']
cls=tracegnn.Trace2D if d==2 else tracegnn.Trace
model=cls(hidden_dim=cfg['hidden_dim'],memory_dim=cfg['memory_dim'],num_layers=cfg['num_layers'],
          skin_factor=cfg['skin_factor'],memory_type=cfg['memory'],normalize_inputs=cfg['normalize_inputs'],
          boundary_features=cfg['boundary_features'])
model.vel_from_displacement=cfg['vel_from_displacement']
model.load_state_dict(ck['model_state_dict'],strict=True)
model.to(device).eval()
assert cfg['constrained_rollout'] and cfg['dt']==1. and model.vel_from_displacement
path,offsets=index_test(args.data,d)
print('TRACE',d,len(ck['model_state_dict']),'state tensors',device,'torch',torch.__version__,flush=True)
args.output.mkdir(exist_ok=True,parents=True)
def near(self,pos,radius,factor,chunk=4096):
    from scipy.spatial import cKDTree
    # Over-include by one micrometre. Restore the upstream row-major order
    # and evaluate the exact original strict float32 comparison on candidates.
    pairs=cKDTree(pos.numpy()).query_pairs(2.*factor*float(radius.max())+1.e-6,output_type='ndarray')
    ij=pairs[np.argsort(pairs[:,0]*len(pos)+pairs[:,1])]
    i,j=torch.from_numpy(ij).long().T
    d2=((pos[i]-pos[j])**2).sum(-1)
    keep=(d2>1.e-12)&(d2<(factor*(radius[i]+radius[j]))**2)
    return i[keep],j[keep]

for case in args.cases:
    assert 1<=case<=len(offsets)
    target=args.output/f'{d}-{case:03d}.json'
    if target.exists():raise FileExistsError(target)
    x=read_scene(path,offsets[case-1],d)
    p=torch.tensor(x[1],device=device)
    u=torch.tensor(x[1]-x[0],device=device)
    r=p.new_full((len(p),),cfg['radius'])
    typ=torch.zeros(len(p),dtype=torch.int64,device=device)
    if args.tree:
        assert device=='cpu'
        for factor in (cfg['skin_factor'],2.):
            a,b=cls._find_edges(model,p,r,factor)
            i,j=near(model,p,r,factor)
            assert torch.equal(i,a) and torch.equal(j,b)
        model._find_edges=types.MethodType(near,model)
    print('begin',case,len(p),flush=True)
    t=time.perf_counter()
    calls=[0]
    def tick(module,inputs,outputs):
        calls[0]+=1
        if calls[0] in (1,5,25,100,200,300):
            print('frame',case,calls[0],round(time.perf_counter()-t,3),flush=True)
    hook=model.node_decoder.register_forward_hook(tick)
    with torch.no_grad():
        traj=model.rollout(p,u,typ,r,n_steps=args.steps,dt=1.,box_size=cfg['box_size'],contact_projection=True)
        y=torch.stack([p]+[a['pos'] for a in traj]).cpu().numpy()
    hook.remove()
    del traj
    elapsed=time.perf_counter()-t
    assert len(y)==1+args.steps and np.isfinite(y).all() and calls==[args.steps]
    truth=x[1:len(y)+1]
    v=np.linalg.norm(np.diff(y,axis=0)-np.diff(truth,axis=0),axis=-1)
    vel=np.sqrt((v**2).mean(-1))*400.
    stats=metrics(y,truth)
    result=dict(dim=d,trajectory=case,particles=len(p),steps=args.steps,checkpoint=sha256(file),
                data=SPLITS[d].sha256,device=device,threads=args.threads,tree=args.tree,
                torch=torch.__version__,pyg=torch_geometric.__version__,wall_s=elapsed,
                metrics=stats,velocity_rmse=float(vel.mean()),position=rmse(y,truth).tolist(),
                speed=vel.tolist(),pred_hash=hashlib.sha256(y.tobytes()).hexdigest())
    print('score',case,round(elapsed,3),stats['roll_avg'],result['velocity_rmse'],flush=True)
    target.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
