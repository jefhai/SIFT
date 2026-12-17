"""Check that each timing, physical test and cell export uses the intended files."""
from pathlib import Path
import hashlib
import json
import sys
import os
import subprocess
import argparse

study=Path(__file__).resolve().parents[1]
sift=study.parents[1]
bench=study/'Bench'
parser=argparse.ArgumentParser()
parser.add_argument('--web',type=Path,default=Path(os.environ.get('SIFT_WEB',sift.parent/'SiftWeb/public')))
parser.add_argument('--player-root',type=Path,default=sift/'Play',help='Directory containing the extracted Windows Sift.exe')
args=parser.parse_args()
results=study/'Results'
weights=study/'Train'
resources=sift/'Assets/Resources'

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def check(ok,name):
    if not ok:
        raise RuntimeError(f'Failed validation of {name}')

def run(script,*options):
    subprocess.run([sys.executable,'-B',script,*options],check=True,stdout=subprocess.DEVNULL)

run(weights/'freeze.py','--verify')
run(bench/'run.py',results,'--verify')
perf=json.loads((results/'performance.json').read_text())
for path,sha in perf['hashes'].items():
    check(digest(args.web/path)==sha,path)
check((weights/'Cell.hlsl').read_text()==(resources/'Auger20Net.cginc').read_text(),'D3D11 coefficients')
check(len([s for s in (results/'Tuned-seeds.txt').read_text().splitlines() if 'SEED OK' in s])==12,'seeds')
checks=json.loads((results/'runtime.json').read_text())
player=json.loads((results/'windows-release.json').read_text())
check(set(player)=={p for p in checks['sift'] if p.startswith('Play/')},'release files')
for path,sha in checks['sift'].items():
    if path.startswith('Play/'):
        check(digest(args.player_root/path[5:])==player[path],path)
    else:
        check(digest(sift/path)==sha,path)
for path,sha in checks['web'].items():
    check(digest(args.web/path)==sha,path)
for k in ['19','20','20fast']:
    folder=results/k
    lines=(folder/'checks.txt').read_text().strip().splitlines()
    check(len(lines)==22, 'score count')
    stored=folder/'checks.txt'
    # Re-score a temporary copy to avoid touching the archived observations.
    import tempfile,shutil
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copytree(folder,tmp,dirs_exist_ok=True)
        res=subprocess.run([sys.executable,'-B',bench/'accuracy.py',tmp,'--check','--model',k[:2],*(['--fast'] if k=='20fast' else [])],stdout=subprocess.DEVNULL)
        check(res.returncode==int(any(s.startswith('FAIL') for s in lines)),'threshold status '+k)
        check((Path(tmp)/'checks.txt').read_text()==stored.read_text(),'threshold replay '+k)
print('Verified native cell, source hashes, comparable workloads, report and score replay.')
