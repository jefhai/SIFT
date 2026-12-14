"""Extract directed sender histories from independent pulse pairs. Only current/past motion is observed."""
from pathlib import Path
import numpy as np
import csv,sys,hashlib,time
here=Path(__file__).resolve().parent
root=Path(sys.argv[1]).resolve()
dest=Path(sys.argv[2]).resolve()

def magnitude(v):return np.sqrt((v*v).sum(-1))
def extract(p,u,t,i):
    # One tracked incoming directed edge per receiver, chosen by weighted transverse travel.
    d=p[t,i,None,:3]-p[t,:,:3]
    dist=magnitude(d)
    margin=dist-p[t,i,3,None]-p[t,:,3]
    w=np.clip((.52-margin)*1.5,0,1)
    w[dist==0]=0
    v=u[t]
    speed=magnitude(v[:,:,[0,2]])
    rank=speed*w
    j=rank.argmax(-1)
    a=np.arange(len(j))
    peer=v[a,j]
    normal=d[a,j]/np.maximum(dist[a,j,None],1e-7)
    own=u[t,i]
    total=np.maximum(w.sum(-1),1)
    mean=(v*w[:,:,None]).sum(1)/total[:,None]
    strength=rank[a,j]
    projection=((peer-own)*normal).sum(-1)
    val=np.stack([np.clip(margin[a,j],-.5,.52)*3,normal[:,1],projection*5,own[:,1]*10,
                  magnitude(own)*20,magnitude(mean)*8,strength*4,total*.15,peer[:,1]*4,(peer*mean).sum(-1)*12],-1)
    basis=np.concatenate([b[:,[0,2]] for b in (own,mean,peer,normal*projection[:,None])],axis=1)
    return np.column_stack((val,basis,j,strength)), np.column_stack((mean[:,1],normal[:,0],normal[:,2]))
def build(split):
    start=time.perf_counter()
    with (root/'Evolution'/'Samples'/(split+'-windows.csv')).open() as f:
        cases={}
        for row in csv.DictReader(f):
            if 'Pulse' in row['folder']:cases.setdefault(row['folder'],[]).append((int(row['start']),int(row['grain']),int(row['index'])))
    mem=np.memmap(root/'Evolution'/'Samples'/(split+'.bin'),dtype='f',mode='r').reshape(-1,32,47)
    with (dest/(split+'.dat')).open('wb') as f,(here/('contacts-'+split+'.csv')).open('w',newline='') as log,(dest/(split+'.geometry')).open('wb') as geo:
        writer=csv.writer(log)
        writer.writerow(['folder','windows','transfer_sha256','first_window'])
        for k,(name,rows) in enumerate(cases.items()):
            source=root/'Data'/name
            p=np.fromfile(source/'particles.bin','f').reshape(97,144,4)
            a=np.fromfile(source/'transfer.bin','f').reshape(96,144,4)
            diff=np.zeros_like(p)
            diff[1:,:,:3]=a[:,:,1:]
            prev=np.zeros_like(p[:,:,:3])
            prev[1:]=np.diff(p[:,:,:3],axis=0)*1000
            p=p*1000
            hold=p-diff.cumsum(0)
            first,i,idx=np.array(rows).T
            x=mem[idx]
            j=np.arange(32)
            t=(first[:,None]+j).ravel()
            grain=np.broadcast_to(i[:,None],(len(first),32)).ravel()
            state,extra=extract(p,prev,t,grain)
            fixed,_=extract(hold,prev-diff[:,:,:3],t,grain)
            extra.astype('f').tofile(geo)
            assert np.array_equal(prev[t+1,grain],x[:,:,-3:].reshape(-1,3))
            label=a[t,grain]
            # A pulse is indirect only if neither branch has yet received a direct touch.
            pack=np.column_stack([state,fixed,label[:,[0,1,3]],prev[t+1,grain][:,[0,2]],x[:,:,18].reshape(-1)])
            assert pack.shape==(len(rows)*32,46)
            pack.astype('f').tofile(f)
            writer.writerow([name,len(rows),hashlib.sha256(a.tobytes()).hexdigest(),k*len(rows)])
            if k%40==0:print(split,k,time.perf_counter()-start,flush=True)
    print(split,len(cases),'done',time.perf_counter()-start,flush=True)
if __name__=='__main__':
    for split in (sys.argv[3:] or ['valid','train','test']):build(split)
