"""Measure frozen raw outputs on untouched whole-case and planar holdouts."""
from Train import ROOT, read, static, design, run, np, json, SPLITS

model=json.loads((ROOT/'weights.json').read_text())
obs,flight=read()
w=[np.array(v,np.float32) for v in model['weights']]
g=np.array(model['gravity'])
decay=model['decay']
result={}
for s in SPLITS:
    a=flight[s]-g
    result[s]=dict(flight_vectors=len(a),max_flight_error=float(np.linalg.norm(a,axis=1).max()))
    for label,b in [('plates',obs[s]),('fixed',static(s,-g[1]))]:
        x=design(b,decay)
        y=b[:,12:14]
        estimate=np.maximum(0,run(x,w)[2])
        mu=np.clip(np.polyval(model['friction'],b[:,10]),0,1)
        assert np.isfinite(estimate).all() and np.isfinite(mu).all()
        # Raw predictions deliberately measured before caller constraints.
        delta=np.abs(estimate-y)
        active=y[:,0]>1e-8
        x[:,11:]=0
        no_history=np.abs(np.maximum(0,run(x,w)[2])-y)
        result[s][label]=dict(rows=len(b),positive=int(active.sum()),
           mae=delta.mean(0).tolist(),active_mae=delta[active].mean(0).tolist(),
           p95=np.quantile(delta,.95,axis=0).tolist(),max_error=delta.max(0).tolist(),
           disabled_memory_mae=no_history.mean(0).tolist(),
           coefficient_mae_vs_descriptor=float(np.abs(mu-b[:,10]).mean()),
           raw_coulomb_excess_count=int((estimate[:,1]>estimate[:,0]*mu+1e-7).sum()))
        if label=='fixed':
            for face,ny in [('floor',1),('side',0)]:
                result[s][label][face+'_mae']=delta[b[:,3]==ny].mean(0).tolist()
path=ROOT/'evaluation.json'
path.write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result['test'],indent=2))
