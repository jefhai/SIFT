"""Run the actual 300k auger workload with readbacks outside the FPS test."""
import csv
import os
from pathlib import Path
import subprocess
import sys

out=Path(sys.argv[1]).resolve()
driver, = (out/'raw').glob('bed[12][09].cjs')
src=driver.read_text(encoding='utf-8')
fast='auger20fast.wgsl' in src
ticks=7 if fast else 20
if 'auger20.wgsl' not in src and 'auger19.wgsl' not in src and not fast:
    raise RuntimeError('Use a results folder from accuracy.py')
clock='Math.floor(frame*420/40)' if fast else 'frame*30'
start=src.index('const jobs=[')
end=src.index(']',start)+1
src=src[:start]+"const jobs=[{job:'drive_300k',count:300000,rpm:150,duration:10}]"+src[end:]
# Match the timed profile and sample all 600 frames. Each snapshot describes
# the last of the ticks. Readback costs are excluded from the FPS benchmark.
for old,new in [('duration*40','duration*60'),('encoder,1/40','encoder,1/60'),
                ('frame<=4||frame%4===0','true'),(clock, f'frame*{ticks}'),
                ('time_s:frame/40','time_s:frame/60'),('duration*10+4','duration*60+1')]:
    if old not in src:
        raise ValueError(old)
    src=src.replace(old,new)
test=driver.with_name('transport.cjs')
test.write_text(src,encoding='utf8')
csvfile=out/'drive300k.csv'
subprocess.run(['node',test],env=dict(os.environ,SIFT_BED_CSV=str(csvfile),
    SIFT_WEB=os.environ.get('SIFT_WEB',str(Path(__file__).resolve().parents[3]/'SiftWeb/public'))),check=True)
with csvfile.open(newline='') as f:
    rows=list(csv.DictReader(f))
if len(rows)!=601 or any(int(r['tick'])!=ticks*i or int(r['grains'])!=300000 for i,r in enumerate(rows)):
    raise ValueError('Missing frames')
if fast and any(int(r['physical_updates'])!=7*i+min(7*i,105) for i,r in enumerate(rows)):
    raise ValueError('Incorrect number of release substeps')
for k in ['dropped_directed_contacts','grains_with_drops','near_mat_surface','above_420_mm']:
    values=[int(r[k]) for r in rows]
    print(k,'max',max(values),'last',values[-1],'nonzero samples',sum(bool(v) for v in values))
