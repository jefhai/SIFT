"""Recover missing velocity scores for EXAMM - 10 with the unmodified executable."""
import os,sys,csv,json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
os.environ.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
import numpy as np
here=Path(__file__).resolve().parent
src=here.parents[1]
sys.path.insert(0,str(src/'09-EXAMM-6'/'Paper'))
from records import sha256,index_test,read_scene
from evaluate import predict
from metrics import rmse

def speed(pred,truth):
    err=(np.diff(pred,axis=0)-np.diff(truth,axis=0))/.0025
    return np.sqrt(np.square(err).sum(-1).mean(-1))

def baseline(root,data,work,tail=0):
    exe=root/'Frozen.exe'
    provenance=json.loads((root/'Provenance.json').read_text())
    assert sha256(exe)==provenance['exe_sha256'] and provenance['arm']=='Hybrid'
    jobs=[]
    for d in (2,3):
        path,offsets=index_test(data,d)
        with (root/f'Frozen-{d}'/'trajectories.csv').open() as f:
            prior=list(csv.DictReader(f))
        for j,offset in enumerate(offsets):
            jobs.append((d,j+1,path,offset,prior[j]))
    jobs.sort(key=lambda job:-float(job[-1]['process_wall_s']))
    # Optional second CPU pair after model scoring has finished. Precompute
    # disjoint short jobs while the first pair is still running longer cases.
    if tail:
        assert 1<=tail<130
        jobs=jobs[-tail:][::-1]
        assert all(not (work/f'baseline-{d}-{idx:03}').exists() for d,idx,*_ in jobs)
    def score(job):
        d,idx,path,offset,prior=job
        folder=work/f'baseline-{d}-{idx:03}'
        folder.mkdir(parents=True,exist_ok=True)
        record=folder/'score.json'
        if not record.is_file():
            x=read_scene(path,offset,d)
            pred,_=predict(exe,folder,x[:2],300)
            pos=rmse(pred,x[1:])
            assert abs(float(pos.mean())-float(prior['roll_avg']))<1e-6
            vel=speed(pred,x[1:])
            record.write_text(json.dumps([d,idx,float(vel.mean()),float(vel[-1])]))
            (folder/'pred.bin').unlink()
        return json.loads(record.read_text())
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows=list(pool.map(score,jobs))
    if tail:
        assert len(rows)==tail
        return
    assert len(rows)==130
    with (work/'baseline.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['dim','trajectory','mean_velocity_rmse','final_velocity_rmse'])
        w.writerows(sorted(rows))
    print('Baseline velocity replay complete')

if __name__=='__main__':baseline(*map(Path,sys.argv[1:4]),tail=int(sys.argv[4]) if len(sys.argv)>4 else 0)
