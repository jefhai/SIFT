"""Reproduce the EXAMM-7 contact audit using frozen weights and existing trials."""
from collections import Counter, defaultdict
from pathlib import Path
import argparse,csv,hashlib,io,json,os,subprocess
for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[name]='1'
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent.parent
P=ROOT/'08-EXAMM-5'/'Data'
W=ROOT/'09-EXAMM-6'/'Data'
V=ROOT/'10-EXAMM-7'
E=V/'Evolution'
tool_ids={'SlatEdge':{5,6,7},'SlopingRail':{2},'ScoopCorner':{2,4}}
impact=['NormalImpact','SpinningImpact','FastSpin']

def table(path):
    with path.open(encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f))

def save(name,rows):
    with (out/name).open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        for row in rows:
            writer.writerow({k:('%.10g'%v if isinstance(v,float) else v) for k,v in row.items()})

def run(mode,rows,features):
    data=np.array([[float(r[key]) for key in features.split()] for r in rows])
    buf=io.StringIO()
    np.savetxt(buf,data,fmt=['%d']+['%.16g']*(data.shape[1]-1))
    proc=subprocess.run([exe,mode],input=buf.getvalue(),capture_output=True,text=True,check=True)
    pred=np.loadtxt(io.StringIO(proc.stdout))
    assert len(pred)==len(data) and pred.shape[1]==9 and np.isfinite(pred).all()
    return pred

def numbers(rows,keys):
    return np.array([[float(r[k]) for r in rows] for k in keys.split()])

def pair_records():
    available=defaultdict(list)
    seq={(r['folder'],r['episode']):int(r['steps']) for r in table(E/'Winners/sequences.csv')}
    digests={r['folder']:r['sha256'] for r in table(E/'Results/inputs.csv')}
    for case in table(P/'manifest.csv'):
        name,fam,split=case['folder'],case['family'],case['split']
        path=P/name/'impulses.csv'
        assert hashlib.sha256(path.read_bytes()).hexdigest()==digests[name]
        rows=table(path)
        assert len(rows)==int(case['rows'])
        degree=Counter((r['frame'],r[k]) for r in rows
                       if int(r['active_ticks'])>0 for k in ('i','j'))
        tools=tool_ids.get(fam,set())
        hit={(w['frame'],w['i']) for w in table(P/name/'walls.csv')
             if int(w['j'])-int(case['grains']) in tools and float(w['jn'])>0}
        for r in rows:
            endpoints=[(r['frame'],r[k]) for k in ('i','j')]
            r.update(family=fam,folder=name,tool=bool(hit.intersection(endpoints)),
                     degree=max(degree[k] for k in endpoints),grains=case['grains'])
            available[split].append(r)
            if int(r['step'])<seq.get((name,r['pair']),0):
                available[split+'_selected'].append(r)
    assert len(available['train_selected'])==2660 and len(available['valid_selected'])==1366
    return available

def coverage(batches):
    result=[]
    for split in ('train','train_selected','valid','valid_selected','test'):
        rows=batches[split]
        for fam in ['all']+sorted({r['family'] for r in rows}):
            a=[r for r in rows if fam=='all' or r['family']==fam]
            depth,peak,ra,rb,step,degree,hit,grains,approach,dt,ticks=numbers(
                a,'depth peak ra rb step degree tool grains approach dt active_ticks')
            predicted=(depth>=0)|(depth+approach*dt>=0)
            result.append(dict(split=split,family=fam,cases=len({r['folder'] for r in a}),
                grains_in_largest_case=int(grains.max()),intervals=len(a),histories=int((step==0).sum()),
                reused=int((step>0).sum()),max_length=int(step.max()+1),
                moving_tool=int(hit.sum()),multiple_pairs=int(((degree>=2)&(ticks>0)).sum()),
                unpredicted_active=int(((~predicted)&(ticks>0)).sum()),zero_tick=int((ticks==0).sum()),
                degree4plus=int(((degree>=4)&(ticks>0)).sum()),max_degree=int(degree.max()),
                peak_um_max=1e6*peak.max(),peak_fraction_max=(peak/(ra+rb)).max(),
                severe_count=int((peak>.5*(ra+rb)).sum()),
                start_above_release=int((depth>.055*(ra+rb)).sum())))
    save('coverage.csv',result)

