"""Summarize one frozen equal-payload fixture. Reads no training inputs."""
from pathlib import Path
import argparse,csv,hashlib,shutil
import numpy as np

def read(path):
    return np.fromfile(path,dtype='<f4').reshape(32,144,4).astype(float)*1000
def write(path,items):
    with path.open('w',newline='') as fp:
        table=csv.DictWriter(fp,list(items[0]))
        table.writeheader()
        table.writerows(items)
def rms(x):
    return float(np.sqrt(np.square(x).sum(-1).mean()))
def deck(speed):
    return (0.100+np.clip(np.arange(32)-3,0,20)*speed*.0000125).astype('<f4').astype(float)*1000
def metrics(p,r,y):
    h=p[:,:,1]-y[:,None]
    m=.0016*4*np.pi/3*r**3
    assert h.shape==(32,144)
    span=r[:,None]+r[None,:]
    d=np.linalg.norm(p[:,:,None,:]-p[:,None,:,:],axis=-1)
    d[:,np.arange(144),np.arange(144)]=100
    ratio=(1-d/span).clip(min=0)
    severe=(ratio>.5).sum((1,2))//2
    deep=((ratio>.1).any(2)*m).sum(1)/m.sum()*100
    com=np.average(h,axis=1,weights=m)
    p95=np.percentile(h,95,axis=1)
    foot=(abs(p[:,:,0])<53)&(abs(p[:,:,2])<64)&(h>=0)
    retained=(foot*m).sum(1)
    return p95,com,deep,severe,retained,ratio.max((1,2))*100

def main():
    a=argparse.ArgumentParser()
    a.add_argument('ref',type=Path)
    a.add_argument('capture',type=Path)
    a.add_argument('out',type=Path)
    args=a.parse_args()
    out=args.out
    out.mkdir(parents=True,exist_ok=True)
    drain=[];trace={};results=[];scenes=[];hashes=[];solverhash=[]
    tags=['TRACE','EXAMM12','EXAMM13']
    records=list(csv.DictReader((args.capture/'capture.csv').open()))
    assert len(records)==32*3*2*3
    for q in records:
        key=(q['solver'],int(q['width']),int(q['speed']),int(q['frame']))
        assert key not in trace and key[0] in tags
        assert abs(float(q['deck_y_mm'])-deck(key[2])[key[3]])<1e-6
        trace[key]=float(q['lowest_bottom_mm'])-float(q['highest_other_top_mm'])
    for width in (8,16):
        seed=np.fromfile(args.ref/f'seed{width}.bin',dtype=[('id','<u4'),('p','<f4',4)])
        assert len(np.unique(seed['id']))==len(seed)==144
        start=seed['p'].astype(float)*1000
        r=start[:,3];mass=.0016*4*np.pi/3*(r**3).sum()
        for speed in (0,130,260):
            label=f'width{width}-{speed}'
            y=deck(speed)
            truth=read(args.ref/(label+'-DEM.bin'))
            assert np.array_equal(truth[0],start)
            t=truth[:,:,:3]
            th,tc,td,ts,tm,top=metrics(t,r,y)
            for solver in ['DEM']+tags:
                path=(args.ref if solver=='DEM' else args.capture)/f'{label}-{solver}.bin'
                hashes.append(dict(file=path.name,sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
                raw=read(path)
                assert np.isfinite(raw).all() and np.array_equal(raw[0],start) and (raw[:,:,3]==r).all()
                p=raw[:,:,:3];err=p-t
                h,c,d,s,held,maxfrac=metrics(p,r,y)
                if speed and solver!='DEM':
                    # Secondary diagnostics, scored on all IDs regardless of retention.
                    below=p[:,:,1]<y[:,None]
                    across=p[:,:,2]>-52.
                    def first(mask):
                        hit=np.flatnonzero(mask.any(1))
                        return (int(hit[0])-3)*12.5 if len(hit) else None
                    sq=np.square(err[23]).sum(-1)
                    drain.append(dict(solver=solver,width=width,speed_mm_s=speed,
                        through_100ms_rmse_mm=rms(err[1:12]),through_200ms_rmse_mm=rms(err[1:20]),
                        first_forward_of_bar_ms=first(across),first_below_ms=first(below),
                        below_at_stop=int(below[23].sum()),below_and_z_le_minus52_samples=int((below&~across).sum()),
                        below_share_stop_sq_pct=100*sq[below[23]].sum()/sq.sum() if sq.sum() else None,
                        first_separation_loss_ms=next(((f-3)*12.5 for f in range(32) if trace[solver,width,speed,f]<=0),None)))
                clearance=[]
                for f in range(32):
                    separation=trace[solver,width,speed,f] if solver!='DEM' else None
                    if separation is not None:clearance.append(separation)
                    results.append(dict(solver=solver,width=width,speed_mm_s=speed,frame=f,ms_vs_stop=(f-23)*12.5,
                        rmse_mm=rms(err[f]),deck_mm=y[f],p95_mm=h[f],com_y_mm=c[f],deep10_mass_pct=d[f],severe_pairs=s[f],
                        max_overlap_pct=maxfrac[f],held_g=held[f],min_clearance_mm=separation))
                scenes.append(dict(solver=solver,width=width,speed_mm_s=speed,load_g=mass,
                    rmse_mm=rms(err[1:]),velocity_rmse_mm_s=rms(np.diff(err,axis=0)/.0125),
                    hold_rmse_mm=rms(err[1:4]),motion_rmse_mm=rms(err[4:24]),after_rmse_mm=rms(err[24:]),
                    stop_rmse_mm=rms(err[23]),stop_mass_g=held[23],held_100ms_g=held[-1],peak_rebound_mm=h[23:].max()-h[23],
                    rebound_abs_error_mm=abs((h[23:].max()-h[23])-(th[23:].max()-th[23])),
                    stop_p95_mm=h[23],stop_com_mm=c[23],stop_deep10_mass_pct=d[23],
                    lift_mean_deep10_mass_pct=d[4:24].mean(),max_severe_pairs=int(s.max()),min_clearance_mm=min(clearance) if clearance else None))
    avg=[]
    for tag in ['DEM']+tags:
        for branch in ['moving','still']:
            rows=[r for r in scenes if r['solver']==tag and bool(r['speed_mm_s'])==(branch=='moving')]
            avg.append(dict(solver=tag,group=branch,cases=len(rows),**{k:float(np.mean([r[k] for r in rows])) for k in list(rows[0])[3:-1]}))
    for record in avg:
        base=next(x for x in avg if x['group']==record['group'] and x['solver']=='TRACE')
        record['rmse_reduction_vs_TRACE_pct']=100*(1-record['rmse_mm']/base['rmse_mm']) if base['rmse_mm']>1e-9 and record['solver']!='DEM' else None
    for path in sorted((args.capture/'PRIVATE').glob('*/*')):
        if path.suffix.lower() in ['.dll','.cso']:
            solverhash.append(dict(file=path.parent.name+'/'+path.name,sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    if solverhash:write(out/'binaries.csv',solverhash)
    write(out/'drainage.csv',drain)
    write(out/'frames.csv',results)
    write(out/'cases.csv',scenes)
    write(out/'summary.csv',avg)
    write(out/'hashes.csv',hashes)
    shutil.copyfile(args.ref/'refinement.csv',out/'refinement.csv')
    for record in avg:
        print(record['solver'],record['group'],round(record['rmse_mm'],5),'mm, reduction vs TRACE %',record['rmse_reduction_vs_TRACE_pct'])
    print('Smallest payload to bed vertical clearance, mm',min(trace.values()))
if __name__=='__main__':main()
