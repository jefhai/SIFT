"""Launch upstream EXAMM CPU runs. Python only orchestrates files/processes."""
import os, sys, subprocess, json, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
def launch(work,version,folder,seed,width,budget,iters,nt,nv,lr,resume=None,roll=False):
    data=work/'data'/str(version)
    folder.mkdir(parents=True,exist_ok=False)
    names=(data/'schema.csv').read_text().splitlines()[0].split(',')
    args=['--number_threads',1,'--training_filenames',str(data/'schema.csv'),'--validation_filenames',str(data/'schema.csv'),
          '--time_offset',0,'--normalize','none','--input_parameter_names',*names[:-4],'--output_parameter_names',*names[-4:],
          '--number_islands',2,'--island_size',6,'--budget',budget,'--max_genomes',budget*3+128,
          '--genome_size_log',0,'--max_wallclock_seconds',3600,'--bp_iterations',iters,'--learning_rate',lr,
          '--num_mutations',3,'--min_recurrent_depth',1,'--max_recurrent_depth',1,'--possible_node_types','simple',
          '--std_message_level','ERROR','--file_message_level','NONE','--output_directory','.',
          '--width',width,'--train_count',nt,'--valid_count',nv,'--data',str(data)]
    if resume:args+=['--resume',str(resume)]
    (folder/'config.json').write_text(json.dumps(dict(version=version,seed=seed,width=width,proposals=budget,
        iterations=iters,train_count=nt,validation_count=nv,learning_rate=lr,resume=resume.relative_to(work).as_posix() if resume else None,rollout=roll),indent=2)+'\n')
    start=time.monotonic()
    with (folder/'run.log').open('w') as f:
        subprocess.run([work/str(version)/'EXAMM.exe',*map(str,args)],cwd=folder,env=dict(os.environ,SIFT_SEARCH_SEED=str(seed),**({"SIFT_ROLLOUT16":"1"} if roll else {})),
                       stdout=f,stderr=subprocess.STDOUT,check=True)
    print(version,seed,round(time.monotonic()-start,2),(folder/'run.log').read_text()[-140:],flush=True)
if __name__=='__main__':
    work=Path(sys.argv[1]).resolve()
    group=work/sys.argv[2]
    count,budget,nt,nv,iters=map(int,sys.argv[3:8])
    def trial(i):
        version=16+i%2
        seed=version*1000+73+17*(i//2)
        width=[8,12,10,14,9,11][i//2%6]
        launch(work,version,group/str(seed),seed,width,budget,iters,nt,nv,.009 if version==16 else .012)
    with ThreadPoolExecutor(min(8,count)) as pool:list(pool.map(trial,range(count)))

