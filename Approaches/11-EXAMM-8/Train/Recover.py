"""Training only. Corrupt observations, keep clean next-position supervision."""
from Samples import root,out,dll,ct,json,np
dll.perturbed.argtypes=[ct.c_int]*4+[ct.c_void_p]*6
dll.perturbed.restype=None
dest=root/'Noise'
dest.mkdir(exist_ok=True)
for folder in sorted((root/'Teacher').glob('*-train')):
    spec=json.loads((folder/'input.json').read_text())
    T,N=spec['frames'],spec['grains']
    rng=np.random.default_rng(86+int(folder.name[:3]))
    p=np.fromfile(folder/'particles.bin',np.float32).reshape(T,N,4)
    poses=np.fromfile(folder/'pose.bin',np.float32).reshape(T,5)
    boxes=np.array(spec['boxes'],np.float32).reshape(-1,6)
    data=np.load(out/(folder.name+'.npz'))
    a=data['samples']
    # Keep perturbations below the teacher crop's spare margin.
    noise=rng.normal(size=(len(a),8,3))
    noise/=np.linalg.norm(noise,axis=2,keepdims=True)
    noise*=rng.uniform(.00006,.00039,(len(a),8,1))
    noise[data['rows'][:,:,1]<.16]=0
    noise=noise.astype(np.float32)
    x=np.zeros((len(a),8,47),np.float32)
    dll.perturbed(T,N,len(boxes),len(a),*[v.ctypes.data for v in (p,poses,boxes,a,x,noise)])
    assert np.isfinite(x).all()
    np.savez(dest/f'{folder.name}.npz',rows=x)
    print(folder.name,len(a),flush=True)
