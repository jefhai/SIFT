"""Collect a serial D3D11 capture and verify that the input binaries did not change."""
from argparse import ArgumentParser
import csv
import hashlib
from pathlib import Path
import subprocess
import time

MODELS=[
    ('Grain','02-Grain'),('TRACE','05-TRACE'),('EXAMM','03-EXAMM'),('EXAMM2','04-EXAMM-2'),
    *((f'EXAMM{i}',f'{i+3:02}-EXAMM-{i}') for i in range(3,13))]
FOCUS=[MODELS[i] for i in (0,1,11,12,13)]


def sha256(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for part in iter(lambda:f.read(1024*1024),b''):
            h.update(part)
    return h.hexdigest()


def inventory(path,models):
    records=[]
    seed=None
    for model,folder in models:
        src=path/folder
        kernels=sorted((src/'DEM' if model=='EXAMM10' else src).glob('*.cso'))
        if not kernels:
            raise ValueError('Missing shaders in '+folder)
        for file in [src/'Bed.bin',src/(model+'.dll'),*kernels]:
            size=file.stat().st_size
            digest=sha256(file)
            if file.name=='Bed.bin':
                if size!=1850398*16 or digest!=(seed or digest):
                    raise ValueError('Prepared bed differs in '+folder)
                seed=digest
            records.append(dict(model=model,path=file.relative_to(path).as_posix(),bytes=size,sha256=digest))
    return records


def write(path,rows):
    with path.open('w',newline='',encoding='utf8') as f:
        writer=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def run(a):
    selected=FOCUS if a.focus else MODELS
    before=inventory(a.assets,selected)
    print('Verified',len(before),'assets for',len(selected),'solvers',flush=True)
    if a.check_only:return
    path=a.output.resolve()
    executables=(a.bin or path.parent).resolve()
    hosts=[executables/'Trial.exe',executables/'Transmission.exe']
    hashes=[sha256(e) for e in hosts]
    path.mkdir(parents=True,exist_ok=False)
    write(path/'Assets.csv',before)
    summary=[]
    for name,host,mode in [('All',0,'focus3' if a.focus else '3'),('Dense',0,'dense'),
                          ('Native',0,'denseNative12'),('Pulses',1,'all')]:
        log=path/(name+'.log')
        print('Starting',name,flush=True)
        start=time.monotonic()
        with log.open('wb') as f:
            subprocess.run([hosts[host],a.assets.resolve(),path/name,mode],stdout=f,stderr=subprocess.STDOUT,
                           check=True,cwd=path)
        lines=log.read_text(encoding='utf8',errors='replace').splitlines()
        adapter=next((s.removeprefix('D3D11 device ') for s in lines if s.startswith('D3D11 device ')),None)
        if not lines or not lines[-1].startswith('PASS ') or not adapter:
            raise RuntimeError('Capture lacks a completion marker or adapter name in '+str(log))
        if summary and adapter!=summary[0]['adapter']:
            raise RuntimeError('GPU changed during comparison')
        summary.append(dict(part=name,mode=mode,adapter=adapter,host=hosts[host].name,
                            host_sha256=hashes[host],completion=lines[-1]))
        print(lines[-1],f'({time.monotonic()-start:.1f} s)',flush=True)
    if inventory(a.assets,selected)!=before or hashes!=[sha256(e) for e in hosts]:
        raise RuntimeError('Asset or host changed during capture')
    write(path/'Capture.csv',summary)
    print('PASS unchanged binaries, bed and adapter',flush=True)


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('assets',type=Path)
    p.add_argument('output',type=Path,help='Fresh subfolder of the host build directory')
    p.add_argument('--bin',type=Path,help='Directory containing Trial.exe and Transmission.exe')
    p.add_argument('--focus',action='store_true',help='Run only the five recent comparison scenes in the timed pass')
    p.add_argument('--check-only',action='store_true',help='Read the asset inventory without opening any DLL or GPU')
    run(p.parse_args())
