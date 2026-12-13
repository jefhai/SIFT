"""Fit material parameters to complete training sequences only."""
import argparse, csv, hashlib, struct, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent/'Paper'))
from records import decode
from metrics import metrics

def samples(root, d, count):
    path = root / (('Sand' if d==2 else 'Sand-3D')+'-train-part.tfrecord')
    with path.open('rb') as f:
        for i in range(count):
            n = struct.unpack('<Q', f.read(12)[:8])[0]
            data = f.read(n)
            if len(data)!=n or len(f.read(4))!=4:
                raise ValueError('Incomplete training record')
            yield i, decode(data,d), hashlib.sha256(data).hexdigest()

def score(job):
    i, a, sha, params = job
    d = a.shape[2]
    start = time.perf_counter()
    with tempfile.TemporaryDirectory() as wd:
        seed, pred = Path(wd)/'seed.bin', Path(wd)/'pred.bin'
        seed.write_bytes(struct.pack('<II',len(a[0]),d)+a[:2].astype('<f4').tobytes())
        proc = subprocess.run([args.exe, seed, pred, '300', *map(str,params)], capture_output=True)
        row = dict(dim=d, sequence=i, sha256=sha, shear=params[0], friction=params[1],
                   wall=params[2], cells=params[3], substeps=params[4])
        if proc.returncode:
            if b'Unstable integration' not in proc.stderr:
                raise RuntimeError(proc.stderr)
            row['roll_avg']=float('inf')
        else:
            row.update(metrics(np.fromfile(pred,dtype='<f4').reshape(301,-1,d),a[1:]))
        print(d,i,params,round(row['roll_avg'],6),round(time.perf_counter()-start,2),flush=True)
        return row

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--data',required=True,type=Path)
    p.add_argument('--exe',required=True,type=Path)
    p.add_argument('--out',required=True,type=Path)
    p.add_argument('--workers',type=int,default=5)
    args=p.parse_args()
    with ThreadPoolExecutor(args.workers) as pool, args.out.open('x',newline='') as out:
        writer=None
        for d in (2,3):
            data=list(samples(args.data,d,4 if d==2 else 3))
            n=80 if d==2 else 36
            wall=.2 if d==2 else .5
            candidates=[(136.038,.5036,wall,n,s) for s in (25,18,14)]
            for row in pool.map(score,[(i,a,sha,c) for c in candidates for i,a,sha in data]):
                if not writer:
                    writer=csv.DictWriter(out, list(row)[:8]+['roll_avg','roll_future','final','deposit','ke_peak_ratio','ke_mae'],lineterminator='\n')
                    writer.writeheader()
                writer.writerow(row)
                out.flush()
