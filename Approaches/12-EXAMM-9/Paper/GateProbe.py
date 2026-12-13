"""Check the zero-displacement path in tightly packed synthetic lattices."""
import argparse
import hashlib
import json
import struct
import subprocess
from pathlib import Path
import numpy as np
from Probe import simulate

ROOT=Path(__file__).resolve().parents[1]

def run(folder):
    provenance=json.loads((folder/'Provenance.json').read_text())
    exe=folder/'Frozen.exe'
    assert hashlib.sha256(exe.read_bytes()).hexdigest()==provenance['exe_sha256']
    for name,checksum in provenance['sha256'].items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==checksum
    graph=json.loads((ROOT/'Train/motion.json').read_text())
    edge=json.loads((ROOT/'Train/edge.json').read_text())
    gate=json.loads((ROOT.parent/'11-EXAMM-8/Gate/gate.json').read_text())
    gate['cut']=provenance['gate_cut']
    checks=[]
    for dim in [2,3]:
        radius=.0036 if dim==2 else .0068
        grid=np.array(list(np.ndindex((4,)*dim)))
        pos=.998+grid*1.976
        for speed in [.015,.03,.3]:
            v=np.zeros_like(pos)
            v[::5,0]=speed
            seed=(np.stack([pos-v,pos])*radius).astype('<f4')
            expected,stats=simulate(seed,graph,edge,gate,provenance['rounds'],provenance['summed_surfaces'])
            src=folder/'gate-input.bin'
            dst=folder/'gate-output.bin'
            src.write_bytes(struct.pack('<II',len(pos),dim)+seed.tobytes())
            subprocess.run([exe,src,dst,'5'],check=True)
            actual=np.fromfile(dst,'<f4').reshape(6,len(pos),dim)
            error=float(np.abs(actual[1:]-expected).max()/radius)
            if not np.isfinite(error) or error>.002: raise RuntimeError((dim,speed,error))
            checks.append(dict(dim=dim,points=len(pos),seed_displacement_mm=speed,max_axis_mm=error,**stats))
    if any(not any(x['zeroed_by_classifier'] for x in checks if x['dim']==d) for d in [2,3]):
        raise RuntimeError('Classifier suppression path was not exercised in both dimensions')
    (folder/'GateChecks.json').write_text(json.dumps(checks,indent=2)+'\n')
    print('Synthetic lattice probes',len(checks),'zero outputs',
          sum(q['zeroed_by_classifier'] for q in checks),'max error in mm',max(q['max_axis_mm'] for q in checks))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('run',type=Path)
    run(p.parse_args().run.resolve())
