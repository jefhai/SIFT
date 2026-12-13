"""Audit the GPU trial outputs and regenerate the comparison charts without a GPU."""
import argparse
import csv
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MEDIA = HERE.parents[2]/"Documentation/Media/Solvers11"


def run(path,*args):
    subprocess.run([sys.executable,"-B",path,*args],check=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",nargs="?",type=Path,help="Scratch directory containing All, Dense, Pulses and optionally Native")
    p.add_argument("--out",type=Path,default=MEDIA)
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
        if len(records)!=1226 or any(x["model"]!="EXAMM11" or x["native"]!="1" for x in records):
            raise ValueError("Expected a complete EXAMM - 11 native monitor")
        if native.resolve()!=(dest/"native.csv").resolve():
            shutil.copyfile(native,dest/"native.csv")
    if "Pulses" in parts:
        raw=[pick("Pulses")] if fresh else []
        run(HERE/"Transmission.py",*raw,"--out",dest)
        run(HERE/"TransmissionBands.py",dest,*(["--tracks",*raw] if fresh else []))
    print("Verified",", ".join(parts),"in",dest)


if __name__=="__main__":
    main()
