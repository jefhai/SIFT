"""Paired out-of-sample autoregressive checks on 100 locked DEM scenes.
Evaluate dense networks without either sparse deployment prefilter.
"""
from Roll import *
from Export import emit,edges
def restore(path):
    model=Motion(path)
    for layer,params in zip(model.head[::2],model.graph['decoder']):
        layer.weight.copy_(t.tensor(params['w']))
        layer.bias.copy_(t.tensor(params['b']))
    return model.eval()
def recover():
    path=source/'Train'
    net=restore(path/'motion.json')
    edge=Exchange(all_faces=True)
    g=json.loads((path/'edge.json').read_text())
    edge.centers.copy_(t.tensor(g['centers']))
    edge.weights.copy_(t.tensor(g['weights']).expm1().log())
    edge.band.copy_(t.tensor([g['band']]).expm1().log())
    for a,b in zip(edge.export().values(),g.values()):
        assert np.max(np.abs(np.asarray(a)-np.asarray(b)))<2e-6
    assert (source/'Motion.hlsl').read_text()==emit(net.export())
    assert (source/'Edge.hlsl').read_text()==edges(g)
    return net,edge.eval()

@t.no_grad()
def evaluate():
    patch=Patches('test')
    assert patch.count==100
    cases=sorted(f.name for f in (root/'Data').glob('*-test'))
    old=restore(source.parent/'11-EXAMM-8'/'Train'/'motion.json')
    net,edge=recover()
    valid=corpus('test')
    with (source/'Results'/'one-step.csv').open('w',newline='') as out:
        rows=csv.writer(out)
        rows.writerow('model,reset,mean_mm,rms_mm,integrated_mm'.split(','))
        for name,model in [('EXAMM8',old),('EXAMM9',net)]:
            for reset in [False,True]:
                rows.writerow([name,reset]+score(model,valid,reset))
    with (source/'Results'/'test.csv').open('w',newline='') as out:
        rows=csv.writer(out)
        rows.writerow('model,folder,step,position_rmse_mm,step_rmse_mm,severe_pairs,inside_centres,wall_over_1um,peak_overlap_fraction'.split(','))
        for name,m,e,reset in [('EXAMM8',old,None,False),('EXAMM9',net,edge,False),
                               ('NoHistory',net,edge,True),('NoExchange',net,None,False)]:
            results=[]
            for idx in t.arange(100).split(10):
                start=t.ones_like(idx)
                p,prior,_,r,_=patch.get(idx,start)
                u=p-prior
                h=None
                for k in range(95):
                    x,_,goal,_,geo=patch.get(idx,start+k)
                    pred,h=step(m,e,p,u,r,h,geo,reset=reset)
                    u=pred-p
                    p=pred
                    assert t.isfinite(pred).all()
                    if k+1 in [1,8,32,64,95]:
                        dist=norm(p-goal).square().mean(1).sqrt()
                        change=norm(u-(goal-x)).square().mean(1).sqrt()
                        sd,_,_=surface(p,geo)
                        b,i,j,d,n,rr=neighbors(p,r,0)
                        depth=(rr-d)/rr
                        for l,row in enumerate(idx.tolist()):
                            fraction=depth[(b==l)&(i<j)]
                            stats=[dist[l].item(),change[l].item(),int((fraction>.5).sum()),
                                   int((sd[l]<0).sum()),int((sd[l]<r[l]-.001).sum()),
                                   float(fraction.max()) if len(fraction) else 0.]
                            rows.writerow([name,cases[row],k+1]+stats)
                            if k==94:results.append(stats)
            out.flush()
            print(name,np.mean(results,axis=0),flush=True)
if __name__=='__main__':evaluate()
