"""Check the complete sample set against archived raw source hashes and index each simulation."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import numpy as np
from Samples import K, L, SPLITS, digest

HERE=Path(__file__).resolve().parent

def read(path):
    with path.open(newline='',encoding='utf8') as f:
        return list(csv.DictReader(f))

def catalog(samples,out):
    sources={r['folder']:r for r in read(HERE.parent/'Data/hashes.csv')}
    manifest={r['folder']:r for r in read(HERE.parent/'Data/manifest.csv')}
    assert set(sources)==set(manifest)
    result={}
    cases=[]
    for split,indices in SPLITS.items():
        index=read(samples/(split+'-cases.csv'))
        path=samples/(split+'.bin')
        rows=np.memmap(path,mode='r',dtype='<f4').reshape(-1,L,47)
        assert len(index)==len(indices) and len(rows)==len(index)*K
        with (samples/(split+'-windows.csv')).open(newline='',encoding='utf8') as f:
            windows=csv.DictReader(f)
            for i,entry in zip(indices,index):
                folder=entry['folder']
                ref=sources[folder]
                assert int(folder.split('-')[0])==i and manifest[folder]['split']==split
                assert all(entry[k]==ref[k] for k in ('particles_sha256','pose_sha256'))
                start=int(entry['start'])
                assert start==(i-indices.start)*K and int(entry['count'])==K
                batch=rows[start:start+K]
                assert np.isfinite(batch).all()
                assert hashlib.sha256(batch.tobytes()).hexdigest()==entry['tensor_sha256']
                ids=set()
                for n in range(K):
                    r=next(windows)
                    assert r['folder']==folder and int(r['index'])==start+n
                    key=int(r['start']),int(r['grain'])
                    assert key[0] in (0,32,64) and key not in ids
                    ids.add(key)
                assert {key[1] for key in ids}==set(range(144))
                cases.append(dict(split=split,**entry))
            assert not list(windows)
        result[split]=dict(cases=len(index),windows=len(rows),steps=len(rows)*L,
            tensor_sha256=digest(path),window_index_sha256=digest(samples/(split+'-windows.csv')),
            **{key:sum(int(row[key]) for row in index) for key in ['tool','dense','rest','fast']})
    assert len(cases)==len(sources)
    with (out/'Index.csv').open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=list(cases[0]))
        w.writeheader()
        w.writerows(cases)
    (out/'Corpus.json').write_text(json.dumps(result,indent=2)+'\n')
    print('Indexed and verified',len(cases),'cases')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--samples',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    a=parser.parse_args()
    catalog(a.samples,a.out)
