"""Select an EXACT node topology before downstream fine-tuning."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

import numpy as np

I, O, L = 20, 8, 8
NAMES = [f"x{k:02}" for k in range(I)] + [f"y{k:02}" for k in range(O)]

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def verify(folder,valid,score=True):
    topology=json.loads((folder/'winner.json').read_text())
    refs=np.fromfile(folder/'parity.bin',dtype='<f4').reshape(16,L,I+O)
    assert np.array_equal(refs[:,:,:I],valid[:16,:,:I])
    nodes=topology['nodes']
    cache=np.zeros((len(valid),len(nodes)),dtype=np.float64)
    incoming=[[] for _ in nodes]
    for e in topology['edges']:
        assert e['lag']==1 or (e['lag']==0 and e['src']<e['dst'])
        incoming[e['dst']].append(e)
    assert topology['state']==sorted({e['src'] for e in topology['edges'] if e['lag']})
    assert 1<=len(topology['state'])<=4
    assert sorted(n['output'] for n in nodes if n['output']>=0)==list(range(O))
    output=np.empty((len(valid),L,O))
    for t in range(L):
        vals=np.empty_like(cache)
        for j,n in enumerate(nodes):
            v=np.full(len(valid),n['bias'],dtype=np.float64)
            if n['input']>=0:
                v+=valid[:,t,n['input']]
            for e in incoming[j]:
                v+=e['weight']*(cache if e['lag'] else vals)[:,e['src']]
            vals[:,j]=np.tanh(v)
            if n['output']>=0:
                output[:,t,n['output']]=vals[:,j]
        cache=vals
    mse=np.mean((output-valid[:,:,I:])**2)
    delta=np.max(abs(output[:16]-refs[:,:,I:]))
    if score:
        assert abs(mse-topology['valid_mse'])<1e-10
    assert delta<1e-6
    return dict(parity_max_abs=float(delta),replayed_mse=float(mse))

def run(args):
    out=args.output.resolve()
    out.mkdir(parents=True,exist_ok=False)
    arrays={}
    sources={}
    for split,limit in [('train',args.train),('valid',args.valid)]:
        src=args.samples/(split+'.bin')
        all_rows=np.fromfile(src,dtype='<f4').reshape(-1,L,I+O)
        assert np.isfinite(all_rows).all() and len(all_rows)>=16
        indices=np.linspace(0,len(all_rows)-1,min(limit,len(all_rows)),dtype=int)
        data=arrays[split]=all_rows[indices]
        data.tofile(out/src.name)
        sources[split]=dict(total=len(all_rows),used=len(data),sha256=digest(src),
                            selected=digest(out/src.name),indices=indices.tolist())
    with (out/'schema.csv').open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(NAMES)
        writer.writerows(arrays['train'][0])
    archive=out/'Winners'
    archive.mkdir()
    ranks=[]
    for seed in args.seeds:
        name=f'Node-{seed}'
        flags=['--number_threads','1','--training_filenames','schema.csv','--validation_filenames','schema.csv',
               '--time_offset','0','--normalize','none','--input_parameter_names',*NAMES[:I],
               '--output_parameter_names',*NAMES[I:],'--number_islands','2','--island_size','6',
               '--sift_budget',str(args.budget),'--max_genomes',str(args.budget*2+128),'--genome_size_log','0',
               '--max_wallclock_seconds','3600','--bp_iterations',str(args.iterations),'--num_mutations','3',
               '--min_recurrent_depth','1','--max_recurrent_depth','1','--possible_node_types','simple',
               '--std_message_level','ERROR','--file_message_level','NONE','--output_directory',name]
        print('Search',name,flush=True)
        at=time.monotonic()
        subprocess.run([str(args.exe.resolve()),*flags],cwd=out,env={**os.environ,'SIFT_SEARCH_SEED':str(seed)},check=True)
        elapsed=time.monotonic()-at
        folder=out/name
        check=verify(folder,arrays['valid'])
        with (folder/'candidates.csv').open() as f:
            scores=list(csv.DictReader(f))
        best=min(scores,key=lambda row:float(row['selection']))
        assert int(best['id'])==json.loads((folder/'winner.json').read_text())['id']
        assert len(scores)==args.budget and float(best['selection'])<1000
        files=['winner.json','winner.bin','parity.bin','candidates.csv']
        meta=dict(seed=seed,budget=args.budget,iterations=args.iterations,best=best,
                  eligible=sum(float(r['selection'])<1000 for r in scores),**check,
                  sha256={k:digest(folder/k) for k in files})
        dest=archive/name
        dest.mkdir()
        for f in files:
            shutil.copyfile(folder/f,dest/f)
        (dest/'audit.json').write_text(json.dumps(meta,indent=2)+'\n')
        ranks.append((float(best['selection']),name))
        print('Eligible',meta['eligible'],'max error',check['parity_max_abs'],'seconds',round(elapsed,3),flush=True)
    selection=min(ranks)[1]
    (archive/'sources.json').write_text(json.dumps(dict(chosen=selection,sources=sources),indent=2)+'\n')
    for f in ['winner.json','parity.bin']:
        shutil.copyfile(archive/selection/f,archive/f)
    print('Selected',selection)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('exe',type=Path)
    p.add_argument('samples',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--seeds',nargs='+',type=int,default=[8101,8543])
    p.add_argument('--budget',type=int,default=100)
    p.add_argument('--iterations',type=int,default=6)
    p.add_argument('--train',type=int,default=192)
    p.add_argument('--valid',type=int,default=128)
    run(p.parse_args())
