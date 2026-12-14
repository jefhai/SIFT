"""Compare the packed core with the frozen EXAMM model on local Sand inputs."""
import argparse
import json
from pathlib import Path
import struct
import sys
import tempfile
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from Fit import GPU


def check(archived, packed, data, d):
    genome=json.loads((HERE.parent/f"Results/Refine/D{d}/Selected.json").read_text())["genome"]
    weights=json.loads((HERE/"Core.json").read_text())
    assert len(genome)==33 and len(weights)==252
    with tempfile.TemporaryDirectory(prefix="Long check ",dir=packed) as name:
        queue=Path(name)
        old=GPU(archived,data,d,queue=queue)
        try:
            a=old.run("train",1,20,genome)
            old.run("valid",1,300,genome,capture=0)
        finally:
            old.finish()
        new=GPU(packed,data,d,queue=queue)
        try:
            record=bytearray((data/f"train/D{d}-1.bin").read_bytes())
            # A synthetic ID ensures the streaming path never falls back to disk.
            struct.pack_into("<I",record,4,1000)
            new.p.stdin.write("upload 1000\n")
            new.p.stdin.flush()
            new.p.stdin.buffer.write(record)
            new.p.stdin.buffer.flush()
            assert new.p.stdout.readline().strip()=="loaded 1000"
            b=new.run("train",1000,20,genome+weights)
            changed=weights.copy()
            changed[-2:]=[3.5,-3.5]
            changed[22]+=1
            c=new.run("train",1000,20,genome+changed)
            new.run("valid",1,300,genome+weights,capture=1)
            print(new.adapter, d, "20-step RMSE", a["rmse"], b["rmse"], "perturbed", c["rmse"])
            assert abs(a["rmse"]-b["rmse"])<5e-6
            assert abs(b["rmse"]-c["rmse"])>1e-10
        finally:
            new.finish()
        baseline=np.fromfile(queue/f"D{d}-0.raw","<f4").reshape(300,-1,4)
        count=baseline.shape[1] if d==2 else 1900
        ids=np.arange(count)*baseline.shape[1]//count
        prior=baseline[4::5,ids,:3]
        clip=np.fromfile(queue/f"D{d}-1.raw","<f4").reshape(60,count,3)
        assert np.isfinite(clip).all() and np.max(np.abs(clip[0]-prior[0]))<1e-4
        print("Captured",clip.shape,"frame 5 peak coordinate difference",np.abs(clip[0]-prior[0]).max())


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for k in ("archived","packed","data"):
        parser.add_argument(k,type=Path)
    args=parser.parse_args()
    for dim in (2,3):
        check(args.archived,args.packed,args.data,dim)
