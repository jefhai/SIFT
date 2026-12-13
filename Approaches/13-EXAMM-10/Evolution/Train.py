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
from Samples import auxiliary, digest, transmission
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

def material(samples,split,n):
    src=samples/(split+'.bin')
    all_rows=np.memmap(src,mode='r',dtype='<f4').reshape(-1,L,47)
    counts=np.zeros(len(all_rows),dtype=int)
    for i in range(0,len(counts),2048):
        counts[i:i+2048]=transmission(all_rows[i:i+2048]).sum(-1)
    rng=np.random.default_rng(52871 if split=='train' else 90149)
    # Interleave one event window and two general draws. Hybrid takes
    # exactly the first half of each pure arm's ordered selection.
    assert n%3==0 and len(counts)>=n
    indirect=np.flatnonzero(counts>0)
    hard=rng.permutation(indirect)[:n//3]
    pool=np.ones(len(counts),bool)
    pool[hard]=False
    rest=rng.permutation(np.flatnonzero(pool))[:n-len(hard)]
    ids=np.empty(n,np.int64)
    special=np.arange(0,3*len(hard),3)
    ids[special]=hard
    ids[np.delete(np.arange(n),special)]=rest
    block=all_rows[ids]
    assert len(set(ids))==n
    flags=transmission(block).astype(np.uint8)
    x=auxiliary(block)
    assert np.isfinite(x).all() and np.isfinite(block).all()
    assert flags.sum()>0, f'Missing receiver events in {src}'
    return x,flags,dict(total=len(counts),used=n,available_events=int(counts.sum()),
                        event_windows=len(indirect),selected_events=int(flags.sum()),
                        selected_event_windows=int(flags.any(1).sum()),sha256=digest(src),indices=ids.tolist())

def run(args):
    out=args.output.resolve()
    out.mkdir(parents=True,exist_ok=False)
    arrays={}
    sources={}
    materials=['DEM','MPM'] if args.arm=='Hybrid' else [args.arm]
    for split,limit in [('train',args.train),('valid',args.valid)]:
        # Equal populations and identical budgets in the three controlled arms.
        assert limit%6==0
        batches,masks,meta=[],[],{}
        for name in materials:
            batch,mask,details=material(args.dem if name=='DEM' else args.mpm,split,limit//len(materials))
            batches.append(batch)
            masks.append(mask)
            meta[name]=details
            print(split,name,'all events',details['available_events'],'selected',details['selected_events'],flush=True)
        data=np.stack(batches,axis=1).reshape(limit,L,I+O)
        flags=np.stack(masks,axis=1).reshape(limit,L)
        arrays[split]=data
        data.tofile(out/(split+'.bin'))
        flags.tofile(out/(split+'.mask'))
        sources[split]=dict(used=len(data),materials=meta,order=materials,selected_events=int(flags.sum()),
                            selected=digest(out/(split+'.bin')),mask=digest(out/(split+'.mask')))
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
    (archive/'sources.json').write_text(json.dumps(dict(arm=args.arm,chosen=selection,sources=sources,**summary),indent=2)+'\n')
    for f in ['winner.json','parity.bin']:
        shutil.copyfile(archive/selection/f,archive/f)
    print('Selected',selection)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('exe',type=Path)
    p.add_argument('dem',type=Path)
    p.add_argument('mpm',type=Path)
    p.add_argument('arm',choices=['DEM','MPM','Hybrid'])
    p.add_argument('output',type=Path)
    p.add_argument('--seeds',nargs='+',type=int,default=[10007,10103,10211,10321,10427])
    p.add_argument('--budget',type=int,default=400)
    p.add_argument('--iterations',type=int,default=4)
    p.add_argument('--train',type=int,default=108)
    p.add_argument('--valid',type=int,default=84)
    p.add_argument('--workers',type=int,default=5)
    run(p.parse_args())
