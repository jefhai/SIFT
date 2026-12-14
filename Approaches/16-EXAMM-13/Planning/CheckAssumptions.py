"""Read training data and archived EXAMM-12 assets only. No fit, test-set reads or shader edits.
Run with --samples pointing to Checks/Examm10 and --bed to 15-EXAMM-12/Bed.bin.
"""
from pathlib import Path
import argparse, csv, json, re
import numpy as np

base=Path(__file__).resolve().parents[2]
parser=argparse.ArgumentParser()
parser.add_argument('--samples',type=Path,required=True)
parser.add_argument('--bed',type=Path,required=True)
args=parser.parse_args()
shader=(base/'13-EXAMM-10/Train/DEM/Bed.hlsl').read_text()
w=float(re.search(r'const float width=([0-9.e+-]+)f;',shader)[1])
print('width_mm',w)
for speed in (.13,.18,.20,.26):
    raw=1000*speed/400
    proposal=raw/(1+(raw/w)**4)**.25
    print(f"{speed:.2f} m/s  desired {raw:.6f}  after bedHead {proposal:.6f}  difference {raw-proposal:.6f} mm/tick")
rad=np.fromfile(args.bed,dtype='<f4')[-4*1850398:].reshape(-1,4)[:,3].astype(float)*1000
assert (rad>0).all() and rad.max()<2
print('bed_radii_mm',np.unique(rad).round(6))
outside=(rad<.72)|(rad>1.17)
print('outside nominal training radius interval, count and mass percent',100*outside.mean(),100*(rad[outside]**3).sum()/(rad**3).sum())
# Compare the loss's proposed depth WITH THE TEACHER DISPLACEMENT inserted against
# directly measured endpoint depth at the same translating horizontal face.
bank=args.samples/'Evolution/Samples'
data=np.memmap(bank/'train.bin',dtype='<f4',mode='r').reshape(-1,32,47)
index={}
with (bank/'train-windows.csv').open() as fp:
    for row in csv.DictReader(fp):
        if row['folder'].endswith('-Lift-train'):
            index.setdefault(row['folder'],[]).append([int(row[k]) for k in ('index','start','grain')])
assert len(index)==80
output=[]
for folder,entries in index.items():
    path=args.samples/'Data'/folder
    points=np.fromfile(path/'particles.bin',dtype='<f4').reshape(97,144,4).astype(float)*1000
    poses=np.fromfile(path/'pose.bin',dtype='<f4').reshape(97,5).astype(float)
    boxes=np.array(json.loads((path/'input.json').read_text())['boxes'])*1000
    assert len(boxes)==1 and np.max(np.abs(poses[:,3]))==0
    assert np.ptp(poses[:,4])<1e-7
    cx,cy,cz,hx,hy,hz=boxes[0]
    idx,start,grain=np.asarray(entries).T
    t=(start[:,None]+np.arange(32)).reshape(-1)
    i=np.repeat(grain,32)
    # Windows can cover the same grain at the same instant more than once.
    _,keep=np.unique(t*144+i,return_index=True)
    rows=data[idx].reshape(-1,47)[keep].astype(float)
    t,i=t[keep],i[keep]
    def top(j):
        d=points[j,i,:3]-poses[t+1,:3]*1000
        a=poses[t+1,4]
        x=d[:,0]*np.cos(a)-d[:,2]*np.sin(a)-cx
        z=d[:,0]*np.sin(a)+d[:,2]*np.cos(a)-cz
        y=d[:,1]-cy-hy
        return (abs(x)<hx)&(abs(z)<hz)&(y>=0),y-points[j,i,3]
    was,gap=top(t)
    now,endpoint=top(t+1)
    n=rows[:,35:38]
    wall=rows[:,38:41]
    target=rows[:,44:47]
    use=was&now&(n[:,1]>.99999)&(wall[:,1]>.01)&(abs(gap)<1)&(abs(endpoint)<.25)
    assert np.allclose(2*rows[use,13],gap[use],atol=.00001)
    old=np.maximum(0,-2*rows[:,13]-((target-wall)*n).sum(1))
    once=np.maximum(0,-2*rows[:,13]-(target*n).sum(1))
    truth=np.maximum(0,-endpoint)
    assert np.allclose(once[use],truth[use],atol=.00001)
    if use.any():
        output.append(np.column_stack([old,once,truth,wall[:,1]])[use])
print('contributing flat lift scenes',len(output))
result=np.concatenate(output)
print('unique near-face rising examples',len(result))
print('mean old depth, single-count depth, measured depth, wall travel (mm)',result.mean(0))
print('excess penalty depth over 0.1 mm',int((result[:,0]-result[:,2]>.1).sum()))
print('max absolute single-count depth error (mm)',np.max(abs(result[:,1]-result[:,2])))
