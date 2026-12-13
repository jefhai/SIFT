"""Check archived search provenance and replay the compact graph with NumPy."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
from Train import digest, verify, I, O, L

def check(root,samples):
    index=json.loads((root/'sources.json').read_text())
    if samples:
        for split,meta in index['sources'].items():
            path=samples/(split+'.bin')
            assert digest(path)==meta['sha256']
            data=np.fromfile(path,dtype='<f4').reshape(-1,L,I+O)
            assert len(data)==meta['total']
            subset=data[meta['indices']]
            import hashlib
            assert hashlib.sha256(subset.tobytes()).hexdigest()==meta['selected']
            if split=='valid':valid=subset
    best=[]
    for folder in sorted(root.glob('Node-*')):
        info=json.loads((folder/'audit.json').read_text())
        for name,sha in info['sha256'].items():
            assert digest(folder/name)==sha
        with (folder/'candidates.csv').open(newline='') as f:
            records=list(csv.DictReader(f))
        assert len(records)==info['budget']
        row=min(records,key=lambda r:float(r['selection']))
        assert row==info['best'] and int(row['feedback'])==1
        graph=json.loads((folder/'winner.json').read_text())
        assert graph['parameters']==len(graph['nodes'])+len(graph['edges'])
        assert graph['id']==int(row['id'])
        assert 1<=len(graph['state'])<=4
        if samples:
            test=verify(folder,valid)
        else:
            # Reuse the parity features. Fill outputs with the parity labels,
            # then check the resulting roundoff-scale prediction error.
            parity=np.fromfile(folder/'parity.bin',dtype='<f4').reshape(16,L,I+O)
            test=verify(folder,parity,score=False)
        print(folder.name,'maximum absolute parity error',test['parity_max_abs'])
        best.append((float(row['selection']),folder.name))
    assert min(best)[1]==index['chosen']
    for name in ['winner.json','parity.bin']:
        assert digest(root/name)==digest(root/index['chosen']/name)
        if root==Path(__file__).resolve().parent/'Winners':
            assert digest(root.parent/name)==digest(root/name)
    print('Verified',index['chosen'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path(__file__).resolve().parent/'Winners')
    p.add_argument('--samples',type=Path)
    a=p.parse_args()
    check(a.root.resolve(),a.samples)
