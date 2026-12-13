"""Single-worker EXAMM. Fit an effective material readout on training slides."""
import json
import os
import shutil
import subprocess
import argparse
from pathlib import Path
from Samples import *
import re

NAMES=['ra','rb','mred','compression','vn','vt','kn','kt','zn','zt','mu']
def run(exe,out,budget,iterations):
    out.mkdir(exist_ok=False,parents=True)
    fr=fit_friction()
    model=fr['coefficients']
    (out/'friction.txt').write_text(' '.join(map(str,model))+'\n')
    train=load('train',model,12)
    valid=load('valid',model,16)
    print('train, validation rows',*[sum(len(s[3]) for s in samples) for samples in (train,valid)],flush=True)
    write_dataset(out/'train.txt',train)
    write_dataset(out/'valid.txt',valid)
    # EXACT sets its input/output names through its CSV reader. Training data
    # are the chronological variable-length episodes in train.txt and valid.txt.
    with (out/'schema.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(NAMES+['fn','ft'])
        for row in train[:2]:
            w.writerow([*row[3][0],*row[4][0]])
    with (out/'sequences.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['split','folder','ordinal','episode','steps'])
        for split,samples in [('train',train),('validation',valid)]:
            for folder,gid,pair,x,*_ in samples:
                w.writerow([split,folder,gid,pair,len(x)])
    for seed in SEEDS:
        label='Direct-'+str(seed)
        dest=out/label
        flags=['--number_threads','1','--training_filenames','schema.csv','--validation_filenames','schema.csv',
               '--time_offset','0','--normalize','none','--input_parameter_names',*NAMES,
               '--output_parameter_names','fn','ft','--number_islands','2','--island_size','6',
               '--sift_budget',str(budget),'--max_genomes',str(budget*2+128),'--genome_size_log','0',
               '--max_wallclock_seconds','3600','--bp_iterations',str(iterations),'--num_mutations','2',
               '--min_recurrent_depth','1','--max_recurrent_depth','1','--possible_node_types',
               'simple','UGRNN','MGU','GRU','delta','--std_message_level','ERROR','--file_message_level',
               'NONE','--output_directory',label]
        env={**os.environ,'SIFT_SEARCH_SEED':str(seed)}
        print('Search',label,flush=True)
        subprocess.run([str(exe),*flags],cwd=out,env=env,check=True)
        scores=read_csv(dest/'candidates.csv')
        best=min(scores,key=lambda row:float(row['selection']))
        assert len(scores)==budget and best['id']==scores[-1]['best_id'] and float(best['selection'])<1000
        archive=out/'Winners'/label
        archive.mkdir(parents=True)
        info=dict(seed=seed,budget=budget,iterations=iterations,friction=fr,
                  winner={k:float(v) if v else None for k,v in best.items()},
                  sha256=digest(dest/'winner.bin'),shader=digest(dest/'Pair.hlsl'),
                  train=digest(out/'train.txt'),validation=digest(out/'valid.txt'),
                  data_manifest=digest(DATA/'manifest.csv'))
        (archive/'winner.json').write_text(json.dumps(info,indent=2)+'\n')
        for name in ['winner.bin','Pair.hlsl','candidates.csv']:
            shutil.copyfile(dest/name,archive/name)
    shutil.copyfile(out/'sequences.csv',out/'Winners/sequences.csv')
    shutil.copyfile(out/'friction.txt',out/'Winners/friction.txt')
    paths=list((out/'Winners').glob('Direct-*/winner.json'))
    win=min(paths,key=lambda p:json.loads(p.read_text())['winner']['selection']).parent
    for name in ['winner.json','Pair.hlsl']:
        shutil.copyfile(win/name,out/'Winners'/name)
    cpp=(win/'Pair.hlsl').read_text().replace('inout float2 hidden','float2& hidden')
    cpp=re.sub(r'(?<![\w.])(\d+\.\d*|\.\d+)([eE][-+]?\d+)?(?![\w.])',r'\1\2f',cpp)
    cpp=cpp.replace('float impulseSig(','inline float impulseSig(').replace('float3 pairImpulse(','inline float3 pairImpulse(')
    cpp=cpp.replace('bool frameNo=reuse;','using std::min; using std::max; using std::clamp; using std::sqrt; using std::tanh; bool frameNo=reuse;')
    cpp=cpp.replace('return 1/(1+exp(-a));','return 1/(1+std::exp(-a));')
    (out/'Winners/Pair.h').write_text('''#pragma once
#include <algorithm>
#include <cmath>
struct float2{float x,y;};
struct float3{float x,y,z;};
'''+cpp)
    print('Selected',win.name)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('exe',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--budget',type=int,default=92)
    p.add_argument('--iterations',type=int,default=8)
    a=p.parse_args()
    run(a.exe.resolve(),a.output,a.budget,a.iterations)
