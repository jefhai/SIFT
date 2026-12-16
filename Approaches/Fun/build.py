"""Compile the Fun DLLs against the archived scene sources, without changing them."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1]/"Assets/StreamingAssets/Approaches/Fun"
NAMES = ["Grain", "EXAMM", "EXAMM2", "TRACE"]+[f"EXAMM{i}" for i in range(3,15)]


def build(scene, compiler):
    name=NAMES[scene-2]+"Fun.dll"
    cmd=[compiler,"-std=c++20","-O3","-static","-shared","-Wl,--threads=1",
         f"-DSIFT_SCENE={scene}","Fun.cpp","-ld3d11","-o",str(OUT/name)]
    result=subprocess.run(cmd,cwd=HERE,capture_output=True,text=True)
    if result.returncode:
        print(name,result.stderr,flush=True)
    else:
        print(name,flush=True)
    return result.returncode


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler",default="clang++.exe")
    parser.add_argument("--jobs",type=int,default=4)
    parser.add_argument("--scene",type=int,nargs="+",choices=range(2,18))
    parser.add_argument("--check",action="store_true",help="Exercise all 16 models on a hardware D3D11 device")
    args=parser.parse_args()
    OUT.mkdir(exist_ok=True,parents=True)
    with ThreadPoolExecutor(max_workers=args.jobs) as workers:
        status=list(workers.map(lambda scene:build(scene,args.compiler),args.scene or range(2,18)))
    if any(status):
        raise SystemExit(1)
    if args.check:
        with TemporaryDirectory(dir=OUT) as folder:
            exe=Path(folder)/"Check.exe"
            subprocess.run([args.compiler,"-std=c++20","-O3","-static","-municode",
                            "Check.cpp","-ld3d11","-o",str(exe)],cwd=HERE,check=True)
            subprocess.run([str(exe),str(OUT.parent)],check=True)
