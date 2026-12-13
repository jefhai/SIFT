"""Closed-loop DEM test and paired plate interventions. Frozen models only."""
from Edges import *
from Model import Motion
from Export import emit,edges

arms=('DEM','MPM','Hybrid')
stops=(1,4,8,16,32,64,95)
pulse_stops=(1,4,8,16,32,64,96)
all_names=sorted(p.name for p in (root/'Data').glob('*-test'))
assert len(all_names)==100
results=source/'Results'

def weight_paths(tag):
    folder=source/'Train'/tag
    return [folder/'motion.json',folder/'edge.json']

def digest(tag):
    return hashlib.sha256(b''.join(p.read_bytes() for p in weight_paths(tag))).hexdigest()

def restore(tag):
    log=(root/('fit-'+tag+'.log')).read_text().strip().splitlines()
    assert log[-1].startswith(tag+' 14 '),f"Wait for {tag} fit to complete"
    motion,edge=weight_paths(tag)
    model=Motion(motion).eval()
    assert model.graph['material']==tag
    cfg=json.loads(edge.read_text())
    cfg=cfg.get('litter',cfg)
    graph=Exchange().eval()
    graph.centers.copy_(t.tensor(cfg['centers']))
    graph.weights.copy_(t.tensor(cfg['weights']).expm1().log())
    graph.band.copy_(t.tensor([cfg['band']]).expm1().log())
    for actual,expected in zip(graph.export().values(),cfg.values()):
        assert np.max(np.abs(np.asarray(actual)-np.asarray(expected)))<2e-6
    assert emit(model.graph)==emit(model.export())
    for name,txt in [('Motion.hlsl',emit(model.graph)),('Edge.hlsl',edges(cfg))]:
        path=motion.parent/name
        if path.exists():assert path.read_text()==txt, 'Stale export '+name
    return model,graph

def step(net,graph,p,u,r,h,geo):
    obs=observations(p,r,u,geo).reshape(-1,1,44)
    predicted,logit,h=net(obs,t.ones(len(obs)),prev=h)
    active=(logit>0).view(len(p),-1,1)
    q=p+t.where(active,predicted.view_as(p),0.)
    for _ in range(2):
        q=t.where(active,graph.layer(q,r,geo,'DEM'),q)
    assert t.isfinite(q).all()
    return q,h

def rms(x):return norm(x).square().mean(1).sqrt()

def replay(tag,net,graph,data):
    rows=[]
    for ids in t.arange(100).split(10):
        p,prior,_,r,_=data.get(ids,t.ones_like(ids))
        u=p-prior
        h=None
        for k in range(1,96):
            x,_,goal,_,geo=data.get(ids,t.full_like(ids,k))
            q,h=step(net,graph,p,u,r,h,geo)
            p,u=q,q-p
            if k not in stops:continue
            err=rms(p-goal)
            velocity_error=rms(u-(goal-x))
            sd,_,_=surface(p,geo)
            b,i,j,d,_,span=neighbors(p,r,0)
            depth=(span-d)/span
            for l,row in enumerate(ids.tolist()):
                frac=depth[(b==l)&(i<j)]
                rows.append([tag,all_names[row],k,err[l].item(),velocity_error[l].item(),
                             int((frac>.5).sum()),int((sd[l]<0).sum()),int((sd[l]<r[l]-.001).sum()),
                             float(frac.max()) if len(frac) else 0.])
    return rows

def display_pulse(tag,net,graph,data):
    rows=[]
    idx=t.tensor([i for i,n in enumerate(all_names) if 'Pulse' in n])
    assert len(idx)==30
    for ids in idx.split(6):
        signals=np.stack([np.fromfile(root/'Data'/all_names[i]/'transfer.bin','<f4').reshape(96,144,4)
                          for i in ids.tolist()])
        aux=t.from_numpy(signals)
        ref=aux[:,:,:,1:].cumsum(1)
        p,_,_,r,geo=data.get(ids,t.zeros_like(ids))
        c,A,_,_,box,ext=geo
        freeze=(c,A,c,A,box,ext)
        p=t.cat([p,p],0)
        r=t.cat([r,r],0)
        u=t.zeros_like(p)
        h=None
        clear=t.ones_like(r,dtype=t.bool)
        for k in range(1,97):
            _,_,_,_,moving=data.get(ids,t.full_like(ids,k-1))
            geo=tuple(t.cat([a,b],0) for a,b in zip(moving,freeze))
            q,h=step(net,graph,p,u,r,h,geo)
            prev=(geo[0],geo[1],geo[0],geo[1],geo[4],geo[5])
            old_gap=surface(p,prev,all_edges=True)[0][:,:,0]-r
            new_gap=surface(q,geo,all_edges=True)[0][:,:,0]-r
            relative=norm((q-p)-(geo[2]-geo[0]))
            # Constant orientation on pulse cases. SDF is 1-Lipschitz along a
            # straight frame segment. Retain a margin over half relative travel.
            clear&=(t.minimum(old_gap,new_gap)>.5*relative+.02)
            p,u=q,q-p
            if k not in pulse_stops:continue
            drive,hold=p.chunk(2)
            x,y=clear.chunk(2)
            response=drive-hold
            target=ref[:,k-1]
            receivers=aux[:,k-1,:,0]==2
            for l,i in enumerate(ids.tolist()):
                for group,mask in [('receivers',receivers[l]),('also_clear',receivers[l]&x[l]&y[l])]:
                    observed=target[l,mask]
                    estimate=response[l,mask]
                    stats=[norm(observed).square().double().sum(),norm(estimate).square().double().sum(),
                           norm(observed-estimate).square().double().sum(),dot(observed,estimate).double().sum()]
                    rows.append([tag,all_names[i],k,group,len(observed),*[v.item() for v in stats]])
    return rows

