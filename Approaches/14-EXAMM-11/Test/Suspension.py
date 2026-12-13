"""Run after the Air audit. Can also check its archived deterministic counters."""
from pathlib import Path
from csv import DictReader
import sys

def check(ok,message):
    if not ok:raise ValueError(message)
def verify(root):
    def load(file):
        with (root/file).open(encoding='utf8') as f:return list(DictReader(f))
    cold=load('cold.csv')
    for model in ('EXAMM9','EXAMM10','EXAMM11'):
        rows=[r for r in cold if r['model']==model]
        check([int(r['frame']) for r in rows]==[3,6,18,60],'Cold fixture incomplete '+model)
        for r in rows:
            check(int(r['injected'])==352,'Injection count mismatch')
            if model!='EXAMM11':
                check(int(r['exact'])==352,'Earlier release failure no longer reproducible')
            else:
                check(int(r['suspended'])==0,'Frozen grains at frame '+r['frame'])
                if int(r['frame'])>=18:
                    check(int(r['above_bed_all'])==0,'Unresolved descent at '+r['seconds']+' seconds')
    windows=[r for r in load('windows.csv') if r['model']=='EXAMM11']
    check(sorted((int(r['slats']),int(r['end'])) for r in windows)==
          [(n,k) for n in (12,21) for k in (99,123,474)],'Incomplete support checks')
    for r in windows:
        check(int(r['frozen_detached'])==0,'Stationary unsupported grain in '+r['slats']+' slats, frame '+r['end'])
    print('PASS control symptoms, 352 releases and six support windows')
if __name__=='__main__':
    verify(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/'Air'/'Results')
