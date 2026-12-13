"""Fit the two displacement coefficients of a uniform free-flight step."""
import csv, json
from pathlib import Path
import numpy as np

root=Path(__file__).resolve().parent
src=root.parent.parent/'09-EXAMM-6'/'Data'
def table(f):
    return np.atleast_1d(np.genfromtxt(f,delimiter=',',names=True))

def samples(split):
    rows=[]
    with (src/'manifest.csv').open() as f:
        for case in csv.DictReader(f):
            if case['split']!=split: continue
            p=src/case['folder']
            a,b=table(p/'input.csv'),table(p/'states.csv')
            t=table(p/'impulses.csv')
            assert np.all(t['i']==b['i']) and np.all(t['frame']+1==b['frame'])
            free=t['ticks']==0
            for col in ['px','py','pz','tx','ty','tz']:
                free &= t[col]==0
            dt=float(case['dt'])
            for axis in 'xyz':
                x=np.r_[a[axis],b[axis]]
                v=np.r_[a['v'+axis],b['v'+axis]]
                n=len(a)
                rows.append(np.column_stack((v[:-n]*dt,(v[n:]-v[:-n])*dt,x[n:]-x[:-n]))[free])
    return np.concatenate(rows)

x=samples('train')
w=np.linalg.lstsq(x[:,:2],x[:,2],rcond=None)[0]
assert np.isfinite(w).all() and abs(w[0]-1)<1e-5
frozen=w.astype(np.float32)
stats={'features':['dt*v_initial','dt*delta_velocity'],'weights':w.tolist(),'float32':frozen.tolist()}
for split in ['train','validation','test']:
    q=x if split=='train' else samples(split)
    def score(weights):
        e=q[:,:2]@weights-q[:,2]
        return float(np.sqrt(np.mean(e**2))*1.e6)
    stats[split]=dict(vectors=len(q)//3,component_rmse_um=score(frozen),old_rmse_um=score([1,1]))
assert stats['validation']['component_rmse_um']<stats['validation']['old_rmse_um']
(root/'flight.json').write_text(json.dumps(stats,indent=2)+'\n',newline='\n')
(root/'Flight.hlsl').write_text(f"""// Fit on free-flight particle transitions. See Flight.py and flight.json.
float3 flightDisplacement(float3 initial,float3 increment,float dt){{
    return dt*({frozen[0]:.9e}f*initial+{frozen[1]:.9e}f*increment);
}}
""",newline='\n')
print(stats)
