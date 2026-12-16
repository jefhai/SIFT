"""Build fixtures, run independent double precision DEM, score saved snapshots."""
import argparse
import concurrent.futures
import csv
import hashlib
import json
import math
from pathlib import Path
import struct
import subprocess
import time
import numpy as np
from metrics import stats, ballistic_center

HERE = Path(__file__).resolve().parent


def packing(column=False):
    # Match the final float32 cast in replay.cjs before switching to doubles.
    r = .0012
    s = 2*r + .000001
    rows = []
    for layer in range(22 if column else 12):
        h = layer*s*math.sqrt(2/3)
        for row in range(-30,31):
            z = (row + (layer%2)/3)*s*math.sqrt(.75)
            for col in range(-25,26):
                x = (col + ((row+layer)&1)/2)*s
                limit=.020 if column else .052 - h/math.tan(24*math.pi/180)
                if math.hypot(x,z) < limit:
                    rows.append([2+x,h+r-.006,z,r]+[0.]*6)
    if not column:
        assert len(rows) == 7557
    return [np.array(rows, np.float32).astype(np.float64)]


def cone():
    return packing()


def pour():
    raw = (HERE/'pour.json').read_bytes()
    assert hashlib.sha256(raw).hexdigest() == 'da46d4efd160edcb3d5a9058eac15eeceaeefb8b7b5f75dbfc1780cc3b8247af'
    data = json.loads(raw)
    assert len(data) == 133 and sum(map(len,data)) == 5043
    return [np.asarray(batch, np.float32).reshape(-1,16)[:,[0,1,2,3,4,5,6,8,9,10]].astype(np.float64)
            for batch in data]


def seed(file, batches):
    with file.open('wb') as f:
        for b in batches:
            f.write(struct.pack('<i',len(b)))
            f.write(b.astype('<f8',copy=False).tobytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work',type=Path)
    parser.add_argument('--jobs',type=int,default=4)
    parser.add_argument('--score',action='store_true',help='reuse completed binary output')
    parser.add_argument('--column',action='store_true',help='independent steep column collapse instead of the paired suite')
    args = parser.parse_args()
    root = args.work.resolve()
    if args.column:
        cases={'column':(packing(column=True),(2.,0.),0,120)}
        jobs=[('column',m,24000,120,1) for m in ['bare','mat']]
    else:
        cases = {'cone':(cone(),(2.,0.),0,160),'pour':(pour(),None,133,120)}
        # All runs are independent. Only the two stiffness probes alter k.
        jobs = [(key,m,12000,400,1) for key in cases for m in ['bare','mat']]
        jobs.extend((key,m,24000,cases[key][-1],1) for key in cases for m in ['bare','mat'])
        jobs.extend(('pour',m,36000,120,9) for m in ['bare','mat'])
        jobs.extend(('pour',m,48000,120,1) for m in ['bare','mat'])
        jobs.append(('cone','bare',48000,20,1))
    centers = {}
    for key,(b,center,_,_) in cases.items():
        centers[key] = center or ballistic_center(b)
        if not args.score:
            seed(root/(key+'.bin'),b)
    print(centers,flush=True)

    def calculate(job):
        key,m,hz,post,k = job
        n = sum(map(len,cases[key][0]))
        path = root / f'{key}-{m}-{hz}-k{k}'
        if not args.score:
            start = time.perf_counter()
            args0 = [str(root/'dem.exe'),str(root/(key+'.bin')),str(path.with_suffix('.bin')),m,str(hz),str(post),str(cases[key][2]),str(k)]
            log = subprocess.check_output(args0,text=True).strip()
            path.with_suffix('.txt').write_text(log)
            print('finished',job,round(time.perf_counter()-start,2),'s, peak overlap fraction',log,flush=True)
        wall,pair = map(float,path.with_suffix('.txt').read_text().split())
        data = np.fromfile(path.with_suffix('.bin'),'<f8').reshape(post//20+1,n,10)
        rows = []
        for i,d in enumerate(data):
            prev = data[i-2,:,:3] if i>=2 else None
            metrics = stats(d[:,:4],d[:,4:7],d[:,7:10],centers[key],prev)
            rows.append(dict(case=key,surface=m,hz=hz,kScale=k,t=i*.5,**metrics,peakWall=wall,peakPair=pair))
        print(job,rows[-1],flush=True)
        return rows

    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        rows = sum(pool.map(calculate,jobs),[])
    filename='column.csv' if args.column else 'dem.csv'
    with (root/filename).open('w',newline='') as f:
        table = csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator='\n')
        table.writeheader()
        table.writerows(rows)


if __name__ == '__main__':
    main()

