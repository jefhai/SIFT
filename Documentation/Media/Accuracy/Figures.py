"""Draw the archived Graph accuracy panels. Python 3.10+ and NumPy."""
from pathlib import Path
from html import escape
import sys
import numpy as np

here = Path(__file__).resolve().parent
root = here.parents[2] / "Approaches/10-EXAMM-7/Results/Sand"
work = Path(sys.argv[1]) if len(sys.argv)>1 else here
ink, mute, teal, gold, blue = "#123044","#466070","#007565","#B2500E","#365DA2"
out = []
colors = ["#41366C","#385C99","#227FA1","#00877B","#539544","#AA8422","#C65F16","#AB362C"]


def read(path):
    return np.genfromtxt(path, names=True, delimiter=",", encoding="utf8")


def chart(label,name):
    out.clear()
    out.append('<rect width="960" height="500" fill="#FAFCFD"/><rect width="960" height="6" fill="#007565"/>')
    text(30,46,label,27,ink,700)
    text(930,44,"FIGURE "+str(name),16,teal,700,"end")


def text(x,y,t,size=15,color=ink,bold=400,anchor="start"):
    out.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{color}" font-size="{size}" font-weight="{bold}">{escape(t)}</text>')


def line(x,y,x2,y2,c="#D3E1E6",w=1,d=""):
    out.append(f'<path d="M{x} {y}L{x2} {y2}" fill="none" stroke="{c}" stroke-width="{w}" stroke-dasharray="{d or "none"}"/>')


def legend_key(x,y,t,color,dash=False):
    line(x,y-5,x+26,y-5,color,3,"6 3" if dash else "")
    text(x+34,y,t,15,color,700)


def finish(n,label,summary,note):
    out.append('<rect y="420" width="960" height="80" fill="#EAF2F4"/>')
    text(30,451,summary,17,ink,700)
    text(30,478,note,16,mute)
    content="\n".join(out)
    svg=f'''<svg xmlns="http://www.w3.org/2000/svg" width="960" height="500" viewBox="0 0 960 500" role="img" aria-labelledby="title description">
<title id="title">{label}</title><desc id="description">{summary} {note}</desc>
<g font-family="Arial, Helvetica, sans-serif">{content}</g></svg>'''
    (here/f"Figure{n}.svg").write_text(svg,encoding="utf8")


def panel(x,top,yticks,xticks,label,xlabel,log=False):
    x0,x1=xticks[0][0],xticks[-1][0]
    def X(v):
        return x+380*(v-x0)/(x1-x0)
    def Y(v):
        return 352-197*((np.log10(v)+3)/(np.log10(top)+3) if log else v/top)
    text(x-40,112,label,18,ink,700)
    for v in yticks:
        line(x,Y(v),x+380,Y(v))
        text(x-8,Y(v)+5,f"{v:g}",14,mute,400,"end")
    for v,t in xticks:
        if t:
            text(X(v),375,t,14,mute,400,"middle")
    line(x,155,x,352,"#8DA9B3")
    line(x,352,x+380,352,"#8DA9B3")
    text(x+190,399,xlabel,15,mute,400,"middle")
    return X,Y


def path(points,attrs):
    out.append('<path d="M'+' '.join(f"{x:.2f},{y:.2f}" for x,y in points)+'" '+attrs+'/>')


def bands(x,top,ticks,title,dim,error=False,thin=None):
    X,Y=panel(x,top,ticks,[(v,str(v)) for v in (1,75,150,225,300)],title,"Prediction step")
    a=read(root/f"Graph-{dim}/curves.csv")
    if thin is not None:
        assert thin.shape==(int(30 if dim==2 else 100),300) and thin.max()<top
        np.testing.assert_allclose(np.percentile(thin,[25,50,75],axis=0),
           np.stack([a["rmse_"+k] for k in ["q25","median","q75"]]),atol=1e-7)
        xx=X(a["step"])
        for v in thin:
            path(zip(xx,Y(v)),f'fill="none" stroke="#487C89" stroke-opacity="{.28 if dim==2 else .14}" stroke-width="1"')
    if error:
        series=[(a,"rmse",teal,"Long rollout")]
        if dim==2:
            series.append((read(root/"Graph-2-short/curves.csv"),"rmse",gold,"20-step resets"))
    else:
        series=[(a,"ke_sim",teal,"EXAMM - 7"),(a,"ke_ref",gold,"MPM reference")]
    for i,(v,k,c,t) in enumerate(series):
        legend_key(x+170*i,139,t,c,i)
        xx=X(v["step"])
        assert v[k+"_q75"].max()<=top
        path(list(zip(xx,Y(v[k+"_q75"])))+list(zip(xx[::-1],Y(v[k+"_q25"])[::-1])),
             f'fill="{c}" fill-opacity=".19" stroke="none"')
        path(zip(xx,Y(v[k+"_median"])),f'fill="none" stroke="{c}" stroke-width="2.8" stroke-dasharray="{"5 2" if i else "none"}"')


