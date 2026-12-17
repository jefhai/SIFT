"""Native EXAMM refinement at the physical bounds of the restitution output."""
from train import *
import os

# Compress the input and label together to limit tanh saturation during refit.
def condition(a):
    x=a.copy()
    x[...,3]*=.5
    x[...,13]*=.5
    return x

def segment(seed,n,margin):
    # Vary radius, mass ratio, slip, spin and impact speed.
    # Impact labels outside the range of the final saturation train the
    # existing tanh head to reach both limits despite regression error.
    a=impacts(seed,n)
    sign=np.where(np.arange(n)%2==0,1.,-1.)
    a[...,3]=(sign+1)*.5
    a[...,13]=sign
    x=encode(a)
    x[...,13]*=1+margin
    return condition(x)

def candidate(root,base,i):
    f=root/str(i)
    d=f/'data/17'
    d.mkdir(parents=True)
    (f/'17').mkdir()
    shutil.copyfile(base/'17/EXAMM.exe',f/'17/EXAMM.exe')
    shutil.copyfile(base/'data/17/schema.csv',d/'schema.csv')
    shutil.copyfile(HERE/'Initial/winner.bin',f/'17/winner.bin')
    margin=[.009,.016,.023,.032][i%4]
    manifest={}
    for split,n,seed in [('train',3200 if i<4 else 9000,197001),('valid',640,197003)]:
        original=np.fromfile(base/'data/17'/(split+'.bin'),'<f4').reshape(-1,16,15).transpose(1,0,2)
        extra=segment(seed,n,margin)
        manifest[split]=save(d,split,np.concatenate((condition(original),extra),axis=1))
    (f/'manifest.json').write_text(json.dumps(dict(margin=margin,sets=manifest),indent=2))
    prev=f/'17/winner.bin'
    for j,(epochs,rate) in enumerate([(4,.00013),(5,.00004),(5,.000009)]):
        sub=f/str(j)
        launch(f,17,sub,197100+100*j+i,10,0,epochs,0,0,rate,prev)
        prev=sub/'winner.bin'

def rank_bounds(root,base):
    val=np.fromfile(base/'data/17/valid.bin','<f4').reshape(-1,16,15).transpose(1,0,2)
    val=condition(val)
    SCALE[2]=10/3
    endpoints=segment(1971000,4000,0)
    truth=decode(endpoints[0,:,11:])[:,2]
    rows=[]
    for f in sorted(root.glob('[0-7]/[0-2]/winner.bin')):
        g,delta=compare(f.parent)
        outputs=decode(replay(g,endpoints)[0])[:,2]
        err=np.abs(outputs-truth)
        relative,scores=score(g,val)
        rows.append([f.parent.relative_to(root).as_posix(),int((err>=1.e-5).sum()),err.max(),relative,*scores,delta])
    rows.sort(key=lambda x:(x[1],x[3]))
    with (root/'bounds.csv').open('w',newline='') as f:
        out=csv.writer(f)
        out.writerow('run endpoint_failures max_error mean_relative_rmse sliding rolling rebound recovery native_delta'.split())
        out.writerows(rows)
    print(rows[:2])

if __name__=='__main__':
    root,base=map(lambda p:Path(p).resolve(),sys.argv[1:3])
    with ThreadPoolExecutor(8) as pool:list(pool.map(lambda i:candidate(root,base,i),range(8)))
    rank_bounds(root,base)
