"""Validate paired pulse counts and compare sensitivity to minimum motion."""
from argparse import ArgumentParser
from pathlib import Path
import csv
from math import log1p
from xml.etree import ElementTree
from html import escape
from TransmissionBands import LABELS, THRESHOLDS_UM, BASE, read


def check(folder):
    reference=read(folder/'Transmission.csv')
    with (folder/'Bidirectional.csv').open(newline='') as stream:
        records=list(csv.DictReader(stream))
    result={(r['model'],int(r['slats']),int(r['threshold_um'])):r for r in records}
    if len(records)!=len(result) or len(result)!=len(reference)*len(THRESHOLDS_UM):
        raise ValueError('Wrong number of threshold rows')
    for (slats,model),ref in reference.items():
        n=int(ref['ids'])
        last=(n,n,n)
        for threshold in THRESHOLDS_UM:
            r=result[model,slats,threshold]
            if (float(r['seconds'])!=.1 or int(r['ids'])!=n or r['id_sha256']!=ref['id_sha256']):
                raise ValueError('Condition or grain IDs differ from the main experiment')
            counts=tuple(int(r[k]) for k in ('positive','negative','both'))
            pos,neg,both=counts
            if any(c<0 or c>limit for c,limit in zip(counts,last)):
                raise ValueError('Counts must decrease or stay constant as the threshold rises')
            if not max(0,pos+neg-n)<=both<=min(pos,neg) or abs(float(r['fraction'])-both/n)>1e-10:
                raise ValueError('Inconsistent positive and negative control comparisons')
            if threshold==50 and both!=round(n*float(ref['bidirectional_fraction'])):
                raise ValueError('Standard count differs from the pulse summary')
            last=counts
    return {k:int(row['both']) for k,row in result.items()},n


def render(counts,n):
    dark='#162E3D';muted='#455E6A';accent='#00716A'
    out=['<svg xmlns="http://www.w3.org/2000/svg" width="1150" height="862" viewBox="0 0 1150 862" '
         'font-family="Arial,Helvetica,sans-serif" role="img" aria-labelledby="title desc">',
         '<title id="title">Two-direction response at different displacement thresholds</title>',
         '<desc id="desc">Counts of the same interior grain IDs passing both mirrored pulse tests '
         'at 100 ms. The outlined column marks the main 50 micrometre test.</desc>']
    def box(x,y,w,h,c,style=''):
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{c}" {style}/>')
    def text(x,y,value,size=18,color=dark,bold=False,anchor='start'):
        out.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{700 if bold else 400}" '
                   f'text-anchor="{anchor}">{escape(str(value))}</text>')
    box(0,0,1150,862,'#F8FAFA')
    box(0,0,1150,8,accent)
    text(30,54,'How many grains follow both pulses?',34,dark,True)
    text(30,92,f'Counts among the same {n:,} grains at 100 ms    /    Minimum displacement relative to a stationary hold',20,muted)
    scale=max(1,log1p(max(counts.values())))
    for idx,slats in enumerate((12,21)):
        start=143+309*idx
        text(30,start,f'{slats} slats',23,dark,True)
        text(30,start+23,f'{109/(slats+1)-3:.2f} mm opening',16,muted)
        for i,(model,(label,color)) in enumerate(LABELS.items()):
            y=start+55+46*i
            text(30,y+6,label,20,color,True)
            for j,threshold in enumerate(THRESHOLDS_UM):
                x=226+j*129
                if i==0:
                    text(x+62,start+6,f'{threshold} µm',19,dark,threshold==50,'middle')
                value=counts[model,slats,threshold]
                t=log1p(value)/scale
                fill=('#F0F3F4' if not value else '#D4EBEA' if t<.25 else
                      '#9DD6D2' if t<.5 else '#4BAAA3' if t<.70 else '#006962')
                box(x,y-20,124,41,fill)
                text(x+62,y+7,f'{value:,}',20,'white' if t>=.70 else dark,True,'middle')
        j=THRESHOLDS_UM.index(50)
        box(224+j*129,start+28,128,238,'none','stroke="#243843" stroke-width="2.5"')
    box(30,743,1085,2,'#D5E0E2')
    text(30,781,'The outlined column is the 50 µm test. Darker cells indicate larger counts on a common logarithmic scale.',18,muted)
    text(30,821,'Both displacements must exceed the threshold in their own drive direction. Each ID can contribute at most once.',18,muted)
    svg='\n'.join(out+['</svg>',''])
    ElementTree.fromstring(svg)
    return svg


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('directory',nargs='?',type=Path,default=BASE)
    args=parser.parse_args()
    values,n=check(args.directory)
    (args.directory/'Sensitivity.svg').write_text(render(values,n),encoding='utf8')
    print('Verified',len(values),'two-direction tests on',n,'common IDs')
