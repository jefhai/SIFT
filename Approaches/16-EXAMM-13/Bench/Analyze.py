"""Basket-relative ID and flux audit. No solver modification."""
from pathlib import Path
import csv,sys
import numpy as np
here=Path(__file__).resolve().parent
def frames(fn):
    raw=np.memmap(fn.with_suffix('.bin'),dtype=[('i','<u4'),('p','<f4',4)],mode='r')
    for f in csv.DictReader(fn.open()):
        offset=int(f['offset'])
        size=int(f['records'])
        data=raw[offset:offset+size]
        assert len(data)==size
        # Local +Z is the cutting edge. Floor upper surface is Y=0.
        c,s=np.cos(float(f['pitch'])),np.sin(float(f['pitch']))
        a,b=np.cos(float(f['yaw'])),np.sin(float(f['yaw']))
        basis=np.array([[a,0,-b],[b*s,c,a*s],[b*c,-s,a*c]])
        world=data['p'][:,:3].astype('d')*1000
        r=data['p'][:,3].astype('d')*1000
        p=(world-np.array([float(f[k]) for k in 'xyz'])*1000)@basis.T
        x,y,z=p.T
        footprint=(abs(x)<53)&(abs(z)<64)
        rim=24-.28125*z
        m=4*np.pi/3*.0016*r**3
        yield f,data['i'],world,p,r,m,footprint,rim
def save(fn,rows):
    with fn.open('w',newline='') as fp:
        w=csv.DictWriter(fp,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def analyze(fn):
    result=[]
    prev=None
    t0=None
    for f,ids,world,p,r,m,foot,rim in frames(fn):
        t=float(f['ms'])
        if t< -175:continue
        x,y,z=p.T
        up=foot&(y>=0)
        inside=up&(y<rim)
        wide=(abs(x)<60)&(abs(z)<71)&(y>=-3)
        high=foot&(y>=rim)
        mass=lambda q:float(m[q].sum())
        row=dict(tag=fn.stem,frame=int(f['frame']),ms=t,floor_mm=float(f['y'])*1000,
           above75_g=float(f['above75_g']),basket_g=mass(up),below_rim_g=mass(inside),over_rim_g=mass(high),wide_g=mass(wide),
           basket_n=int(up.sum()),below_rim_n=int(inside.sum()),over_rim_n=int(high.sum()),
           upper_g=mass(foot&(y>5)),bottom_g=mass(foot&(y>=0)&(y<2)),
           mean_mm=float(np.average(y[up],weights=m[up])),p50_mm=float(np.median(y[up])),p95_mm=float(np.percentile(y[up],95)),p99_mm=float(np.percentile(y[up],99)),
           front_g=mass(up&(z>0)),toe_g=mass(up&(z>42)),behind_g=mass(up&(z<-42)))
        if t==0:t0=ids[up].copy(),world[up,1].copy(),p[up,1].copy(),m[up].copy()
        for key in ('entered_g','left_g','from_below_g','from_side_g','fresh_g','same_g','retained_g','same_world_dy_mm','same_rise_1mm_g','same_fall_1mm_g'):row[key]=0.
        if prev is not None:
            oldi,oldp,oldm,was=prev
            common,ii,jj=np.intersect1d(ids,oldi,assume_unique=True,return_indices=True)
            enter=np.ones(len(ids),bool);enter[ii]=~was[jj]
            left=np.ones(len(oldi),bool);left[jj]=~up[ii]
            row['entered_g']=mass(enter&up)
            row['left_g']=float(oldm[left&was].sum())
            gain=up[ii]&~was[jj]
            row['from_below_g']=float(m[ii[gain&(oldp[jj,1]<0)]].sum())
            row['from_side_g']=float(m[ii[gain&(oldp[jj,1]>=0)]].sum())
            assert abs(result[-1]['basket_g']+row['entered_g']-row['left_g']-row['basket_g'])<1e-6
        if t0 is not None:
            anchor,w0,y0,mm=t0
            common,i,j=np.intersect1d(anchor,ids,assume_unique=True,return_indices=True)
            row['same_g']=float(mm[i].sum())
            row['retained_g']=float(mm[i[up[j]]].sum())
            row['fresh_g']=mass(up)-row['retained_g']
            dy=world[j,1]-w0[i]
            row['same_world_dy_mm']=float(np.average(dy,weights=mm[i]))
            row['same_rise_1mm_g']=float(mm[i[dy>1]].sum())
            row['same_fall_1mm_g']=float(mm[i[dy< -1]].sum())
        prev=ids,p,m,up
        result.append(row)
    return result
if __name__=='__main__':
    sets=[here/'Runs'/x for x in sys.argv[1:]] or sorted((here/'Runs').glob('*.csv'))
    allrows=[]
    for fn in sets:
        rows=analyze(fn)
        allrows+=rows
        print(fn.stem)
        for a in rows:
            if abs(a['ms'])<=51 or round(a['ms']) in (-100,100,200,400):
                print('%4d'%round(a['ms']),*(f"{a[k]:.2f}" for k in ('basket_g','below_rim_g','over_rim_g','upper_g','mean_mm','p95_mm','entered_g','from_below_g','fresh_g','same_world_dy_mm','same_rise_1mm_g')))
    save(here/'measures.csv',allrows)
