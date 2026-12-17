"""Refit each evolution winner with native EXAMM over every training sequence."""
from launch import launch,Path,sys,ThreadPoolExecutor
from time import sleep
import json, csv

def refine(work,src,base):
    s=int(src.name)
    v=s//1000
    for _ in range(600):
        if (src/'winner.json').exists():break
        sleep(1)
    if not (src/'winner.json').exists():raise RuntimeError(src)
    resume=src/'winner.bin'
    width=json.loads((src/'config.json').read_text())['width']
    for index,rate in enumerate([.003,.001,.0003]):
        dest=base/str(s)/('refit'+str(index+1))
        launch(work,v,dest,s+1000*index,width,0,3 if index<2 else 2,0,0,rate,resume)
        resume=dest/'winner.bin'
if __name__=='__main__':
    work=Path(sys.argv[1]).resolve()
    source=work/sys.argv[2]
    runs=sorted([p for p in source.iterdir() if p.is_dir() and p.name.isdigit()],reverse=True)
    with ThreadPoolExecutor(6) as pool:list(pool.map(lambda src:refine(work,src,work/sys.argv[3]),runs))

