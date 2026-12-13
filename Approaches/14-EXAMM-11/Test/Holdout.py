"""Post-fit component checks on the 18 withheld inputs. Does not change exported weights."""
import sys,json
from pathlib import Path
import numpy as np
here=Path(__file__).resolve().parent
folder=here.parent/'Train'
sys.path.insert(0,str(folder))
import Fit,Arrival
work=Path(sys.argv[1])
data=work/'Train'/'Data'
paths=sorted(data.glob('*-test'))
assert len(paths)==18
inputs=[(p.name,np.fromfile(p/'trajectory.bin','<f4').reshape(97,144,4).astype('d')) for p in paths]
links=Fit.support_inputs(inputs)
fit=json.loads((folder/'fit.json').read_text())
momentum=json.loads((folder/'arrival.json').read_text())
g,n,y=links
s=((n>fit['tilt']) & (g<fit['cut_mm'])).any(axis=1)
pars=np.array(fit['travel'])
free=Fit.rollout(pars,Fit.flight(inputs))[0]
masked=Arrival.gaps(inputs)
results={'split':'test','inputs':[p.name for p in paths],
         'travel':free,
         'support_classifier_before_packing_calibration':dict(rows=len(s),positive=int(y.sum()),false_support=int((s&~y).sum()),false_release=int((~s&y).sum())),
         'delayed_observations':dict(clips=len(masked[0]),zero_weight_mm=Arrival.evaluate(masked,pars,0.)[0],
                                     fitted_mm=Arrival.evaluate(masked,pars,momentum['sender'])[0]),
         'hashes':{f:Fit.sha(folder/f) for f in ('fit.json','arrival.json','packing.json','Learned.hlsl','Arrival.hlsl','Packing.hlsl')}}
p=here.parent/'Results'/'components.json'
p.write_text(json.dumps(results,indent=2,allow_nan=False)+'\n')
print(free,results['delayed_observations'])
