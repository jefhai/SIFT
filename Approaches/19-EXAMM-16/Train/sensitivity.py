"""Matched one-input sweeps of the frozen recurrent contact model."""
import hashlib
import json
from unittest.mock import patch

from fit import ROOT, Response, trajectory, DT, save, torch, np
import contacts

BASE = [.49, .3332, .77, .032]  # static, absolute sliding, surface factor, rolling
AXES = [('static', .37, .83), ('sliding', .2107, .4312),
        ('surface', .43, 1.25), ('rolling', .006, .10)]
FLOOR_MM = .05


def distances(vq):
    v,q = vq.double().unbind(-1)
    return [a.abs().sum(0).numpy()*DT*1000 for a in (v, v-q)]


@torch.no_grad()
def main():
    contents = (ROOT/'Train/weights.json').read_bytes()
    state = json.loads(contents)
    net = Response(len(state['input.bias']))
    net.load_state_dict({k:torch.tensor(v) for k,v in state.items()})
    net.eval()
    profiles = []
    for i,(_,lo,hi) in enumerate(AXES):
        for value in (lo,hi):
            profiles.append(BASE[:i]+[value]+BASE[i+1:])
    assert all(.35*s <= k <= s for s,k,_,_ in profiles)
    # Reuse test group generation, including loads and initial spin. Replace
    # only the material table, never the teacher response or model weights.
    with patch.object(contacts,'materials',return_value=np.array(profiles)):
        x = torch.tensor(contacts.simulate('test',30))
    n = len(profiles)
    x = x.reshape(48,30,n,12)
    assert torch.equal(x[...,4:8],x[:,:,:1,4:8].expand_as(x[...,4:8]))
    assert torch.equal(x[0,:,:,8:10],x[0,:,:1,8:10].expand_as(x[0,:,:,8:10]))
    wall = x[0,:,0,4].bool()
    y = trajectory(net,x.flatten(1,2)).reshape(48,30,n,2)
    assert torch.isfinite(y).all()
    rows = []
    for i,(name,lo,hi) in enumerate(AXES):
        for contact,mask in [('wall',wall),('pair',~wall)]:
            teacher,pred = [v[:,mask,2*i:2*i+2] for v in (x[...,10:12],y)]
            if name=='surface' and contact=='pair':
                for v in (teacher,pred):
                    assert torch.equal(v[:,:,0],v[:,:,1]), 'surface factor changed a pair'
            for metric,t,p in zip(('travel','slip'),distances(teacher),distances(pred)):
                a,b = t[:,1]-t[:,0],p[:,1]-p[:,0]
                active = np.abs(a)>=FLOOR_MM
                same = active & (np.sign(a)==np.sign(b)) & (np.abs(b)>=FLOOR_MM)
                rows.append(dict(input=name,low=lo,high=hi,contact=contact,metric=metric,
                    groups=len(a),informative=int(active.sum()),agree=int(same.sum()),
                    false_response=int(((~active)&(np.abs(b)>=FLOOR_MM)).sum()),
                    teacher_delta_mm=round(a.mean(),6),model_delta_mm=round(b.mean(),6),
                    delta_mae_mm=round(np.abs(a-b).mean(),6),
                    model_peak_speed_delta_mm_s=round(float((pred[:,:,1]-pred[:,:,0]).abs().max())*1000,6)))
    save(ROOT/'Results/sensitivity.csv',rows)
    print('weights SHA256',hashlib.sha256(contents).hexdigest())
    for row in rows:
        print(*row.values())


if __name__=='__main__':
    main()
