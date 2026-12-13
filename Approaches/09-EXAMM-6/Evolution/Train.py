"""Single-worker EXAMM. GPU measurement is opt-in only."""
import json
import os
import shutil
import subprocess
import argparse
from pathlib import Path
from Dataset import *

NAMES=['ra','rb','mred','compression','vn','vt','kn','kt','zn','zt','mu']
def run(exe,out,arm,budget,iterations,measure):
    out.mkdir(exist_ok=False,parents=True)
    train=load('train')
    valid=load('validation')
    print('train, validation rows',*[sum(len(s[3]) for s in samples) for samples in (train,valid)],flush=True)
    write_dataset(out/'train.txt',train,arm=='Blind')
    write_dataset(out/'valid.txt',valid,arm=='Blind')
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
        env.pop('SIFT_WALL_METER',None)
        if arm=='Blind': env['SIFT_WALL_BLIND']='1'
        else: env.pop('SIFT_WALL_BLIND',None)
        if measure:
            env['SIFT_WALL_METER']=str(HERE.parent.parent/'08-EXAMM-5/Evolution/Measure.hlsl')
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
def freeze(dest):
    archive=dest/'Winners'
    archive.mkdir()
    index=dest/ARMS[0]/'Winners/sequences.csv'
    shutil.copyfile(index,archive/'sequences.csv')
    for arm in ARMS:
        folder=dest/arm/'Winners'
        assert digest(folder/'sequences.csv')==digest(index)
        ranked=[]
        for seed in SEEDS:
            label=arm+'-'+str(seed)
            info=json.loads((folder/label/'winner.json').read_text())
            ranked.append((info['winner']['selection'],label))
            shutil.copytree(folder/label,archive/label)
        selected=min(ranked)[1]
        name='Genome.hlsl' if arm=='Aware' else 'Blind.hlsl'
        shutil.copyfile(archive/selected/'Genome.hlsl',archive/name)
        shutil.copyfile(archive/selected/'winner.json',archive/(arm+'.json'))
        print('Selected',selected,name,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('exe',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--budget',type=int,default=96)
    p.add_argument('--iterations',type=int,default=8)
    p.add_argument('--measure-gpu',action='store_true')
    a=p.parse_args()
    for arm in ARMS:
        run(a.exe.resolve(),a.output/arm,arm,a.budget,a.iterations,a.measure_gpu)
    freeze(a.output)