def table(path,fields,rows):
    with path.open('w',newline='') as fp:
        w=csv.writer(fp,lineterminator='\n')
        w.writerow(fields.split(','))
        w.writerows(rows)

def archive():
    for part,count in (('test',700),('transfer',420)):
        rows=[]
        for tag in arms:
            base=root/('DEM-'+tag+'-'+digest(tag)[:16])
            path=Path(str(base)+'-'+part+'.csv')
            if not path.is_file():return
            with path.open() as f:
                header=f.readline().strip()
                payload=list(csv.reader(f))
            assert len(payload)==count
            rows.extend(payload)
        table(results/('DEM-'+part+'.csv'),header,rows)
    table(results/'DEM-weights.csv','arm,motion_edge_sha256',[[tag,digest(tag)]for tag in arms])
    summarize()

def summarize():
    with (results/'DEM-test.csv').open() as f:
        rows=list(csv.DictReader(f))
    summary=[]
    ends={}
    for tag in arms:
        for k in stops:
            chosen=[r for r in rows if r['arm']==tag and int(r['step'])==k]
            assert len(chosen)==100
            err=np.array([float(r['position_rmse_mm']) for r in chosen])
            if k==95:
                ends[tag]=err
            motion=np.mean([float(r['step_rmse_mm']) for r in chosen])
            counts=[sum(int(r[name]) for r in chosen)
                    for name in ('severe_pairs','inside_centres','wall_over_1um')]
            summary.append([tag,k,err.mean(),np.median(err),np.percentile(err,95),
                            motion,*counts,max(float(r['peak_overlap_fraction']) for r in chosen)])
    table(results/'DEM-summary.csv',
          'arm,step,mean_scene_rmse_mm,median_scene_rmse_mm,p95_scene_rmse_mm,mean_step_rmse_mm,severe_pairs_total,inside_centres_total,wall_over_1um_total,max_overlap_fraction',
          summary)
    rng=np.random.default_rng(4051)
    draws=rng.integers(0,100,(10000,100))
    paired=[]
    for tag in ('DEM','MPM'):
        delta=ends[tag]-ends['Hybrid']
        bounds=np.percentile(delta[draws].mean(1),[2.5,97.5])
        paired.append([tag,delta.mean(),*bounds,int((delta>0).sum())])
    table(results/'DEM-paired.csv','baseline,baseline_minus_hybrid_mm,low95,high95,hybrid_lower_cases',paired)
    with (results/'DEM-transfer.csv').open() as f:
        rows=list(csv.DictReader(f))
    summary=[]
    for tag in arms:
        for k in pulse_stops:
            for group in ('receivers','also_clear'):
                chosen=[r for r in rows if r['arm']==tag and int(r['step'])==k and r['group']==group]
                assert len(chosen)==30
                n,a,b,e,d=[sum(float(r[key]) for r in chosen) for key in
                           ('ids','teacher_sq_mm2','predicted_sq_mm2','error_sq_mm2','dot_mm2')]
                if n:
                    summary.append([tag,k,group,int(n),*np.sqrt(np.array([a,b,e])/n),
                                    1-np.sqrt(e/a) if a else '',d/np.sqrt(a*b) if a*b else ''])
    table(results/'DEM-transfer-summary.csv',
          'arm,step,group,ids,teacher_rms_mm,predicted_rms_mm,response_rmse_mm,reduction_vs_zero,pooled_cosine',
          summary)

@t.inference_mode()
def main():
    t.set_num_threads(2)
    data=Patches('test',100)
    assert data.count==100
    for tag in sys.argv[2:] or arms:
        assert tag in arms
        before=digest(tag)
        base=root/('DEM-'+tag+'-'+before[:16])
        net,graph=restore(tag)
        rows=replay(tag,net,graph,data)
        table(Path(str(base)+'-test.csv'),
              'arm,case,step,position_rmse_mm,step_rmse_mm,severe_pairs,inside_centres,wall_over_1um,peak_overlap_fraction',rows)
        print(tag,'step 95 means',np.mean([r[3:] for r in rows if r[2]==95],axis=0),flush=True)
        paired=display_pulse(tag,net,graph,data)
        assert digest(tag)==before
        table(Path(str(base)+'-transfer.csv'),
              'arm,case,step,group,ids,teacher_sq_mm2,predicted_sq_mm2,error_sq_mm2,dot_mm2',paired)
        for k in (4,96):
            n,a,b,e,d=np.sum([r[4:] for r in paired if r[2:4]==[k,'receivers']],axis=0)
            print(tag,k,'receivers',n,'RMS teacher/prediction/error',np.sqrt(np.array([a,b,e])/n),flush=True)
    if all(p.is_file() for tag in arms for p in weight_paths(tag)):archive()
if __name__=='__main__':main()
