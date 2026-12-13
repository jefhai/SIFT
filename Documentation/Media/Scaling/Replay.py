"""Run the frozen Sand executable on the verified test objects and cache all frames."""
import argparse
import csv
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[2] / 'Approaches'
sys.path.insert(0, str(SRC / '09-EXAMM-6' / 'Paper'))
from evaluate import predict
from metrics import rmse
from records import index_test, read_scene, check_sizes, sha256

def replay(args, model, dim):
    key = f'{model}-{dim}'
    original = SRC / '10-EXAMM-7' / 'Results' / 'Sand' / key
    binary = (args.exe / (model+'.exe')).resolve(strict=True)
    digest = sha256(binary)
    recorded = json.loads((original / 'summary.json').read_text())
    print(key, digest, 'archived binary', digest == recorded['exe_sha256'], flush=True)
    path, offsets = index_test(args.data, dim)
    with (original / 'trajectories.csv').open() as src:
        expected = list(csv.DictReader(src))
    scratch = args.scratch / key
    scratch.mkdir(parents=True, exist_ok=False)
    def one(i):
        folder = scratch / str(i+1)
        folder.mkdir()
        x = read_scene(path, offsets[i], dim)
        y, seconds = predict(binary, folder, x[:2], 300)
        errors = rmse(y, x[1:])
        goal = expected[i]
        if (int(goal['trajectory']) != i+1 or int(goal['particles']) != x.shape[1]
                or abs(float(errors.mean())-float(goal['roll_avg'])) > 2e-7
                or abs(float(errors[-1])-float(goal['final'])) > 2e-7):
            raise ValueError(f'Frozen rollout diverged on {key} trajectory {i+1}')
        if dim == 3 and model == 'Graph':
            x[1:].tofile(folder / 'reference.bin')
        return i+1, x.shape[1], seconds, errors
    with ThreadPoolExecutor(args.workers) as pool:
        rows = []
        for row in pool.map(one, range(len(offsets))):
            rows.append(row)
            if len(rows)%10 == 0:
                print(key, len(rows), flush=True)
    if sha256(binary) != digest:
        raise ValueError('Executable changed')
    check_sizes(dim, [row[1] for row in rows])
    with (scratch / 'times.csv').open('w', newline='') as f:
        out = csv.writer(f, lineterminator='\n')
        out.writerow(['trajectory','particles','process_wall_s','workers','exe_sha256'])
        out.writerows([i,n,t,args.workers,digest] for i,n,t,_ in rows)
    if model == 'Graph' and dim == 3:
        with (HERE / 'Graph-3-rmse.csv').open('w', newline='') as f:
            out=csv.writer(f,lineterminator='\n')
            out.writerow(['step', *range(1, len(rows)+1)])
            for j, vals in enumerate(zip(*(row[3] for row in rows))):
                out.writerow([j,*map(float,vals)])

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--exe', type=Path, required=True)
    p.add_argument('--data', type=Path, required=True)
    p.add_argument('--scratch', type=Path, required=True)
    p.add_argument('--workers', type=int, default=6)
    args=p.parse_args()
    for m in ['Graph','Uniform']:
        for d in [3,2]:
            replay(args,m,d)
