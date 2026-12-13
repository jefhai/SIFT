"""Recompute the four extreme held-out EXAMM - 7 Graph trajectories per dimension."""
from pathlib import Path
import argparse,csv,json,os,sys,tempfile
from concurrent.futures import ThreadPoolExecutor

for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key]='1'
import numpy as np

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'Approaches/09-EXAMM-6/Paper'))
from evaluate import predict
from metrics import rmse
from records import index_test,read_scene,sha256,check_sizes

def load(folder):
    with (folder/'trajectories.csv').open() as f:
        return list(csv.DictReader(f))

def replay(dim,args):
    folder=ROOT/'Approaches/10-EXAMM-7/Results/Sand'/f'Graph-{dim}'
    meta=json.loads((folder/'summary.json').read_text())
    if sha256(args.exe)!=meta['exe_sha256']:
        raise ValueError("The frozen executable does not match the scored Graph run")
    rows=load(folder)
    check_sizes(dim,[int(t['particles']) for t in rows])
    path,offsets=index_test(args.data,dim)
    shortlist=sorted(rows,key=lambda x:float(x['roll_avg']))
    short=load(folder.with_name('Graph-2-short')) if dim==2 else []
    def task(index):
        row=shortlist[index]
        key=int(row['trajectory'])
        x=read_scene(path,offsets[key-1],dim)
        assert x.shape[1]==int(row['particles'])
        with tempfile.TemporaryDirectory(dir=args.work) as tmp:
            pred,_=predict(args.exe,Path(tmp),x[:2],300)
            score=float(rmse(pred,x[1:302]).mean())
            if abs(score-float(row['roll_avg']))>1e-7:
                raise ValueError('Long score mismatch')
            blocks=[x[1:302:60]]
            if dim==2:
                resets=[x[1:2]]
                for start in range(0,300,20):
                    y,_=predict(args.exe,Path(tmp),x[start:start+2],20)
                    resets.append(y[1:])
                reset=np.concatenate(resets)
                e=float(rmse(reset,x[1:302])[1:].mean())
                assert int(short[key-1]['trajectory'])==key
                if abs(e-float(short[key-1]['short_avg']))>1e-7:
                    raise ValueError('Short score mismatch')
                blocks.append(reset[::60])
            blocks.append(pred[::60])
            filename=f'{dim}D-{key}.bin'
            np.stack(blocks).astype('<f4').tofile(args.work/filename)
            record=dict(file=filename,dim=dim,rank=index+1,total=len(rows),id=key,
                        n=x.shape[1],rmse=score,short=e if dim==2 else None)
            print(record,flush=True)
            return record
    with ThreadPoolExecutor(max_workers=2) as pool:
        return list(pool.map(task,[0,1,len(rows)-2,len(rows)-1]))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ['data','exe','work']:
        p.add_argument('--'+name,type=Path,required=True)
    args=p.parse_args()
    args.exe=args.exe.resolve(strict=True)
    args.work.mkdir(exist_ok=True,parents=True)
    samples=[t for d in (2,3) for t in replay(d,args)]
    (args.work/'frames.json').write_text(json.dumps(samples,indent=2))
