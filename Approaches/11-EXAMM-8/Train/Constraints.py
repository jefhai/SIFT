"""Supervise separation at the next recorded state of the local neighbourhood."""
from Samples import root,out,ct,json,np
dll=ct.CDLL(str(root/'Future.dll'))
dll.labels.argtypes=[ct.c_int]*3+[ct.c_void_p]*3
dll.labels.restype=None
dest=root/'Future'
dest.mkdir(exist_ok=True)
for folder in sorted((root/'Teacher').glob('*-train')):
    spec=json.loads((folder/'input.json').read_text())
    T,N=spec['frames'],spec['grains']
    p=np.fromfile(folder/'particles.bin',np.float32).reshape(T,N,4)
    a=np.load(out/(folder.name+'.npz'))['samples']
    x=np.zeros((len(a),8,12,4),np.float32)
    dll.labels(T,N,len(a),p.ctypes.data,a.ctypes.data,x.ctypes.data)
    np.save(dest/f'{folder.name}.npy',x)
    print(folder.name, np.mean((x[:,:,:,3]>0).sum(-1)))
