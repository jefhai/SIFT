"""Check exact train/validation/public overlap and the archived calibration inputs."""
from Engine import *
from records import index_test
from Refine import rows

def verify(raw,test):
    results=[]
    data=v10.parent/'09-EXAMM-6'
    calibration=rows(data/'Results'/'material.csv')
    for d in (2,3):
        path,offsets=index_test(test,d)
        partial=test/(path.stem+'-train-part.tfrecord')
        source=raw/(path.stem+'-train.tfrecord')
        if partial.exists():
            with source.open('rb')as f:
                assert f.read(partial.stat().st_size)==partial.read_bytes()
        def evidence(f,offset,size):
            f.seek(offset)
            buf=f.read(size)
            assert len(buf)==size
            return hashlib.sha256(buf).hexdigest(),hashlib.sha256(decode(buf,d)[:2].tobytes()).hexdigest()
        observed=[]
        with source.open('rb')as f:
            for r in rows(v10/'MPM'/'index.csv'):
                if int(r['folder'][0])!=d:continue
                sha,seed=evidence(f,int(r['offset']),int(r['size']))
                assert sha==r['sha256']
                observed.append([d,r['split'],int(r['index']),sha,seed])
        with path.open('rb')as f:
            for j,(offset,size)in enumerate(offsets,1):
                observed.append([d,'test',j,*evidence(f,offset,size)])
        assert len({r[3]for r in observed})==len({r[4]for r in observed})==len(observed)
        legacy={r['sha256']for r in calibration if int(r['dim'])==d}
        assert len(legacy)==(4 if d==2 else 3)
        assert legacy=={r[3]for r in observed[:len(legacy)]}
        assert not any(r[3]in legacy for r in observed if r[1]!='train')
        for row in observed:results.append([*row,int(row[3]in legacy)])
        print(d,'unique payloads and seeds',len(observed),'legacy calibration matches',len(legacy))
    with (here/'Results'/'provenance.csv').open('w',newline='')as f:
        log=csv.writer(f,lineterminator='\n')
        log.writerow('dim split index payload_sha256 seed_sha256 material_csv'.split())
        log.writerows(results)
if __name__=='__main__':verify(*map(Path,sys.argv[1:3]))
