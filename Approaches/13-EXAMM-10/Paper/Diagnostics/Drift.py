"""Replay selected frozen Hybrid trajectories and quantify drift after scoring."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import json
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
os.environ.update(OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
import numpy as np

here=Path(__file__).resolve().parent
model=here.parents[1]
sys.path.insert(0,str(model.parent/'09-EXAMM-6'/'Paper'))
from records import read_scene, index_test, sha256
from evaluate import predict

steps=(1,20,80,150,300)
dt=.0025
norm=lambda x:np.linalg.norm(x,axis=-1)
rms=lambda x:float(np.sqrt(np.mean(np.sum(x*x,axis=-1))))

def inactive(history,k,dim,cut):
    # Reconstruct the prior step's displacement and the shared corner maximum
    # from the saved float32 trajectory. The DLL stores pre-rounding travel.
    nominal=np.float32(.0036 if dim==2 else .0068)
    scale=np.float32(.001)/nominal
    p=history[k-1]*scale
    u=norm((history[k-1]-history[k-2])*scale*1000)
    ijk=np.zeros((len(p),3),dtype=np.int64)
    ijk[:,:dim]=np.floor(p/np.float32(.004))
    addr=ijk[:,0]+128*ijk[:,2]+16384*ijk[:,1]
    keys=(addr[:,None]+np.array([0,1,128,129,16384,16385,16512,16513]))&((1<<21)-1)
    activity=np.zeros(1<<21,'f')
    np.maximum.at(activity,keys.ravel(),np.repeat(u,8))
    gate=activity[keys].max(1)
    return gate<=cut,abs(gate-cut)<1e-4

def measure(d,scene,pred,truth,cut):
    rows=[]
    for k in steps:
        a=truth[k].astype('f8')
        b=pred[k].astype('f8')
        va=(a-truth[k-1])/dt
        vb=(b-pred[k-1])/dt
        delta=b-a
        shift=delta.mean(0)
        radius=lambda p:rms(p-p.mean(0))
        row=dict(dim=d,scene=scene,step=k,particles=len(a),position_rmse_m=rms(delta),
                 com_error_m=norm(shift),centered_rmse_m=rms(delta-shift),velocity_rmse_m_s=rms(vb-va))
        for prefix,position,v,traj in [('ref',a,va,truth),('pred',b,vb,pred)]:
            fields=dict(gyration_m=radius(position),rms_speed_m_s=rms(v),
                        static=int((norm(v)==0).sum()),speed_below_1cm_s=int((norm(v)<.01).sum()))
            for index,key in enumerate('xyz'[:d]):
                fields['com_'+key+'_m']=position[:,index].mean()
                fields['std_'+key+'_m']=position[:,index].std()
                fields['mean_v'+key+'_m_s']=v[:,index].mean()
            if k==300:
                stopped=np.all(traj[-21:]==traj[-1],axis=(0,2))
                fields.update(static20=int(stopped.sum()),static20_above_5cm=int((stopped&(position[:,1]>.05)).sum()))
            row.update({prefix+'_'+k:v for k,v in fields.items()})
        assert np.isclose(row['position_rmse_m']**2,row['com_error_m']**2+row['centered_rmse_m']**2)
        if k==300:
            mask,near=inactive(pred,k,d,cut)
            stopped=(norm(vb)==0)
            row.update(estimated_prefilter_off=int(mask.sum()),near_cut=int(near.sum()),
                       off_but_moved=int((mask&~stopped).sum()),
                       on_but_static=int((~mask&stopped).sum()))
        rows.append(row)
    return rows

def run(args):
    args.work.mkdir(exist_ok=True,parents=True)
    exe=args.frozen/'Frozen.exe'
    pin=json.loads((args.frozen/'Provenance.json').read_text())
    assert pin['arm']=='Hybrid' and pin['exe_sha256']==sha256(exe)
    gate=model/'Train'/'Hybrid'/'gate.json'
    assert pin['sha256']['Train/Hybrid/gate.json']==sha256(gate)
    cut=np.float32(json.loads(gate.read_text())['cut'])
    jobs=[]
    for d in (2,3):
        path,offsets=index_test(args.data,d)
        with (args.frozen/f'Frozen-{d}'/'trajectories.csv').open() as f:
            previous={int(x['trajectory']):x for x in csv.DictReader(f)}
        for scene in (1,11,21):
            jobs.append((d,scene,path,offsets[scene-1],previous[scene]))
    def replay(job):
        d,scene,path,offset,saved=job
        dest=args.work/f'{d}D-{scene:02d}'
        dest.mkdir(exist_ok=True)
        x=read_scene(path,offset,d)
        pred,_=predict(exe,dest,x[:2],300)
        assert np.array_equal(pred[0],x[1]) and np.isfinite(pred).all()
        rows=measure(d,scene,pred,x[1:302],cut)
        assert rows[-1]['pred_static']==int(saved['prediction_final_static_ids'])
        assert rows[-1]['ref_static']==int(saved['reference_final_static_ids'])
        return rows
    jobs.sort(key=lambda job:-float(job[-1]['process_wall_s']))
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows=[row for chunk in pool.map(replay,jobs) for row in chunk]
    rows.sort(key=lambda row:(row['dim'],row['scene'],row['step']))
    keys=list(dict.fromkeys(k for row in rows for k in row))
    assert len(rows)==30 and pin['exe_sha256']==sha256(exe)
    with (here/'drift.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=keys,lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    for d in (2,3):
        for k in steps:
            these=[r for r in rows if r['dim']==d and r['step']==k]
            cols=['position_rmse_m','com_error_m','centered_rmse_m','ref_com_y_m','pred_com_y_m',
                  'ref_gyration_m','pred_gyration_m','ref_rms_speed_m_s','pred_rms_speed_m_s']
            print(d,k,*[round(float(np.mean([r[col] for r in these])),5) for col in cols])
        for r in these:print(d,r['scene'],*[r[c] for c in ['particles','ref_static','pred_static',
              'estimated_prefilter_off','near_cut','off_but_moved','on_but_static','pred_static20','pred_static20_above_5cm']])
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('frozen',type=Path)
    p.add_argument('data',type=Path)
    p.add_argument('work',type=Path)
    run(p.parse_args())
