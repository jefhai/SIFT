"""Audit point pairs and combine scores, measured time and published trajectory data."""
import argparse, csv, re, subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
SRC=HERE.parents[2]/'Approaches'
SAND=SRC/'10-EXAMM-7'/'Results'/'Sand'
SAMPLES=(0,1,60,75,150,225,299,300)

def csv_rows(file):
    with file.open(encoding='utf8') as f:
        return list(csv.DictReader(f))

def save(name,rows):
    with (HERE/name).open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)

def published(html,dim):
    # Extract numeric statistics from TRACE v2 Appendix A, checking ID and order.
    table=3 if dim==2 else 4
    records=[]
    for row in re.findall(r'<tr id="A1\.T'+str(table)+r'\.[^>]+>(.*?)</tr>',html,re.S):
        cells=[re.sub('<[^>]+>', '',x).strip().replace(',','') for x in re.findall('<td [^>]+>(.*?)</td>',row,re.S)]
        if not cells or not cells[0].isdigit():continue
        assert int(cells[0])==len(records)+1
        records.append((int(cells[1]),float(cells[3 if dim==2 else 2])/100))
    assert len(records)==(30 if dim==2 else 100)
    return records

def main(args):
    scenes,measurements,curves=[],[],[]
    html=args.paper.read_text(encoding='utf8')
    validation=csv_rows(SRC/'09-EXAMM-6'/'Results'/'Sand'/'SandGPU-3'/'trajectories.csv')
    for dim in [3,2]:
        pub=published(html,dim)
        for model in ['Graph','Uniform']:
            tag=f'{model}-{dim}'
            timing=csv_rows(args.scratch/tag/'times.csv')
            original=csv_rows(SAND/tag/'trajectories.csv')
            archived=csv_rows(SAND/tag/'curves.csv')
            assert len(timing)==len(original)==len(pub)
            def run(i):
                k=i+1
                n=pub[i][0]
                assert n==int(timing[i]['particles'])==int(original[i]['particles'])
                def stats(ref):
                    src=args.scratch/tag/str(k)/('reference.bin' if ref else 'pred.bin')
                    proc=subprocess.run([str(args.scan.resolve()),str(dim),str(n),str(int(ref)),str(src)],
                                        check=True,capture_output=True,text=True)
                    return {int(t):(int(pairs),float(mean),int(edges or 0))
                            for t,pairs,mean,edges in csv.reader(proc.stdout.splitlines())}
                pred=stats(False)
                assert len(pred)==301
                if tag=='Graph-3':
                    ref=stats(True)
                    for step in SAMPLES:
                        nc=ref[step][2]
                        if step%75==0:
                            assert abs(nc-int(validation[i][f'edges_ref_{step}']))<=2
                        if step==0:assert pred[step]==ref[step]
                        measurements.append(dict(trajectory=k,particles=n,step=step,
                            predicted_edges=pred[step][2],reference_edges=nc,
                            predicted_overlap_pairs=pred[step][0],reference_overlap_pairs=ref[step][0]))
                return np.array([pred[t][:2] for t in range(1,301)])
            with ThreadPoolExecutor(args.workers) as pool:
                data=np.stack(list(pool.map(run,range(len(pub)))))
            for t in range(300):
                curves.append(dict(dim=dim,model=model,step=t+1,mean_rmse=archived[t]['rmse_mean'],
                    mean_overlap_pct=data[:,t,1].mean(),total_pairs=int(data[:,t,0].sum()),
                    scenes_without_overlap=int((data[:,t,0]==0).sum())))
            for i,(n,published_rmse) in enumerate(pub):
                item=timing[i]
                scenes.append(dict(dim=dim,model=model,trajectory=i+1,particles=n,
                    mean_rmse=original[i]['roll_avg'],published_trace_rmse=published_rmse,
                    mean_overlap_pct=data[i,:,1].mean(),final_overlap_pct=data[i,-1,1],
                    wall_ms_per_step=1000*float(item['process_wall_s'])/300,
                    workers=item['workers'],exe_sha256=item['exe_sha256']))
            print(tag,'mean overlap',data[:,:,1].mean(),'max average',data[:,:,1].mean(0).max(),flush=True)
    save('contacts.csv',sorted(measurements,key=lambda r:(r['trajectory'],r['step'])))
    save('curves.csv',curves)
    save('scenes.csv',scenes)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--scan',type=Path,required=True)
    p.add_argument('--scratch',type=Path,required=True)
    p.add_argument('--paper',type=Path,required=True)
    p.add_argument('--workers',type=int,default=6)
    main(p.parse_args())
