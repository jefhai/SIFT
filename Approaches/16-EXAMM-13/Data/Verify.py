"""Validate 384 reference files and write a lightweight input archive.
No validation or test dynamics are used to set thresholds or summarize lift quality."""
from pathlib import Path
import numpy as np
import hashlib,sys,csv,json,shutil

root=Path(sys.argv[1])
out=Path(sys.argv[2]) if len(sys.argv)>2 else Path(__file__).resolve().parent
out.mkdir(parents=True,exist_ok=True)
manifest=list(csv.DictReader((root/'manifest.csv').open()))
assert len(manifest)==384
groups={}
splits={k:set() for k in ['train','valid','test']}
check=[]
track=[]
hist=np.zeros(7,int)
radii=np.array([.0005454355850815773,.0006476689013652503,.0007695453241467476,.0009165151277557015,.0010862780036404729,.0012853015214204788,.0015313392505049706],'<f4')
def digest(data):return hashlib.sha256(data).hexdigest()
def save(name,rows):
    with (out/name).open('w',newline='') as fp:
        w=csv.DictWriter(fp,fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)

for idx,row in enumerate(manifest):
    folder=root/row['folder']
    raw=(folder/'input.json').read_bytes()
    cfg=json.loads(raw)
    seed=cfg['seed']
    group=cfg['group']
    split=row['split']
    assert cfg['split']==split and cfg['name']==folder.name and cfg['family']==row['family']
    assert cfg['seed']==int(row['seed']) and group==1+idx//4
    assert cfg['start_frame']==16 and cfg['stop_frame'] in (64,176)
    assert cfg['grains']==144 and cfg['frames']==353 and cfg['dt']==.0025 and 1<=len(cfg['boxes'])<=9
    assert cfg['substeps']==80 and cfg['stiffness']==36
    split_expected='train' if group<=64 else 'valid' if group<=80 else 'test'
    assert split==split_expected
    splits[split].add(seed)
    states=(folder/'particles.bin').read_bytes()
    poses=(folder/'pose.bin').read_bytes()
    p=np.frombuffer(states,'<f4').reshape(353,144,4)
    t=np.frombuffer(poses,'<f4').reshape(353,5)
    assert np.isfinite(p).all() and np.isfinite(t).all()
    assert np.all(p[:, :, 3]==p[0,:,3]) and p[:,:,1].min()>0
    assert np.max(abs(p[:,:,[0,2]]))<.034
    r=p[0,:,3].astype(float)
    mass=1600*4*np.pi/3*r**3
    assert abs(mass.sum()-cfg['mass_kg'])<1e-9
    if cfg['size_mix']=='legacy':
        assert np.min(r)>.00071999 and np.max(r)<.00117001
    else:
        assert np.isin(p[0,:,3],radii).all()
        if split=='train' and cfg['stop_frame']==176:hist+=np.bincount(np.searchsorted(radii,p[0,:,3]),minlength=7)
    assert np.all(t[:17]==t[0])
    assert np.all(np.diff(t[16:cfg['stop_frame']+1,1])>0)
    assert (cfg['stop_frame'],cfg['size_mix']) not in groups.setdefault(group,{})
    groups[group][cfg['stop_frame'],cfg['size_mix']]=(digest(p[0].tobytes()),digest(poses))
    check.append(dict(folder=folder.name,group=group,seed=seed,split=split,initial_sha256=digest(p[0].tobytes()),input_sha256=digest(raw),particles_sha256=digest(states),pose_sha256=digest(poses)))
    archive=out/'Inputs'/folder.name
    archive.mkdir(parents=True,exist_ok=True)
    (archive/'input.json').write_bytes(raw)
    if split!='train':continue
    stop=cfg['stop_frame']
    # Account for tools by the extent of their nominal deck, including gaps.
    def local(frame):
        xyz=p[frame,:,:3]-t[frame,None,:3]
        pitch,yaw=t[frame,3:]
        c,s=np.cos(yaw),np.sin(yaw)
        a,b=np.cos(pitch),np.sin(pitch)
        return xyz@np.array([[c,0,-s],[b*s,a,b*c],[a*s,-b,a*c]]).T
    size=cfg['boxes'][0][5]
    pos=local(stop)
    over=(np.abs(pos[:,0])<size)&(np.abs(pos[:,2])<size)&(pos[:,1]>=.0007)
    d=np.linalg.norm(pos[:,None,:]-pos[None,:,:],axis=-1)
    np.fill_diagonal(d,1)
    deep=(d<.9*(r[:,None]+r[None,:])).any(1)
    heights=[]
    for frame in range(stop,stop+41):
        dx=local(frame)[over,1]-.0007
        heights.append(float(np.percentile(dx,95))*1000 if over.any() else 0.)
    track.append(dict(folder=folder.name,family=cfg['family'],size_mix=cfg['size_mix'],speed=cfg['speed'],stop=stop,
        mass_g=1000*mass.sum(),held_g=1000*mass[over].sum(),held_n=int(over.sum()),
        deep10_g=1000*mass[deep&over].sum(),height95_mm=heights[0],rise95_mm=max(heights)-heights[0],
        max_overlap_ratio=cfg['peak_overlap'],peak_speed=cfg['max_speed']))

assert [len(splits[name]) for name in ('train','valid','test')]==[64,16,16]
assert len(set().union(*splits.values()))==96
assert len(groups)==96
for group,g in groups.items():
    assert len(g)==4
    for size_mix in ['shipped','legacy']:
        assert g[64,size_mix][0]==g[176,size_mix][0]
    for stop in (64,176):
        assert g[stop,'legacy'][1]==g[stop,'shipped'][1]
assert len({x['initial_sha256'] for x in check})==192
save('hashes.csv',check)
save('transport-train.csv',track)
shutil.copyfile(root/'manifest.csv',out/'manifest.csv')
print('Verified files',len(check),'seed groups',len(groups),'training radius counts',hist.tolist())
for mix in ['legacy','shipped']:
    subset=[x for x in track if x['size_mix']==mix and x['stop']==176]
    total=sum(x['held_g'] for x in subset)
    print(mix,'mass-over-deck units g',round(total,4),'deep mass percent',round(100*sum(x['deep10_g'] for x in subset)/total,5),'max all-contact overlap ratio',round(max(x['max_overlap_ratio'] for x in subset),4))
    print('stop counts min/median/max',np.percentile([x['held_n'] for x in subset],[0,50,100]),'median rise over 100 ms',round(float(np.median([x['rise95_mm'] for x in subset])),4))
