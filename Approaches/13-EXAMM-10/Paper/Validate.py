"""Roll out complete withheld training-prefix trajectories before testing."""
import csv,sys,hashlib
from pathlib import Path
import numpy as np
from records import decode
from evaluate import predict
def validate(exe,folder,out):
    index=Path(__file__).resolve().parents[1]/'MPM'/'index.csv'
    with index.open() as stream, (out/'validation.csv').open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['scene','rmse','final','peak_ratio','peak_position','static_fraction'])
        for row in csv.DictReader(stream):
            if row['split']!='valid':continue
            dim=int(row['folder'][0])
            path=folder/(row['source'].split('/')[0]+'-train.tfrecord')
            with path.open('rb') as source:
                source.seek(int(row['offset']))
                raw=source.read(int(row['size']))
            assert hashlib.sha256(raw).hexdigest()==row['sha256']
            x=decode(raw,dim)
            y,_=predict(exe,out,x[:2],300)
            err=np.sqrt(((x[1:]-y)**2).sum(-1).mean(1))
            peak=lambda a: ((np.diff(a,axis=0)**2).sum((1,2))).max()
            result=[row['folder'],err.mean(),err[-1],peak(y)/peak(x[1:]),np.abs(y).max(),(y[-1]==y[-2]).all(1).mean()]
            writer.writerow(result);print(*result,flush=True)