def figure8(raw):
    title="2D Sand · Position and deposit error"
    chart(title,8)
    text(30,74,"EXAMM - 7   ·   30 scenes   ·   300 predictions per scene   ·   Lower is better",17,mute)
    bands(70,.5,[0,.1,.2,.3,.4,.5],"A    Position RMSE by step",2,True,raw["rmse"])
    X,Y=panel(542,2,[.001,.01,.1,1],[(0,""),(1,"Short"),(2,"Long"),(3,"Final"),(4,"Deposit"),(5,"")],
              "B    Error by scene · log scale","One point per test scene",True)
    legend_key(542,139,"Assigned radius 0.0036",blue,True)
    line(542,Y(.0036),922,Y(.0036),blue,2,"6 3")
    a=read(root/"Graph-2/trajectories.csv")
    b=read(root/"Graph-2-short/trajectories.csv")
    rng=np.random.default_rng(7)
    for i,v in enumerate([b["short_avg"],a["roll_avg"],a["final"],a["deposit"]],1):
        assert v.min()>=.001 and v.max()<2
        x=X(i)
        q,m,r=np.percentile(v,[25,50,75])
        c=gold if i==1 else teal
        out.append(f'<rect x="{x-23}" y="{Y(r)}" width="46" height="{Y(q)-Y(r)}" fill="{c}" fill-opacity=".14" stroke="{c}"/>')
        for u in v:
            out.append(f'<circle cx="{x+rng.uniform(-17,17):.2f}" cy="{Y(u):.2f}" r="2.6" fill="{c}" opacity=".65"/>')
        line(x-23,Y(m),x+23,Y(m),ink,2)
    finish(8,title,f'Mean short RMSE was {b["short_avg"].mean():.5f}. Mean long RMSE reached {a["roll_avg"].mean():.5f}, with final RMSE of {a["final"].mean():.5f}.',
           "Thin lines track individual scenes. Bands and boxes span the middle 50%. Deposit error uses box width.")


def figure9(raw):
    title="2D Sand · Kinetic energy"
    chart(title,9)
    text(30,74,"EXAMM - 7   ·   30 scenes   ·   Each energy curve is divided by that scene’s peak reference energy.",17,mute)
    bands(70,1.2,[0,.3,.6,.9,1.2],"A    Median energy and middle 50%",2)
    X,Y=panel(542,1.6,[0,.4,.8,1.2,1.6],[(v,str(v)) for v in (0,.25,.5,.75,1)],
              "B    Predicted energy vs. reference","Normalized MPM reference energy")
    text(542,139,"Step 1",14,mute)
    for i,c in enumerate(colors):
        line(598+i*32,134,630+i*32,134,c,9)
    text(922,139,"Step 300",14,mute,400,"end")
    a,b=raw["ke_sim"],raw["ke_ref"]
    assert a.max()<=1.6 and b.max()<=1
    for indices,c in zip(np.array_split(np.arange(300),len(colors)),colors):
        points=zip(X(b[:,indices].flatten()),Y(a[:,indices].flatten()))
        dots="".join(f"M{x:.2f} {y:.2f}h.01" for x,y in points)
        out.append(f'<path d="{dots}" stroke="{c}" stroke-width="3" stroke-linecap="round" stroke-opacity=".65" fill="none"/>')
    line(X(0),Y(0),X(1),Y(1),ink,2,"6 4")
    finish(9,title,f'At step 300 the model retained a median {100*np.median(a[:,-1]):.1f}% of peak reference energy. The reference retained {100*np.median(b[:,-1]):.2f}%.',
           "Each of the 9,000 points pairs one scene and step. Points above the dashed line indicate excess energy.")


def figure12():
    title="3D Sand · Position error and kinetic energy"
    chart(title,12)
    text(30,74,"EXAMM - 7   ·   100 scenes   ·   300 predictions per scene   ·   Lines show medians and bands show quartiles.",17,mute)
    series=here.parent/"Scaling/Graph-3-rmse.csv"
    individual=np.loadtxt(series,skiprows=1,delimiter=",")[-300:,1:].T if series.exists() else np.load(work/"3.npz")["rmse"]
    top=np.ceil(individual.max()*10)/10
    bands(70,top,np.linspace(0,top,6),"A    Position RMSE by step",3,True,individual)
    bands(542,3,[0,.6,1.2,1.8,2.4,3],"B    Normalized kinetic energy",3)
    a=read(root/"Graph-3/trajectories.csv")
    finish(12,title,f'The median predicted peak was {np.median(a["ke_peak_ratio"]):.3f} times the MPM peak. Mean final position RMSE was {a["final"].mean():.5f}.',
           "Thin lines trace all 100 scenes. Each energy curve uses its scene’s peak MPM energy as the denominator.")


series2=here/"Graph-2-series.csv"
if (work/"2.npz").is_file():
    a=np.load(work/"2.npz")
    b=np.load(work/"2-short.npz")
    cols=[np.repeat(np.arange(1,31),300),np.tile(np.arange(1,301),30)]
    cols.extend(x.ravel() for x in [a["rmse"], b["rmse"], a["ke_sim"], a["ke_ref"]])
    np.savetxt(series2,np.column_stack(cols),delimiter=",",fmt=["%d","%d"]+["%.10g"]*4,
               header="scene,step,rmse,short,ke_sim,ke_ref",comments="")
t=read(series2)
assert np.array_equal(t["scene"],np.repeat(np.arange(1,31),300))
assert np.array_equal(t["step"],np.tile(np.arange(1,301),30))
raw={k:t[k].reshape(30,300) for k in ["rmse","short","ke_sim","ke_ref"]}
for key in raw:
    folder="Graph-2-short" if key=="short" else "Graph-2"
    col="rmse" if key=="short" else key
    v=read(root/f"{folder}/curves.csv")
    for qt,p in [("q25",25),("median",50),("q75",75)]:
        np.testing.assert_allclose(np.percentile(raw[key],p,axis=0),v[col+"_"+qt],atol=1e-8)
figure8(raw)
figure9(raw)
figure12()
