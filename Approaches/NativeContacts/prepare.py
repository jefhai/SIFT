"""Prepare physical observations only. No model, prior weights or optimizer."""
import hashlib, json, sys
from pathlib import Path
import numpy as np
from unittest.mock import patch
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'19-EXAMM-16/Data'))
import contacts

# The same matched profiles as the previous coefficient sweep.
def profiles(train):
    bases=([(.56,.30,.68,.02),(.72,.36,1.,.055),(.40,.23,.35,0.),(.72,.34,1.35,.12)]
           if train else [(.64,.28,.83,.04),(.64,.31,1.18,.01)])
    rows=[]
    for s,k,f,r in bases:
        if train:
            axes=[(.40 if k>.25 else .25,.95 if k>=.34 else .72 if k>.26 else .56),
                  (.35*s,s),(.35,1.35),(0.,.12)]
        else:
            axes=[(.32,.76),(.47*s,.93*s),(.49,1.18),(.01,.09)]
        for i,values in enumerate(axes):
            for v in values:
                row=[s,k,f,r]
                row[i]=v
                assert row[0]*.35<=row[1]<=row[0], row
                rows.append(row)
    return np.array(rows)


# EXAMM-17's original NumPy fixture generator and contact teacher.
DT=1/1200
SEED=170712
def fixtures(seed,n):
    """Randomized slip reversals, normal impacts, rolling and driven contacts.
    All profiles are held fixed for a window, with no material or scene labels."""
    rng=np.random.default_rng(seed)
    rand=lambda a,b:rng.uniform(a,b,(1,n))
    static=rand(.1,1.2)
    sliding=.05+(static-.05)*rand(0,1)
    wall=rand(0,1)<.55
    t=np.arange(16)[:,None]*DT
    kind=np.arange(n)%6
    approach=rand(-.6,3.4)*np.exp(-t*rand(40,520))
    slip=10**rand(-4,.3)*np.abs(np.cos(t*rand(0,760)))
    roll=10**rand(-5,-.15)*np.abs(np.sin(t*rand(0,820)))
    load=10**rand(-2.3,-.1)
    normal=load*(1+.4*np.sin(t*rand(1,820)))
    approach=np.where(kind<2,approach,rand(-.03,.03)*np.cos(550*t))
    normal=np.where(kind<2,np.maximum(approach,normal),normal)
    slip=np.where(kind==3,rand(0,.006)*(1+np.cos(800*t)),slip)
    slip=np.where(kind==4,rand(.05,.85)*np.abs(np.cos(t*rand(200,540))),slip)
    roll=np.where(kind==5,slip*.9,roll)
    return np.stack(np.broadcast_arrays(static,sliding,rand(0,.15),rand(0,1),rand(10,80),
                   rand(.8,1.6),np.where(wall,0,rand(.8,1.6)),rand(-.25,.03),approach,slip,roll,normal),axis=-1)


def teacher(a):
    """Reduced-mass stick/slide return map. The two demand states carry shear
    and rolling history. Target normal recovery uses implicit compliance."""
    ms,mk,mr,e,k,r,b,gap,v,slip,roll,pressure=a.transpose(2,0,1)
    inv=(r**-3+np.where(b>0,1/np.maximum(.1,b)**3,0))/(4*np.pi/3*1600e-9)
    z=k*inv*DT**2
    z=z/(1+z)
    p=np.maximum(pressure,.00001)
    # The previous load rather than the unknown next impulse is available at inference.
    prev=np.vstack([np.zeros_like(pressure[0]),pressure[:-1]])
    u=lambda x,w:x/(np.abs(x)+w)
    x=np.stack([ms,mk,6*mr,e,z,u(v,.1),u(slip,.04),u(roll,.04),u(prev,.02),
                u(-gap,.03),(b==0).astype(float)],axis=2)
    shear=np.zeros_like(p[0]); spin=np.zeros_like(shear)
    labels=[]
    for i in range(len(x)):
        # Impulse divided by reduced mass, sphere I=2/5 mr^2.
        shear=.88*shear+slip[i]/3.5
        spin=.90*spin+roll[i]/2.5
        sliding=shear>ms[i]*p[i]
        rolling=spin>mr[i]*p[i]
        shear=np.where(sliding,mk[i]*p[i],shear)
        spin=np.minimum(spin,mr[i]*p[i])
        # Dissipative mobilization through the transition to full rolling.
        ratio=np.where(rolling,1.,.8+.2*spin/(mr[i]*p[i]+1.e-8))
        labels.append(np.stack([sliding.astype(float),ratio,e[i],.1+.8*z[i]],axis=-1))
    return x,np.stack(labels)

def pack16(raw):
    # Hold previous observations fixed for native BPTT. During selection
    # reconstruct them from the predicted motion and the recorded drive.
    s,k,m,r,w,p,imp,drive,v,q,vn,qn=raw.transpose(2,0,1)
    f=lambda x:x/(.025+abs(x))
    slip=v-q
    x=np.stack([2*s-1,2*k-1,(m-.8)*2*w,r*12,w,p*100,imp*5,
                f(abs(slip)),f(abs(q)),f(slip)*f(q)],axis=2)
    # Store true contact speeds, not target gains inferred by an old model.
    y=np.stack([v,q,vn,qn,drive],axis=2)
    return np.concatenate([x,y],axis=2)
def pack17(raw):
    x,y=teacher(raw)
    return np.concatenate([x,2*y-1],axis=2)
def save(dst,name,a):
    path=dst/(name+'.bin')
    data=np.ascontiguousarray(a.transpose(1,0,2),dtype='<f4')
    assert np.isfinite(data).all()
    data.tofile(path)
    return dict(shape=data.shape,sha256=hashlib.sha256(data.tobytes()).hexdigest())
def prepare(root,bulk):
    for v in [16,17]:
        d=root/str(v)
        d.mkdir(exist_ok=True,parents=True)
        if v==16:
            parts=[]
            for s,n in [('train',60),('valid',20)]:
                regular=contacts.simulate(s,n)
                with patch.object(contacts,'materials',return_value=profiles(s=='train')):
                    pairs=contacts.simulate(s,n)
                parts.append(pack16(np.concatenate([regular,pairs],axis=1)))
            train,valid=parts
        else:
            dense=np.load(bulk,allow_pickle=False)['contacts'].astype(float)
            assert dense.shape==(16,4641,12)
            train=pack17(np.concatenate([fixtures(SEED,9600),dense],axis=1))
            valid=pack17(fixtures(SEED+1,1600))
        rng=np.random.default_rng(64100+v)
        audit={}
        for name,a in [('train',train),('valid',valid)]:
            idx=rng.permutation(a.shape[1])
            audit[name]=save(d,name,a[:,idx])
        fields=[f'x{i:02}' for i in range(10+(v==17))]+[f'y{i:02}' for i in range(4)]
        (d/'schema.csv').write_text(','.join(fields)+'\n'+','.join('0' for _ in fields)+'\n'+','.join('1' for _ in fields)+'\n')
        (d/'manifest.json').write_text(json.dumps(audit,indent=2)+'\n')
        print(v,train.shape,valid.shape,flush=True)
if __name__=='__main__':
    prepare(Path(sys.argv[1]),Path(sys.argv[2]))
