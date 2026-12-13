"""Select the Sand velocity readout on training prefixes only."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
import struct
import tempfile
import subprocess
import argparse
import json
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"09-EXAMM-6"/"Paper"))
from records import decode,sha256
from metrics import metrics


def prefix(path,dim,n):
    with path.open("rb") as f:
        for _ in range(n):
            size,_=struct.unpack("<QI",f.read(12))
            yield decode(f.read(size),dim)
            f.read(4)


def run(job):
    params,x=job
    _,n,d=x.shape
    with tempfile.TemporaryDirectory(dir=args.out) as tmp:
        src=Path(tmp)/"seed.bin"
        dst=Path(tmp)/"output.bin"
        src.write_bytes(struct.pack("<II",n,d)+x[:2].tobytes())
        if params:
            subprocess.run([args.fit,src,dst,"300"],input=" ".join(map(str,params)),
                           text=True,check=True)
        else:
            subprocess.run([args.original,src,dst,"300"],check=True)
        m=metrics(np.fromfile(dst,dtype="<f4").reshape(301,n,d),x[1:])
        m["loss"]=m["roll_avg"]+.3*m["final"]+.08*m["ke_mae"]+.03*abs(m["ke_peak_ratio"]-1)
        return m


def average(items):
    return {k:float(np.mean([item[k] for item in items])) for k in items[0]}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("fit","original","data","out"):
        p.add_argument("--"+key,required=True,type=Path)
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    candidates=[None,(1,.35,.95,.5),(1.14,.35,.95,.5),(1.14,.65,.8,.75),
                (1.14,.9,.65,1),(1.23,.35,.9,.85),(1.23,.6,1,.5),
                (1.23,.85,.8,.9),(1.14,.2,1,.9),(1.08,.65,.95,1)]
    header="inline Transfer fitted(int d){\n"
    report={"fit_sha256":sha256(args.fit),"original_sha256":sha256(args.original)}
    with ThreadPoolExecutor(max_workers=7) as pool:
        for dim,name,count in [(3,"Sand-3D",3),(2,"Sand",10)]:
            path=args.data/(name+"-train-part.tfrecord")
            data=list(prefix(path,dim,count))
            n=2 if dim==3 else 7
            table=[]
            jobs=[(params,x) for params in candidates for x in data[:n]]
            results=iter(pool.map(run,jobs))
            for params in candidates:
                item=dict(weights=params,train=average([next(results) for x in range(n)]))
                table.append(item)
                print(dim,params,item["train"],flush=True)
            choice=min(table[1:],key=lambda a:a["train"]["loss"])["weights"]
            print("winner",dim,choice,flush=True)
            header+="    if(d=="+str(dim)+")return {"+",".join(str(float(x))+"f" for x in choice)+"};\n"
            val=[average(list(pool.map(run,[(params,x) for x in data[n:]]))) for params in (None,choice)]
            print("train-prefix holdout",dim,val,flush=True)
            report[name]=dict(prefix_sha256=sha256(path),fit_ids=list(range(1,n+1)),
                              check_ids=list(range(n+1,count+1)),candidates=table,
                              selected=choice,original_check=val[0],adapted_check=val[1])
            (args.out/"fit.json").write_text(json.dumps(report,indent=2)+"\n")
    (args.out/"Fitted.h").write_text(header+'    throw runtime_error("Unsupported dimension");\n}\n')
