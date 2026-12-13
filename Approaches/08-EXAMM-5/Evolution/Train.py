"""Single-worker EXAMM. GPU measurement is opt-in only."""
import json
import os
import shutil
import subprocess
import argparse
from pathlib import Path
from Samples import *

HERE=Path(__file__).resolve().parent
NAMES=['ra','rb','mred','compression','vn','vt','kn','kt','zn','zt','mu']
def run(exe,out,teacher=None,budget=96,iterations=8,measure=False):
    out.mkdir(exist_ok=False,parents=True)
    train=load('train',8)
    valid=load('valid',10)
    soft=None
    arm='DEM'
    if teacher:
        arm='Blend'
        with np.load(teacher,allow_pickle=False) as pack:
            assert np.array_equal(pack['keys'],np.array([f'{f}/{gid}/{pair}/{i}' for f,gid,pair,x,*_ in train for i in range(len(x))]))
            hard=np.concatenate([s[4] for s in train])
            soft=.70*hard+.30*pack['targets']
    write_dataset(out/'train.txt',train,soft)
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
        w.writerow(['split','folder','episode','pair','steps'])
        for split,samples in [('train',train),('valid',valid)]:
            for folder,gid,pair,x,*_ in samples:
                w.writerow([split,folder,gid,pair,len(x)])
    for seed in SEEDS:
        label=arm+'-'+str(seed)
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
        env.pop('SIFT_IMPULSE_METER',None)
        if measure:
            env['SIFT_IMPULSE_METER']=str(HERE/'Measure.hlsl')
        print('Search',label,flush=True)
        subprocess.run([str(exe),*flags],cwd=out,env=env,check=True)
        scores=read_csv(dest/'candidates.csv')
        best=min(scores,key=lambda row:float(row['selection']))
        assert len(scores)==budget and best['id']==scores[-1]['best_id'] and float(best['selection'])<1000
        archive=out/'Winners'/label
        archive.mkdir(parents=True)
        info=dict(arm=arm,seed=seed,budget=budget,iterations=iterations,measured_gpu=measure,
                  winner={k:float(v) if v else None for k,v in best.items()},
                  sha256=digest(dest/'winner.bin'),shader=digest(dest/'Genome.hlsl'),
                  train=digest(out/'train.txt'),validation=digest(out/'valid.txt'),
                  data_manifest=digest(DATA/'manifest.csv'))
        (archive/'winner.json').write_text(json.dumps(info,indent=2)+'\n')
        for name in ['winner.bin','Genome.hlsl','candidates.csv']:
            shutil.copyfile(dest/name,archive/name)
    shutil.copyfile(out/'sequences.csv',out/'Winners/sequences.csv')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('exe',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--teacher',type=Path)
    p.add_argument('--budget',type=int,default=96)
    p.add_argument('--iterations',type=int,default=8)
    p.add_argument('--measure-gpu',action='store_true')
    a=p.parse_args()
    run(a.exe.resolve(),a.output,a.teacher,a.budget,a.iterations,a.measure_gpu)
