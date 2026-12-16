"""Compile the cleanup DLL and optionally run its full-bed D3D11 smoke test."""
import argparse
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "Assets/StreamingAssets/Approaches/Cleanup"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", default="clang++.exe")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    cc = [args.compiler, "-std=c++20", "-O3", "-static", "-Wl,--threads=1"]
    run([*cc, "-shared", "Cleanup.cpp", "-ld3d11", "-o", str(OUT / "Cleanup.dll")],
        cwd=HERE, check=True)
    if args.check:
        with TemporaryDirectory(dir=HERE) as tmp:
            exe = str(Path(tmp) / "Check.exe")
            run([*cc, "-municode", "Check.cpp", "-ld3d11", "-o", exe], cwd=HERE, check=True)
            run([exe, str(OUT.parent)], check=True)
