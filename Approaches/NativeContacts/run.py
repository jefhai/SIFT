"""Four independent EXAMM seeds per contact model. All trainable work is C++."""
from launch import launch,Path,sys,ThreadPoolExecutor,os
from refit import refine
import subprocess
HERE=Path(__file__).resolve().parent
def study(work,version,trial):
    v=int(version)
    seed=v*1000+73+trial*17
    width=[8,12,10,14][trial]
    run=work/'Search'/str(seed)
    launch(work,v,run,seed,width,256,3,256,192,.009 if v==16 else .012)
    refine(work,run,work/'Fit')
    resume=work/'Fit'/str(seed)/'refit3'/'winner.bin'
    for i,lr in enumerate([.0015,.0005,.00015] if v==16 else [.00075,.00025,.0001]):
        dest=work/'Final'/str(seed)/('pass'+str(i+1))
        launch(work,v,dest,seed+100*i,10,0,4,0,0,lr,resume,roll=(v==16))
        resume=dest/'winner.bin'
if __name__=='__main__':
    work=Path(sys.argv[1]).resolve()
    if 'SIFT_ROLLOUT16' in os.environ:raise RuntimeError('Set by launch only')
    with ThreadPoolExecutor(8) as pool:
        jobs=[pool.submit(study,work,v,i) for i in range(4) for v in (16,17)]
        for job in jobs:job.result()
    subprocess.run([sys.executable,'-B',HERE/'rank.py',work,'Fit','Final'],check=True)

