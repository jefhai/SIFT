"""Select by validation only. Materialize an auditable, self-contained archive."""
import json, shutil, sys
from Samples import *

def freeze(raw,blend,dest):
    dest.mkdir(parents=True,exist_ok=False)
    a=raw/'Winners'
    b=blend/'Winners'
    assert digest(a/'sequences.csv')==digest(b/'sequences.csv')
    shutil.copyfile(a/'sequences.csv',dest/'sequences.csv')
    records=[]
    for source,arm in [(a,'DEM'),(b,'Blend')]:
        for seed in SEEDS:
            label=f'{arm}-{seed}'
            src=source/label
            info=json.loads((src/'winner.json').read_text())
            assert info['seed']==seed and info['arm']==arm and info['data_manifest']==digest(DATA/'manifest.csv')
            assert info['sha256']==digest(src/'winner.bin') and info['shader']==digest(src/'Genome.hlsl')
            scores=read_csv(src/'candidates.csv')
            metric=info['winner']['selection']
            assert len(scores)==info['budget'] and metric==min(float(s['selection']) for s in scores)
            assert 1<=info['winner']['state_words']<=2 and info['winner']['parameters']<=76
            records.append((metric,label))
            shutil.copytree(src,dest/label)
    metric,label=min(records)
    best=dest/label
    (dest/'Small').mkdir()
    for name in ['winner.json','winner.bin','Genome.hlsl']:
        shutil.copyfile(best/name,dest/'Small'/name)
    print(label,metric)
if __name__=='__main__':
    freeze(*map(Path,sys.argv[1:]))
