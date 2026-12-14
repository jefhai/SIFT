"""Independent fixed-weight replay and float64 score audit of all 130 scenes."""
from Engine import *
from records import index_test,read_scene
from Refine import rows

def audit(work,data):
    archive=here/'Results'
    lib=ct.CDLL(str((work/'Relay.dll').resolve())).predict
    lib.argtypes=[ct.c_int]*4+[ct.c_void_p]*3
    lib.restype=ct.c_int
    jobs=[]
    for d in (2,3):
        path,records=index_test(data,d)
        lock=json.loads((archive/f'locked{d}.json').read_text())
        previous=json.loads((archive/f'fixed{d}.json').read_text())
        assert previous['hashes']['Relay.dll']==sha256(work/'Relay.dll')
        assert lock['dim']==d and lock['layers']==(14 if d==2 else 10)
        w=np.array(lock['weights'],'f')
        assert np.array_equal(w,np.array(json.loads((work/f'locked{d}.json').read_text())['weights'],'f'))
        for j,(old,offset)in enumerate(zip(rows(archive/f'trajectories{d}.csv'),records),1):
            assert j==int(old['trajectory']) and d==int(old['dim'])
            jobs.append((d,j,path,offset,w,lock['layers'],old))
    assert len(jobs)==130
    jobs.sort(key=lambda a:-a[3][1])
    def run(job):
        d,j,path,offset,w,rounds,old=job
        x=read_scene(path,offset,d)
        n=x.shape[1]
        assert x.shape==(302,n,d) and n==int(old['particles'])
        seed=x[:2].copy()
        y=np.empty((301,n,d),'f')
        y[0]=seed[1]
        status=lib(d,n,300,rounds,seed.ctypes.data,w.ctypes.data,y[1:].ctypes.data)
        assert status==0 and np.isfinite(y).all()
        side=np.float32(.8 if d==2 else .6)
        def crossings(a):
            peak=max(0.,float(-a.min()),float(a.max()-side))
            outside=((a<0)|(a>side)).any(-1)
            return int(outside.any(0).sum()),int(outside.sum()),int(outside[-1].sum()),peak
        count=crossings(y)
        assert count[0]==int(old['outside_ids'])
        # Accumulate squared vector errors by particle in double precision.
        # Velocity differences are the time derivative of the position error.
        error=y.astype('d')-x[1:]
        rmse=lambda z:np.sqrt(np.einsum('tnd,tnd->t',z,z)/n)
        p=rmse(error)
        v=rmse(np.diff(error,axis=0))/.0025
        assert p[0]==0 and len(v)==300
        delta=[abs(float(old[k])-a)for k,a in zip(('roll_avg','roll_future','final','velocity_rmse'),(p.sum()/301,p.sum()/300,p[-1],v.mean()))]
        assert max(delta)<1.e-6,delta
        return [d,j,n,*delta,*count,*crossings(x[1:])]
    with ThreadPoolExecutor(max_workers=8)as pool:
        values=sorted(pool.map(run,jobs))
    with (archive/'audit.csv').open('w',newline='')as f:
        log=csv.writer(f,lineterminator='\n')
        log.writerow('dim scene particles roll_delta future_delta final_delta speed_delta outside_ids outside_positions outside_final max_outside_m reference_ids reference_positions reference_final max_reference_m'.split())
        log.writerows(values)
    for d in (2,3):
        a=np.array([r for r in values if r[0]==d])
        print(d,'max metric deviations',a[:,3:7].max(0),'outside counts and max depths',a[:,7:10].sum(0),a[:,10].max(),a[:,11:14].sum(0),a[:,14].max())
if __name__=='__main__':audit(*map(Path,sys.argv[1:3]))
