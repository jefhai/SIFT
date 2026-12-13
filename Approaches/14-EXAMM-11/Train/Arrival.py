"""Learn arrival from deliberately lagged column observations, using long rollout error."""
from Fit import *
def gaps(rows):
    # Mask the first one to four velocity observations of the receiver.
    # Use the unmasked lower neighbour and measure every later prediction
    # against the original, synchronous teacher. No delayed ground truth.
    clips=[]
    for name,a in rows:
        if 'Column' not in name:continue
        for lag in range(1,5):
            goal=a[lag+1:lag+13,36:,:3]
            base=a[0,36:,:3]
            prior=a[lag,:-36,:3]-a[lag-1,:-36,:3]
            clips.append((base,prior,goal))
    return [np.concatenate(t,axis=-2) for t in zip(*clips)]
def evaluate(dataset,pars,gain):
    p0,sender,truth=dataset
    q=p0.copy()
    z=np.zeros_like(p0)
    u=np.zeros_like(p0)
    du=np.zeros_like(p0)
    total=A=b=0.
    for k,target in enumerate(truth):
        u*=pars[0];du*=pars[0]
        u[:,1]+=pars[1]
        if k==0:
            u[:,1]+=pars[2]
            u+=sender*gain
            du+=sender
        q+=u;z+=du
        delta=q-target
        dv=u-(target-(truth[k-1] if k else p0))
        A+=(z*z+25*du*du).sum()
        b+=(z*delta+25*du*dv).sum()
        total+=(delta*delta).sum()
    return float(np.sqrt(total/len(truth)/len(p0))),float(gain-b/A)
def fit():
    report=json.loads((here/'fit.json').read_text())
    pars=report['travel']
    sets={s:gaps(bank(s)) for s in ('train','valid')}
    _,weight=evaluate(sets['train'],pars,0.)
    result={'sender':weight}
    for split,d in sets.items():
        result[split]=dict(clips=len(d[0]),before_mm=evaluate(d,pars,0.)[0],after_mm=evaluate(d,pars,weight)[0])
    # Learn the ranges of activity for the lateral expert from the fitted bed
    # and the recorded receiver cohort, instead of fixing a runtime velocity.
    bed=json.loads((here.parents[1]/'13-EXAMM-10'/'Train'/'DEM'/'bed.json').read_text())
    result.update(own=bed['own'],neighbour=bed['surface'])
    print(result)
    (here/'arrival.json').write_text(json.dumps(result,indent=2)+'\n')
    (here/'Arrival.hlsl').write_text(f"""// Trained recurrent arrival head. The input is pooled message / pooled confidence.
float3 groupMotion(float3 own,float4 message){{
    float quiet=any(own!=0.f)?0.f:1.f;
    float3 incoming=message.xyz/max(message.w,1.e-7f);
    return flight(own,quiet)+({weight:.9e}f)*quiet*incoming;
}}
bool relayDomain(float own,float adjacent){{
    return own<{bed['own']:.9e}f && adjacent>{bed['surface']:.9e}f;
}}
""")
if __name__=='__main__':fit()