def balance(records):
    # World-space interval impulses, independent of the rotating label basis.
    by_case=defaultdict(list)
    for r in records: by_case[r['folder']].append(r)
    totals=defaultdict(list)
    for name,rows in sorted(by_case.items()):
        states=table(P/name/'input.csv')+table(P/name/'states.csv')
        state={(int(r['frame']),int(r['i'])):r for r in states}
        hits=defaultdict(list)
        def vector(r,prefix):
            return np.array([float(r[prefix+c]) for c in 'xyz'])
        for r in rows:
            if int(r['active_ticks'])==0:continue
            f=int(r['frame'])
            impulse=vector(r,'j')
            hits[f,int(r['i'])].append(impulse)
            hits[f,int(r['j'])].append(-impulse)
        pairs={k:len(v) for k,v in hits.items()}
        for r in table(P/name/'walls.csv'):
            k=int(r['frame']),int(r['i'])
            if k in hits and int(r['active_ticks'])>0:hits[k].append(vector(r,'j'))
        for k,forces in hits.items():
            f,i=k
            p,q=state[k],state[f+1,i]
            dp=float(p['mass'])*(vector(q,'v')-vector(p,'v'))
            disp=vector(q,'')-vector(p,'')
            gross=np.linalg.norm(forces,axis=1).sum()
            if gross==0:continue
            for group in ('all',rows[0]['family'],'multi_pair' if pairs[k]>=2 else 'one_pair'):
                totals[group].append((gross,np.linalg.norm(np.sum(forces,axis=0)),
                    np.linalg.norm(dp),np.linalg.norm(disp)/float(p['r'])))
    result=[]
    for group,data in totals.items():
        gross,net,dp,disp=np.array(data).T
        assert np.all(net<=gross+1e-14)
        result.append(dict(group=group,grain_intervals=len(data),
            gross_mean_nNs=1e9*gross.mean(),net_mean_nNs=1e9*net.mean(),
            contact_cancellation_pct=100*(1-net.sum()/gross.sum()),
            actual_momentum_change_mean_nNs=1e9*dp.mean(),
            median_motion_in_radii=np.median(disp)))
    save('balance.csv',result)

def closest(jn,shear,side,nlimit,tlimit,mu):
    # Minimize Euclidean error on the polygon with vertices at origin,
    # (nlimit,0), (nlimit,tmax), (tmax/mu,tmax). For any fixed T the
    # best N is clip(jn,T/mu,nlimit), hence only two T candidates matter.
    cap=np.minimum(tlimit,mu*nlimit)
    t0=np.clip(shear,0,cap)
    t1=np.clip(mu*(jn+mu*shear)/(1+mu*mu),0,cap)
    def distance(t):
        n=np.clip(jn,t/mu,nlimit)
        return np.hypot(np.hypot(jn-n,shear-t),side)
    return np.minimum(distance(t0),distance(t1))

def edge_check(jn,shear,side,nlimit,tlimit,mu):
    # Independent calculation: project onto every segment, then check interior.
    z=np.zeros_like(jn)
    cap=np.minimum(tlimit,mu*nlimit)
    vertices=[(z,z),(nlimit,z),(nlimit,cap),(cap/mu,cap),(z,z)]
    distances=[]
    for (x,y),(b,c) in zip(vertices,vertices[1:]):
        dx,dy=b-x,c-y
        den=dx*dx+dy*dy
        step=np.clip(((jn-x)*dx+(shear-y)*dy)/np.where(den>0,den,1),0,1)
        distances.append(np.hypot(jn-x-step*dx,shear-y-step*dy))
    inside=(jn>=0)&(jn<=nlimit)&(shear>=0)&(shear<=cap)&(shear<=mu*jn)
    return np.hypot(np.where(inside,0,np.min(distances,axis=0)),side)

