"""Select an EXACT node topology before downstream fine-tuning."""
import argparse
import csv
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

import numpy as np

I, O, L = 20, 8, 32
from concurrent.futures import ThreadPoolExecutor, as_completed
from Samples import auxiliary, digest
NAMES = [f"x{k:02}" for k in range(I)] + [f"y{k:02}" for k in range(O)]

def verify(folder,valid,score=True):
    topology=json.loads((folder/'winner.json').read_text())
    refs=np.fromfile(folder/'parity.bin',dtype='<f4').reshape(16,8,I+O)
    assert np.array_equal(refs[:,:,:I],valid[:16,:8,:I])
    nodes=topology['nodes']
    cache=np.zeros((len(valid),len(nodes)),dtype=np.float64)
    incoming=[[] for _ in nodes]
    for e in topology['edges']:
        assert e['lag']==1 or (e['lag']==0 and e['src']<e['dst'])
        incoming[e['dst']].append(e)
    assert topology['state']==sorted({e['src'] for e in topology['edges'] if e['lag']})
    assert 1<=len(topology['state'])<=4
    assert sorted(n['output'] for n in nodes if n['output']>=0)==list(range(O))
    output=np.empty((len(valid),valid.shape[1],O))
    for t in range(valid.shape[1]):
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
    delta=np.max(abs(output[:16,:8]-refs[:,:,I:]))
    if score:
        assert abs(mse-topology['valid_mse'])<1e-10
    assert delta<1e-6
    return dict(parity_max_abs=float(delta),replayed_mse=float(mse))

def subset(samples,split,n):
    # Draw whole windows from the already stratified case sequence. Cases
    # are sorted by family within each block of ten. Random slots within
    # equal-sized segments spread the sample throughout the complete split.
    all_rows=np.memmap(samples/(split+'.bin'),mode='r',dtype='<f4').reshape(-1,L,47)
    boundaries=np.linspace(0,len(all_rows),n+1,dtype=int)
    rng=np.random.default_rng(52871 if split=='train' else 90149)
    ids=rng.integers(boundaries[:-1],boundaries[1:])
    aux=auxiliary(np.asarray(all_rows[ids]))
    assert np.isfinite(aux).all() and len(aux)>=16
    return aux,ids,len(all_rows)

def run(args):
    out=args.output.resolve()
    out.mkdir(parents=True,exist_ok=False)
    arrays={}
    sources={}
    for split,limit in [('train',args.train),('valid',args.valid)]:
        src=args.samples/(split+'.bin')
        data,indices,total=subset(args.samples,split,limit)
        arrays[split]=data
        data.tofile(out/src.name)
        sources[split]=dict(total=total,used=len(data),sha256=digest(src),
                            selected=digest(out/src.name),indices=indices.tolist())
    with (out/'schema.csv').open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(NAMES)
        writer.writerows(arrays['train'][0])
    archive=out/'Winners'
    archive.mkdir()
    ranks=[]
    def search(seed):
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
        print('Eligible',meta['eligible'],'max error',check['parity_max_abs'],'seconds',round(elapsed,3),flush=True)
        return float(best['selection']),name
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        jobs=[pool.submit(search,seed) for seed in args.seeds]
        for job in as_completed(jobs):
            ranks.append(job.result())
    unique,eligible=set(),set()
    for _,name in ranks:
        with (archive/name/'candidates.csv').open() as f:
            for r in csv.DictReader(f):
                unique.add(r['graph'])
                if float(r['selection'])<1000:
                    eligible.add(r['graph'])
    summary=dict(proposals=args.budget*len(ranks),unique_graphs=len(unique),eligible_graphs=len(eligible))
    print(summary,flush=True)
    selection=min(ranks)[1]
    (archive/'sources.json').write_text(json.dumps(dict(chosen=selection,sources=sources,**summary),indent=2)+'\n')
    for f in ['winner.json','parity.bin']:
        shutil.copyfile(archive/selection/f,archive/f)
    print('Selected',selection)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('exe',type=Path)
    p.add_argument('samples',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--seeds',nargs='+',type=int,default=[9109,9173,9261,9391,9457,9533,9697,9781])
    p.add_argument('--budget',type=int,default=900)
    p.add_argument('--iterations',type=int,default=5)
    p.add_argument('--train',type=int,default=144)
    p.add_argument('--valid',type=int,default=96)
    p.add_argument('--workers',type=int,default=4)
    run(p.parse_args())
