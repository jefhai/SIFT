"""Audit the GPU trial outputs and regenerate the comparison charts without a GPU."""
import argparse
import csv
import shutil
import subprocess
import sys
from pathlib import Path
from Capture import FOCUS, MODELS, inventory

HERE = Path(__file__).resolve().parent
MEDIA = HERE.parents[2]/"Documentation/Media/Solvers12"


def read(path):
    with path.open(newline='', encoding='utf8') as f:
        return list(csv.DictReader(f))


def provenance(source,dest,assets):
    capture=read(source/'Capture.csv')
    binaries=read(source/'Assets.csv')
    if (len(capture)!=4 or len({r['adapter'] for r in capture})!=1 or
        len({r['host_sha256'] for r in capture[:3]})!=1):
        raise ValueError('Unexpected hardware or host metadata')
    selected=FOCUS if capture[0]['mode']=='focus3' else MODELS
    if [(r['part'],r['mode']) for r in capture]!=[
        ('All','focus3' if selected==FOCUS else '3'),('Dense','dense'),('Native','denseNative12'),('Pulses','all')]:
        raise ValueError('Inconsistent capture modes')
    if {r['model'] for r in read(dest/'summary.csv')}!={m for m,_ in selected}:
        raise ValueError('Timed solver list disagrees with the manifest')
    for m,subdir in selected:
        files=[r['path'] for r in binaries if r['model']==m]
        if len(files)<3 or len(set(files))!=len(files) or files[:2]!=[subdir+'/Bed.bin',subdir+'/'+m+'.dll']:
            raise ValueError('Incomplete shader or DLL manifest for '+m)
    beds=[r for r in binaries if r['path'].endswith('/Bed.bin')]
    if len({r['sha256'] for r in beds})!=1 or any(int(r['bytes'])!=1850398*16 for r in beds):
        raise ValueError('Inconsistent input beds')
    if assets:
        actual=[{k:str(v) for k,v in row.items()} for row in inventory(assets,selected)]
        if actual!=binaries:raise ValueError('Assets differ from captured configuration')
    for name in ('Capture.csv','Assets.csv'):
        if (source/name).resolve()!=(dest/name).resolve():
            shutil.copyfile(source/name,dest/name)


def run(path,*args):
    subprocess.run([sys.executable,"-B",path,*args],check=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",nargs="?",type=Path,help="Scratch directory containing All, Dense, Pulses and optionally Native")
    p.add_argument("--out",type=Path,default=MEDIA)
    p.add_argument("--assets",type=Path,help="Also compare the hashes with this build of the scene DLLs and shaders")
    p.add_argument("--parts",nargs="+",choices=("All","Dense","Pulses","Native"))
    a=p.parse_args()
    dest=a.out
    dest.mkdir(parents=True,exist_ok=True)
    fresh=a.source is not None
    def pick(folder,file=''):
        return a.source/folder/file if fresh else dest/file
    native=pick("Native","dense.csv") if fresh else dest/"native.csv"
    parts=a.parts or (["All","Dense","Pulses"]+(["Native"] if native.is_file() else []))
    if "All" in parts:
        run(MEDIA/"Plot.py",pick("All"),"--out",dest)
        run(MEDIA/"StrokeTime.py",pick("All"),"--out",dest)
        run(MEDIA/"Target.py",pick("All"),"--out",dest)
    if "Dense" in parts:
        run(HERE/"Timeline.py",pick("Dense"),dest)
    if "Native" in parts:
        run(HERE/"TrialVerify.py",native)
        with native.open(newline="") as f:
            records=list(csv.DictReader(f))
        if len(records)!=1226 or any(x["model"]!="EXAMM12" or x["native"]!="1" for x in records):
            raise ValueError("Expected a complete EXAMM - 12 native monitor")
        if native.resolve()!=(dest/"native.csv").resolve():
            shutil.copyfile(native,dest/"native.csv")
    if "Pulses" in parts:
        raw=[pick("Pulses")] if fresh else []
        run(HERE/"Transmission.py",*raw,"--out",dest)
        run(HERE/"TransmissionBands.py",dest,*(["--tracks",*raw] if fresh else []))
        run(HERE/"Sensitivity.py",dest)
    if not a.parts:
        provenance(a.source or dest,dest,a.assets)
    print("Verified",", ".join(parts),"in",dest)


if __name__=="__main__":
    main()
