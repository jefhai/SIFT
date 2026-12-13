"""Compare differentiable observations to the native extractor."""
from Fit import *
def verify(split):
    data=Patches(split)
    with (root/'Evolution'/'Samples'/(split+'-windows.csv')).open() as f:
        sample=list(csv.DictReader(f))[::97]
    paths={p.name:i for i,p in enumerate(sorted((root/'Data').glob('*-'+split)))}
    rows=corpus(split)
    errors=[]
    for j in range(0,len(sample),12):
        s=sample[j:j+12];a=t.tensor([paths[k['folder']] for k in s])
        b=t.tensor([int(k['start']) for k in s])
        c=t.tensor([int(k['grain']) for k in s])
        index=t.tensor([int(k['index']) for k in s])
        x,p,y,r,geo=data.get(a,b)
        u=t.where((b>0)[:,None,None],x-p,0.)
        obs=observations(x,r,u,geo)
        all=t.cat((obs,y-x),-1)[t.arange(len(a)),c]
        errors.append((all-rows[index,0]).abs())
    e=t.cat(errors)
    print(e.shape,e.amax(0),e.mean(0))
    assert e.mean()<1e-4
if __name__=='__main__':verify('valid')
