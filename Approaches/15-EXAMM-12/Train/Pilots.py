"""Archive the development sweep. These single passes are separate from the three repeats."""
from pathlib import Path
import sys,csv
root=Path(sys.argv[1])
out=Path(__file__).resolve().parents[1]/'Results'
def load(p):
    with p.open() as f:return list(csv.DictReader(f))
settings=[
 ('standard',.004,.003,'all','original','original'),
 ('standard',.020,.006,'all','original','original'),
 ('standard',.012,.005,'3D travel','original','original'),
 ('stress',.020,.005,'3D travel','original','original'),
 ('standard',.014,.006,'3D travel','lowered','original'),
 ('standard',.016,.006,'lateral','original','radial cutoff'),
 ('standard',.014,.006,'lateral','original','radial cutoff and cell range')]
with (out/'pilots.csv').open('w',newline='') as f:
    w=csv.writer(f)
    w.writerow(['pilot','edges','sender_mm','output_mm','coarse','pressure','exchange','mean_ms','p95_ms','f42_severe','f74_severe','f101_elevated','f184_severe','f184_height_mm','chosen'])
    for i,config in enumerate(settings,1):
        path=root/('Pilot%d'%i)
        entry,=load(path/'summary.csv')
        assert entry['model']=='EXAMM12' and int(entry['grains'])==1850398
        q={r['snapshot']:r for r in load(path/'quality.csv')}
        w.writerow([i,*config,entry['mean_gpu_ms'],entry['p95_gpu_ms'],q['F042']['over_50pct'],q['F074']['over_50pct'],
                    q['F101']['above75'],q['F184']['over_50pct'],q['F184']['mean_y_mm'],int(i==7)])
