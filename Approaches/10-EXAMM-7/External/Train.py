"""Train EXAMM-7 external forces on independent contact and flight observations."""
from pathlib import Path
import csv, json, os
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[key]="1"
import numpy as np

ROOT=Path(__file__).resolve().parent
CORPUS=ROOT.parent.parent/'09-EXAMM-6'/'Data'
SPLITS=('train','validation','test')
def table(path):
    return np.atleast_1d(np.genfromtxt(path,delimiter=',',names=True))

def read(splits=SPLITS):
    contacts={s:[] for s in splits}
    flight={s:[] for s in splits}
    with (CORPUS/'manifest.csv').open() as f:
        for case in csv.DictReader(f):
            p=CORPUS/case['folder']
            s=case['split']
            if s not in contacts: continue
            a=table(p/'contacts.csv')
            x=[a[k] for k in ('dt','r','gap','ny','approach','slip','angular','clearance','packing','pressure','mu','step')]
            contacts[s].append(np.column_stack(x+[a['jn']/a['mass'],a['jt']/a['mass']]))
            inter=table(p/'impulses.csv')
            free=(inter['ticks']==0)
            for k in ['px','py','pz','tx','ty','tz']: free &= inter[k]==0
            initial=table(p/'input.csv')
            state=table(p/'states.csv')
            def vel(q): return np.column_stack([q[k] for k in ('vx','vy','vz')])
            speeds=np.vstack((vel(initial),vel(state))).reshape(-1,len(initial),3)
            accel=np.diff(speeds,axis=0).reshape(-1,3)/float(case['dt'])
            assert np.all(inter['i']==state['i']) and np.all(inter['frame']+1==state['frame'])
            flight[s].append(accel[free])
    return [{s:np.vstack(d[s]) for s in splits} for d in (contacts,flight)]

def static(s,g):
    # Independent sphere against a horizontal or vertical infinite plane.
    # Tangential motion is on the horizontal axis for floor, downward on wall.
    cfg=ROOT/'Inputs'/f'{SPLITS.index(s)+1:03d}-Fixed-Planes-{s.title()}'/'input.json'
    settings=json.loads(cfg.read_text())
    assert settings['split']==s
    rng=np.random.default_rng(settings['seed'])
    n=settings['count']
    u=lambda: rng.random(n)
    r=.00055+.00075*u()
    m=1600*4*np.pi*r**3/3
    dt=1/(480*2**rng.integers(0,3,n))
    ny=rng.integers(0,2,n)
    mu=.25+.46*u()
    if settings['material']=='floor_and_side': mu=np.where(ny,.53,.38)
    v0=2*u()**2
    slip=3*u()**2
    gap=np.where(u()<.5,0,dt*v0*u()*1.1)
    steps=1042
    h=dt/steps
    depth=-gap.copy()
    v=v0.copy()
    t=slip.copy()
    xi=np.zeros(n)
    jn=np.zeros(n)
    jt=np.zeros(n)
    cn=.30*np.sqrt(220*m)
    ct=.13*np.sqrt(121*m)
    for _ in range(steps):
        active=depth>0
        normal=np.where(active,np.maximum(0,220*depth+cn*v),0)
        xi+=t*h
        drag=np.clip(121*xi+ct*t,-mu*normal,mu*normal)
        xi=np.where(active,(drag-ct*t)/121,0.)
        v+=(g*ny-normal/m)*h
        t+=(g*(1-ny)-3.5*drag/m)*h
        depth+=h*v
        jn+=h*normal
        jt+=h*drag
    z=np.zeros(n)
    return np.column_stack([dt,r,gap,ny,v0,slip,z,z+.02,z,z,mu,z,jn/m,np.abs(jt)/m])

def design(a,decay):
    dt,r,gap,ny,c,u,w,width,k,p,mu,step=a[:,:12].T
    mem=np.zeros((len(a),2))
    for i in np.nonzero(step)[0]:
        mem[i]=decay*mem[i-1]+(1-decay)*np.clip([a[i-1,4]*4,a[i-1,9]*100],-1,1)
    x=np.column_stack([dt*480,r*1000-1,np.clip(gap/dt,-1,3),ny,c,u,w*.04,width*50,k*.25,p*100,mu-.45,mem])
    return np.clip(x,-3,3).astype(np.float32)

def run(x,w):
    h=np.maximum(0,x@w[0]+w[1])
    k=np.maximum(0,h@w[2]+w[3])
    return h,k,k@w[4]+w[5]

def fit(x,y,val):
    rng=np.random.default_rng(283)
    w=[]
    for a,b in [(13,16),(16,8),(8,2)]:
        w.extend([rng.normal(size=(a,b))*np.sqrt(1/a),np.full(b,.025)])
    w=[v.astype(np.float32) for v in w]
    m=[np.zeros_like(v) for v in w]
    q=[v.copy() for v in m]
    weights=1/(.075+y[:,0:1])**.72
    weights=weights*np.array([1.,4.],dtype=np.float32)
    best=np.inf
    count=0
    for epoch in range(320):
        lr=.003*(.075+.925*np.cos(epoch*np.pi/640)**2)
        ids=rng.permutation(len(x))
        for start in range(0,len(ids),512):
            idx=ids[start:start+512]
            a=x[idx]
            h,k,p=run(a,w)
            e=(p-y[idx])*weights[idx]/len(idx)
            d=(e@w[4].T)*(k>0)
            b=(d@w[2].T)*(h>0)
            grads=[a.T@b,b.sum(0),h.T@d,d.sum(0),k.T@e,e.sum(0)]
            count+=1
            for j,f in enumerate(grads):
                m[j]=.9*m[j]+.1*f
                q[j]=.999*q[j]+.001*f*f
                w[j]-=lr*m[j]/(1-.9**count)/(np.sqrt(q[j]/(1-.999**count))+1e-8)
        diff=np.maximum(0,run(val[0],w)[2])-val[1]
        score=np.mean((diff[:,0]**2+4*diff[:,1]**2)/(.075+val[1][:,0])**.72)
        if score<best:
            best=score
            result=[v.copy() for v in w]
    return result,float(best)

def friction(a):
    # Coulomb envelope learned from near-saturated sliding contacts binned by descriptor.
    selected=a[(a[:,12]>.005)&(a[:,5]>.01)]
    rows=[]
    for j in range(10):
        bucket=selected[(selected[:,10]>=.25+j*.046)&(selected[:,10]<.25+(j+1)*.046)]
        if len(bucket)<3:continue
        i=bucket[:,13]/bucket[:,12]
        upper=i>=np.quantile(i,.9)
        rows.append([np.median(bucket[upper,10]),np.median(i[upper])])
    x,y=np.array(rows).T
    return np.polyfit(x,y,1)

if __name__=='__main__':
    obs,flight=read(('train','validation'))
    g=np.median(flight['train'],axis=0)
    print('gravity',g,flush=True)
    data={s:np.vstack([obs[s],static(s,-g[1])]) for s in ('train','validation')}
    fr=friction(data['train'])
    print('friction',fr,flush=True)
    def xy(s,decay): return (design(data[s],decay),data[s][:,12:].astype(np.float32))
    best=np.inf
    for decay in [.65,.2]:
        w,score=fit(*xy('train',decay),xy('validation',decay))
        print('validation',decay,score,flush=True)
        if score<best:
            best=score
            model=dict(weights=[v.tolist() for v in w],gravity=g.tolist(),friction=fr.tolist(),decay=decay)
    (ROOT/'weights.json').write_text(json.dumps(model,indent=2)+'\n')
