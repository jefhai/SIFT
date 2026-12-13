"""Rebuild portable PyTorch weights from the published JSON for offline checks."""
from pathlib import Path
import json,sys,torch
from Model import Motion,source
from Emit import emit
p=Path(sys.argv[1])
dest=Path(sys.argv[2])
g=json.loads(p.read_text())
model=Motion(p)
with torch.no_grad():
    for layer,weights in zip(model.head[::2],g['decoder']):
        layer.weight.copy_(torch.tensor(weights['w']))
        layer.bias.copy_(torch.tensor(weights['b']))
assert emit(model.export())==emit(g)
dest.parent.mkdir(parents=True,exist_ok=True)
torch.save(model.state_dict(),dest)
