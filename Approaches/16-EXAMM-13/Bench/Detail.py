from Analyze import *
from ctypes import CDLL,c_int,c_void_p
dll=CDLL(str(here/'Contacts.dll'))
dll.audit.argtypes=[c_int,c_void_p,c_void_p,c_void_p]
dll.audit.restype=None
def audit(p,r):
    a=np.ascontiguousarray(np.column_stack([p,r]),dtype='d')
    assert a.shape==(len(r),4) and np.max(r)<2
    peak=np.zeros(len(a),'d')
    peers=np.zeros(len(a),'i')
    dll.audit(len(a),a.ctypes.data,peak.ctypes.data,peers.ctypes.data)
    return peak,peers

def detail(fn):
    data=[]
    tag=fn.stem
    steps=int(tag.split('-')[-1])
    prev=None
    for f,ids,w,p,r,m,foot,rim in frames(fn):
        t=float(f['ms'])
        if t< -170:prev=f;continue
        ticks=int(f['frame'])*steps
        phase=(ticks*5-6*int(f['step'])) if tag.startswith("EXAMM") else 0
        assert 0<=phase<=5
        actual=lambda k:float(f[k])+(float(prev[k])-float(f[k]))*phase/(steps*5)
        pitch=actual('pitch')
        a,b=np.cos(actual('yaw')),np.sin(actual('yaw'))
        c,s=np.cos(pitch),np.sin(pitch)
        q=(w-np.array([actual(k) for k in 'xyz'])*1000)@np.array([[a,0,-b],[b*s,c,a*s],[b*c,-s,a*c]]).T
        prev=f
        x,y,z=q.T
        above=(abs(x)<53)&(abs(z)<64)&(y>=0)
        if not above.any():continue
        mask=foot&(p[:,1]>=0)
        peak,peers=audit(q,r)
        total=m[above].sum()
        def g(b):return float(m[b].sum())
        nd=int(f['slots'])
        space=109/(nd+1)
        # Projected centres in the gaps, excluding solid crossbars.
        slat=np.clip(np.round((x+54.5)/space),1,nd)*space-54.5
        gap=(abs(x-slat)>1.5)&(z<53)&(z>-52)&(abs(z)>2.5)
        row=dict(tag=tag,ms=t,lag_ms=phase/2.4,lag_mm=1000*(float(f['y'])-actual('y')),
          shown_g=g(mask),aligned_g=total,deck_band_g=g((abs(x)<53)&(abs(z)<64)&(y>=-3)),
          mean_depth_pct=100*np.average(peak[above],weights=m[above]),
          deep10_g=g(above&(peak>.10)),deep25_g=g(above&(peak>.25)),
          deep50_g=g(above&(peak>.50)),no_overlap_g=g(above&(peers==0)),
          clear_g=g(above&(y-r>.5)),below_near_g=g((abs(x)<53)&(abs(z)<64)&(y<0)&(y>=-3)),
          open_g=g(above&gap),p95_mm=np.percentile(y[above],95))
        if t==0:
            ref=ids[above].copy(),w[above,1].copy(),m[above].copy(),peak[above].copy(),ids.copy(),y.copy(),gap.copy()
        for k in ['cohort_g','cohort_dy_mm','cohort_deep10_g','exited_g','new_g','new_from_below_g','new_over_gap_g','new_from_3mm_below_g','new_from_side_g','new_unknown_g']:
            row[k]=None
        if t>=0:
            kid,w0,mm,pk,pool,y0,open0=ref
            both,i,j=np.intersect1d(kid,ids,assume_unique=True,return_indices=True)
            row['cohort_g']=mm[i].sum()
            row['cohort_dy_mm']=np.average(w[j,1]-w0[i],weights=mm[i])
            row['cohort_deep10_g']=mm[i[peak[j]>.10]].sum()
            row['exited_g']=mm.sum()-mm[i[above[j]]].sum()
            new=above&~np.isin(ids,kid,assume_unique=True,kind='sort')
            both,i,j=np.intersect1d(pool,ids[new],assume_unique=True,return_indices=True)
            gained=m[new][j]
            row.update(new_g=g(new),new_from_below_g=gained[y0[i]<0].sum(),new_over_gap_g=gained[open0[i]&(y0[i]<0)].sum(),new_from_3mm_below_g=gained[y0[i]<-3].sum(),new_from_side_g=gained[y0[i]>=0].sum(),new_unknown_g=g(new)-gained.sum())
            assert abs(total-mm.sum()-row['new_g']+row['exited_g'])<1e-6
        data.append(row)
    return data

if __name__=='__main__':
    dest=[]
    for fn in sorted((here/'Runs').glob('*.csv')):
        rows=detail(fn)
        dest+=rows
        print(fn.stem)
        for row in rows:
            if round(row['ms']) in (-100,-50,0,17,33,50,100,400) or (0<row['ms']<51 and fn.stem.endswith('-6')):
                print('%4d'%round(row['ms']),*(f"{(row[k] or 0):.2f}" for k in ('shown_g','aligned_g','deck_band_g','p95_mm','mean_depth_pct','deep10_g','deep25_g','new_g','new_from_below_g','new_over_gap_g','new_from_3mm_below_g','cohort_dy_mm')))
    save(here/'contacts.csv',dest)