def pair_audit(rows):
    assert len(rows)==2258
    x=run('pair',rows,'step dt ra rb mred depth approach slip kn kt zn zt mu')
    dt,m,d,u,s,kn,mu,jn,jt,js,step,degree,hit,ra,rb,zn=numbers(rows,
                 'dt mred depth approach slip kn mu jn jt js step degree tool ra rb zn')
    families=np.array([r['family'] for r in rows])
    fr=np.clip(np.polyval(json.loads((E/'winner.json').read_text())['friction']['coefficients'],mu),.01,1)
    assert np.allclose(x[:,2],fr,rtol=1e-6)
    V=np.maximum(1e-8,np.hypot(u,np.maximum(d,0)/dt))
    energy=np.maximum(0,u+np.hypot(u,np.maximum(d,0)*np.sqrt(kn/m)))
    nmax=m*np.minimum(energy,2*V)
    tmax=m*s*(2/3.5)
    n=np.minimum(jn,nmax)
    t=np.clip(-jt,0,np.minimum(fr*n,tmax))
    projected=np.hypot(np.hypot(jn-n,jt+t),js)
    lower=closest(jn,-jt,js,nmax,tmax,fr)
    boundary=edge_check(jn,-jt,js,nmax,tmax,fr)
    assert np.max(abs(boundary-lower))<1e-17
    # One restriction removed at a time. These deliberately optimistic
    # counterfactuals are diagnostic bounds, never executable solvers.
    no_energy=closest(jn,-jt,js,m*2*V,tmax,fr)
    no_scaling=closest(jn,-jt,js,m*energy,tmax,fr)
    unconstrained_normal=closest(jn,-jt,js,jn+abs(jt),tmax,fr)
    free_direction=closest(jn,np.hypot(jt,js),np.zeros_like(js),nmax,tmax,fr)
    # Isolate the additional Solve normal work cap on the same true starting
    # features, before aggregation or integration. No claim of a full simulation replay.
    release=np.clip((d-.055*(ra+rb))/dt,0,.40)
    limit2=np.minimum(nmax,m*np.maximum(0,u+np.hypot(u,release)))
    stricter=closest(jn,-jt,js,limit2,tmax,fr)
    def err(n,t):return np.hypot(np.hypot(jn-m*n,jt+m*t),js)
    b=np.minimum(energy,np.maximum(0,1.25*u+np.minimum(.08,.2*np.maximum(d,0)/dt)))
    control=err(b,np.minimum(mu*b,s/3.5))
    learned,cold,zero=[err(x[:,idx],x[:,idx+1]) for idx in [0,3,5]]
    assert np.all(lower<=projected+1e-17) and np.all(lower<=learned+1e-11)
    archived={r['model']:float(r['vector_nNs']) for r in table(E/'Results/heldout.csv') if r['group']=='all'}
    for model,a in [('FP16-state',learned),('Cold-start',cold),('Analytical',control),('Projected-label',projected)]:
        assert abs(archived[model]-a.mean()*1e9)<.002,(model,a.mean()*1e9,archived[model])
    ticks=numbers(rows,'active_ticks')[0]
    groups={'all':step>=0,'impact':np.isin(families,impact),'other':~np.isin(families,impact),
            'first':step==0,'continuing':step>0,'zero_tick':ticks==0,
            'one_pair':(degree==1)&(ticks>0),'multi_pair':(degree>=2)&(ticks>0),
            'degree_4plus':(degree>=4)&(ticks>0),'moving_tool':hit>0,'quiet':(np.abs(u)<.015)&(s<.015)}
    groups.update({f:families==f for f in sorted(set(families))})
    report=[]
    for label,mask in groups.items():
        if not mask.any():continue
        mean=lambda a:float(np.mean(a[mask])*1e9)
        report.append(dict(group=label,rows=int(mask.sum()),mean_target_nNs=mean(np.hypot(np.hypot(jn,jt),js)),
            analytical_nNs=mean(control),packed_nNs=mean(learned),cold_nNs=mean(cold),zero_scalar_nNs=mean(zero),
            sequential_projection_nNs=mean(projected),decoder_floor_nNs=mean(lower),
            drop_energy_cap_nNs=mean(no_energy),drop_speed_cap_nNs=mean(no_scaling),
            drop_both_normal_caps_nNs=mean(unconstrained_normal),free_shear_direction_nNs=mean(free_direction),
            solve_cap_floor_nNs=mean(stricter),normal_excess_nNs=mean(np.maximum(0,jn-nmax)),
            transverse_nNs=mean(abs(js)),ceiling_below_target=int(((jn>nmax+1e-13)&mask).sum()),
            zero_ceiling_positive_target=int(((jn>0)&(nmax==0)&mask).sum()),
            solve_zero_positive_target=int(((jn>0)&(limit2==0)&mask).sum()),
            error_share_pct=100*learned[mask].sum()/learned.sum()))
    save('pairs.csv',report)
    # Count (damping, chronological step) strata where hidden state varies.
    traces=defaultdict(set)
    for z,k,h in zip(zn,step,x[:,7]):traces[z,k].add(h)
    return dict(max_independent_floor_check_nNs=1e9*np.max(abs(boundary-lower)),
                damping_age_groups=len(traces),max_distinct_states_at_fixed_damping_and_step=max(map(len,traces.values())),
                changed_continuations=int(((step>0)&(np.linalg.norm(x[:,:2]-x[:,5:7],axis=1)>1e-7)).sum()),
                decoder_floor_over_model_error=lower.mean()/learned.mean(),
                max_possible_relative_reduction_vs_control=1-lower.mean()/control.mean())

