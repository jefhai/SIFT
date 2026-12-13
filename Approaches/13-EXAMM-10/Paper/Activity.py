"""Post-fit causal check on the 13 held-out validation trajectories from the training prefixes."""
import csv,sys,subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from Run import here,model,harness
from Validate import validate
import numpy as np
work=Path(sys.argv[1]).resolve()
source=here/'Frozen.cpp'
frozen=model/'Train'/'Hybrid'
def run(key):
    target=work/'Activity'/key
    target.mkdir(parents=True,exist_ok=False)
    cpp=source.read_text()
    header=(frozen/'Motion.hlsl').read_text()
    assert cpp.count('if(!activeNode(')==1 and header.count('return l2_8>0.f ?')==1
    if key!='normal':
        cpp=cpp.replace('if(!activeNode(','if(false && !activeNode(')
    if key=='both':
        header=header.replace('return l2_8>0.f ?','return true ?')
    exe=target/'Probe.exe'
    (target/'Motion.hlsl').write_text(header)
    (target/'Probe.cpp').write_text(cpp)
    subprocess.run([sys.argv[2],'-std=c++20','-O3','-static','-Wl,--threads=1','-I',str(here),'-I',str(frozen),
                    str(target/'Probe.cpp'),'-o',str(exe)],check=True)
    validate(exe,work/'MPM',target)
    with (target/'validation.csv').open() as f:
        return [dict(mode=key,**r) for r in csv.DictReader(f)]
with ThreadPoolExecutor(max_workers=3) as pool:
    results=list(pool.map(run,['normal','no_prefilter','both']))
assert len(results)==3 and all(len(t)==13 for t in results)
with (here/'Results'/'activity.csv').open('w',newline='') as out:
    w=csv.DictWriter(out,fieldnames=list(results[0][0]))
    w.writeheader()
    for table in results:
        w.writerows(table)
        assert [r['scene'] for r in table]==[r['scene'] for r in results[0]]
        for dim in ('2D','3D'):
            a=[r for r in table if r['scene'].startswith(dim)]
            print(table[0]['mode'],dim,*[np.mean([float(r[k]) for r in a]) for k in ('rmse','final','peak_ratio','static_fraction')])
