"""Additional validation controls for hidden motion and tensor paths."""
from Score import *

def controls(work,raw):
    locked=check(work)
    model=Relay(work)
    table=[]
    with ThreadPoolExecutor(max_workers=8) as pool:
        for d in (2,3):
            w,layers=locked[d]
            selected=json.loads((work/f'locked{d}.json').read_text())['candidate']
            # The simple lag knock-out in the search log leaves the skew cross
            # term alive. Disable that term as well to isolate recurrent state.
            controls=[('reset_state',(5,12,13,20)),('reset_all',(4,5,12,13,20))]
            known=rows(work/f'choose{d}.csv')
            for r in known:
                if r['eligible']=='0' or r['candidate']==selected:
                    label='trained' if r['candidate']==selected else r['candidate']
                    table.append([d,label,r['scene'],r['loss'],*[r[k] for k in fields]])
            valid=sequence(raw,d,'valid')
            def judge(pair):
                (label,disabled),(key,x)=pair
                trial=w.copy()
                trial[list(disabled)]=0
                pred=model(x[:2],trial,300,layers)
                s=scores(pred,x)
                assert pred is not None and np.isfinite(s).all()
                return [d,label,key,objective(s),*s]
            table.extend(pool.map(judge,[(control,case)for control in controls for case in valid]))
    out=here/'Results'
    with (out/'controls.csv').open('w',newline='')as f:
        log=csv.writer(f,lineterminator='\n')
        log.writerow(['dim','decoder','scene','loss',*fields])
        log.writerows(table)
    for d in (2,3):
        for key in dict.fromkeys(r[1]for r in table):
            values=np.array([r[3:]for r in table if r[:2]==[d,key]],float)
            assert len(values)==(10 if d==2 else 3)
            print(d,key,np.round(values.mean(0),6))

if __name__=='__main__':controls(*map(Path,sys.argv[1:3]))
