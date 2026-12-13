"""Check 32-frame extraction against four consecutive eight-frame calls."""
import argparse
import ctypes as ct
import json
from pathlib import Path
import numpy as np

def compare(args):
    old=ct.CDLL(str(args.reference.resolve()))
    new=ct.CDLL(str(args.current.resolve()))
    old.extract.argtypes=[ct.c_int]*4+[ct.c_void_p]*5
    new.extract.argtypes=[ct.c_float]*2+[ct.c_int]*4+[ct.c_void_p]*5
    old.extract.restype=new.extract.restype=None
    stats=[]
    for i in range(1,11):
        folder,=args.data.glob(f'{i:04d}-*-train')
        spec=json.loads((folder/'input.json').read_text())
        T,N=spec['frames'],spec['grains']
        p=np.fromfile(folder/'particles.bin','<f4').reshape(T,N,4)
        poses=np.fromfile(folder/'pose.bin','<f4').reshape(T,5)
        boxes=np.asarray(spec['boxes'],dtype='<f4').reshape(-1,6)
        windows=np.asarray([(a,b) for a in (0,32,64) for b in range(N)],dtype=np.int32)
        parts=np.asarray([(a+t,b) for a,b in windows for t in (0,8,16,24)],dtype=np.int32)
        x=np.full((len(windows),32,47),np.nan,dtype='<f4')
        y,z=x.copy(),x.copy()
        def params(idx,arr):
            return T,N,len(boxes),len(idx),*(q.ctypes.data for q in (p,poses,boxes,idx,arr))
        old.extract(*params(parts,x))
        new.extract(1.,1.,*params(windows,y))
        new.extract(spec['half_x'],spec['half_z'],*params(windows,z))
        assert np.isfinite(x).all() and np.isfinite(z).all()
        assert np.array_equal(x,y),np.max(np.abs(x-y))
        # Adding side walls can affect only the proximity scalar channels
        # and the basis vectors for surface normal and surface displacement.
        keep=np.r_[0:13,20:35,41:47]
        assert np.array_equal(x[:,:,keep],z[:,:,keep])
        stats.append(dict(folder=folder.name,rows=len(windows)*32,
                          sidewall_changed=int(np.any(x!=z,axis=-1).sum())))
    args.out.write_text(json.dumps(stats,indent=2)+'\n')
    print('Matched',sum(r['rows'] for r in stats),'rows, new walls affected',
          sum(r['sidewall_changed'] for r in stats),'rows')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for k in ('data','current','reference','out'):
        parser.add_argument('--'+k,type=Path,required=True)
    compare(parser.parse_args())
