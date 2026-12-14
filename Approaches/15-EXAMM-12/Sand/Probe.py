"""Small deterministic checks on the locked network, with no dataset targets."""
from Score import *

def probe(work):
    model=Relay(work)
    locked=check(work)
    records=[]
    for d in (2,3):
        w,layers=locked[d]
        side=.8 if d==2 else .6
        center=np.full((2,1,d),side*.5,'f')
        def run(x):
            y=model(x,w,40,layers)
            assert y is not None and np.isfinite(y).all() and np.array_equal(y[0],x[1])
            return y
        fall=run(center)
        assert np.array_equal(run(center),fall)
        lateral=float(np.max(np.abs((fall-fall[:1])[...,[j for j in range(d) if j!=1]])))
        acceleration=float(2*(fall[-1,0,1]-fall[0,0,1])/(40*41*.0025**2))
        # One moving point heads toward the low x face. Repeat after reflection.
        left=center.copy()
        left[:,0,0]=[.05125,.04750]
        right=left.copy()
        right[...,0]=side-left[...,0]
        a,b=run(left),run(right)
        b[...,0]=side-b[...,0]
        reflection=float(np.max(np.linalg.norm(a-b,axis=-1)))
        assert np.all(np.diff(fall[:,0,1])<0)
        records.append([d,lateral,acceleration,reflection,float(a[:,0,0].min())])
        print(records[-1])
    with (here/'Results'/'probe.csv').open('w',newline='') as f:
        log=csv.writer(f,lineterminator='\n')
        log.writerow(['dim','max_lateral_drift_m','effective_acceleration_m_s2','max_mirror_difference_m','min_x_m'])
        log.writerows(records)
if __name__=='__main__':probe(Path(sys.argv[1]))