def wall_audit():
    splits=defaultdict(list)
    for case in table(W/'manifest.csv'):
        for r in table(W/case['folder']/'contacts.csv'):
            r.update(folder=case['folder'],family=case['family'],motion=case['motion'])
            splits[case['split']].append(r)
    report=[]
    for split in ('train','validation','test'):
        rows=splits[split]
        pred=run('wall',rows,'step dt r gap ny approach slip angular clearance packing pressure mu')
        m,jn,jt,u,s,pack,clear,pressure=numbers(rows,'mass jn jt approach slip packing clearance pressure')
        # Apply only the velocity bounds in applyWallVelocity to these recorded
        # pre-step features. Runtime feature generation and contact gating differ.
        pos=np.maximum(0,u)
        push=np.clip(pred[:,0],pos,2*pos)
        drag=np.minimum(pred[:,1],np.minimum(s/3.5,pred[:,2]*push))
        y=np.column_stack((jn/m,jt/m))
        bounded=np.column_stack((push,drag))
        raw=pred[:,:2]
        for group,mask in [('all',m>0),('positive',jn>0),('positive_packed',(jn>0)&(pack>=3)),
                           ('positive_opening',(jn>0)&(clear<.02)),('positive_separating',(jn>0)&(u<=0))]:
            if not mask.any():continue
            def errors(a): return np.abs(a[mask]-y[mask]).mean(0)
            normal,tangent=errors(raw)
            nb,tb=errors(bounded)
            report.append(dict(split=split,group=group,rows=int(mask.sum()),max_packing=int(pack[mask].max()),
                max_pressure=pressure[mask].max(),mean_reference_normal_mps=y[mask,0].mean(),
                raw_normal_mae_mps=normal,raw_tangent_mae_mps=tangent,
                bounded_normal_mae_mps=nb,bounded_tangent_mae_mps=tb,
                any_bound_active=int((np.max(abs(raw-bounded),axis=1)[mask]>1e-7).sum()),
                above_upper=int((y[mask,0]>2*pos[mask]+1e-7).sum()),
                below_lower=int((y[mask,0]<pos[mask]-1e-7).sum())))
    save('walls.csv',report)

def rollout_audit():
    sand=V/'Results/Sand'
    report=[]
    for dim in [2,3]:
        for method in ['Graph','Uniform','Adapted']:
            root=sand/f'{method}-{dim}'
            rows=table(root/'trajectories.csv')
            errors,ratios=numbers(rows,'roll_avg ke_peak_ratio')
            curves=table(root/'curves.csv')
            e,ke,ref=numbers(curves,'rmse_mean ke_sim_mean ke_ref_mean')
            assert len(rows)==(30 if dim==2 else 100) and len(e)==300
            assert abs(e.sum()/301-errors.mean())<1e-5
            summary=dict(dim=dim,method=method,trajectories=len(rows),mean_rmse=errors.mean(),
                median_peak_ke_ratio=np.median(ratios),peak_ratio_above_two=int((ratios>2).sum()),
                mean_final_ke_fraction=ke[-1],
                mean_final_ref_ke_fraction=ref[-1])
            summary.update({f'mean_rmse_at_{i}':e[i-1] for i in [1,20,60,150,300]})
            if dim==2:
                short=table(sand/f'{method}-2-short/curves.csv')
                sh=numbers(short,'rmse_mean')[0]
                summary.update(short_mean=sh.mean(),first_window_max_gap=np.max(abs(e[:20]-sh[:20])),
                    mean_reset_endpoint=sh[19::20].mean(),mean_long_same_endpoint=e[19::20].mean(),
                    final_window_reset=sh[-1])
            report.append(summary)
    save('rollouts.csv',report)
    gpu=[]
    for r in table(V/'Results/GPU/summary.csv'):
        if r['model']!='EXAMM7':continue
        gpu.append(dict(path=r['path'],slats=int(r['slats']),grains=int(r['grains']),
            gpu_ms=float(r['mean_gpu_ms']),history_retained_pct=100*int(r['retained'])/int(r['evaluations']),
            overflows=int(r['overflow']),dig_pairs=int(r['dig_pairs']),dig_p99_um=float(r['dig_p99_um']),
            severe=int(r['dig_over_50pct']),severe_pct=100*int(r['dig_over_50pct'])/int(r['dig_pairs']),
            final_severe=int(r['end_over_50pct'])))
    assert len(gpu)==3
    save('bed.csv',gpu)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('replay',type=Path)
    parser.add_argument('--out',type=Path,default=HERE)
    args=parser.parse_args()
    exe=args.replay.resolve(strict=True)
    out=args.out
    out.mkdir(exist_ok=True,parents=True)
    files=json.loads((V/'Models.json').read_text())
    for record in files:
        assert hashlib.sha256((V/record['path']).read_bytes()).hexdigest()==record['sha256'].lower()
    batches=pair_records()
    coverage(batches)
    balance(batches['test'])
    summary=pair_audit(batches['test'])
    wall_audit()
    rollout_audit()
    stats=json.dumps(summary,indent=2,allow_nan=False)
    (out/'summary.json').write_text(stats+'\n')
    print(stats)
