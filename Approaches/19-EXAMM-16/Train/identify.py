"""Offline inverse contact test on matched synthetic trajectories."""
import json
from fit import ROOT, Response, trajectory, simulate, DT, save, torch, np

def coefficients(z):
    s,k,f,r=torch.sigmoid(z).unbind(-1)
    s=.25+.70*s
    return torch.stack([s,s*(.35+.65*k),.35+f,.12*r],-1)

def predict(net,observed,params):
    # Each experiment repeats all unknown profiles in the same order.
    t,n,_=observed.shape
    x=torch.cat([params.repeat(n//len(params),1).expand(t,-1,-1),observed],-1)
    return trajectory(net,x)

def estimate(net,observed,n):
    # Only covariates, initial states, and observed speeds are passed in.
    z=torch.zeros(n,4,requires_grad=True)
    opt=torch.optim.Adam([z],lr=.11)
    target=observed[...,6:8]
    for _ in range(120):
        residual=predict(net,observed,coefficients(z))-target
        loss=(residual/(.025+.2*target.abs())).square().mean()
        opt.zero_grad()
        loss.backward()
        opt.step()
    return coefficients(z).detach()

def event(vq,ramp):
    v,q=vq.T
    if ramp:
        active=np.abs(v-q)>=.005
    else:
        active=np.maximum(np.abs(v),np.abs(q))<=.01
    hits=np.flatnonzero(active[:-2]&active[1:-1]&active[2:])
    return round((int(hits[0])+1)*DT*1000,4) if len(hits) else None

def main():
    weights=json.loads((ROOT/'Train/weights.json').read_text())
    net=Response(len(weights['input.bias']))
    net.load_state_dict({k:torch.tensor(v) for k,v in weights.items()})
    net.eval().requires_grad_(False)
    data=torch.tensor(simulate('test',30))
    n=data.shape[1]//30
    observed=data[:,:,4:]
    # Hold out ten complete experiments at a time (both contact types).
    fits=[]
    predictions=[]
    for fold in range(3):
        lo=fold*10*n
        hi=lo+10*n
        params=estimate(net,torch.cat([observed[:,:lo],observed[:,hi:]],1),n)
        fits.append(params)
        predictions.append(predict(net,observed[:,lo:hi],params))
    fit=torch.stack(fits)
    truth=data[0,:n,:4]
    test=observed
    target=test[...,6:8]
    predicted=torch.cat(predictions,1)
    known=predict(net,test,truth)
    rows=[]
    for i in range(n):
        row={'profile':i+1}
        for j,k in enumerate(['static','sliding','surface','rolling']):
            row[k+'_true']=round(float(truth[i,j]),6)
            row[k+'_estimate']=round(float(fit[:,i,j].mean()),6)
            for fold in range(3):
                row[k+'_fold'+str(fold)]=round(float(fit[fold,i,j]),6)
        for k,p in [('known',known),('estimated',predicted)]:
            err=p[:,i::n]-target[:,i::n]
            row[k+'_speed_rmse_mm_s']=round(1000*err.square().mean().sqrt().item(),5)
        rows.append(row)
    results=ROOT/'Results'
    save(results/'identification.csv',rows)
    onset=[]
    for j in range(30*n):
        group=j//n
        if group%5 not in (0,2):continue
        ramp=group%5==2
        row=dict(profile=j%n+1,group=group,contact='wall' if group%10<5 else 'pair',
                 event='ramp_slip' if ramp else 'slide_stop')
        for k,p in [('teacher',target),('known',known),('estimated',predicted)]:
            vq=p[:,j].numpy()
            row[k+'_ms']=event(vq,ramp)
            row[k+'_travel_mm']=round(float(np.abs(vq[:,0]).sum())*DT*1000,6)
        onset.append(row)
    save(results/'onset.csv',onset)
    print('Coefficient MAE',torch.mean(abs(truth-fit),dim=(0,1)).tolist())
    for name in ['ramp_slip','slide_stop']:
        group=[r for r in onset if r['event']==name]
        print(name,len(group),[sum(r[k+'_ms'] is not None for r in group) for k in ('teacher','known','estimated')])

if __name__=='__main__': main()
