"""Generate a standalone pressure-only capture fork in the scratch folder."""
from pathlib import Path
import sys

here=Path(__file__).resolve().parent
out=Path(sys.argv[1])
out.mkdir(parents=True,exist_ok=True)
src=(here.parent/'Teacher/Capture.cpp').read_text()
def change(a,b):
    global src
    if src.count(a)!=1:raise ValueError('Unexpected teacher revision: '+a[:45])
    src=src.replace(a,b)
change('constexpr int samples=145;', 'constexpr int samples=33;')
start=src.index('constexpr Experiment work[]=')
end=src.index('float metres(',start)
src=src[:start]+"""constexpr Experiment work[]={
    {"101-Compression12-train","train",-72,-55,0,0,2,2,1,0,0,0,0,0,0,0,1},
    {"102-Compression24-train","train",79,60,0,0,2,2,1,0,0,0,0,0,0,0,1},
    {"103-Compression35-train","train",2,-58,0,0,2,2,1,0,0,0,0,0,0,0,1}
};
constexpr float compression[]={.12f,.24f,.35f};
"""+src[end:]
start=src.index('Pose sample(')
end=src.index('string code(',start)
src=src[:start]+"""Pose sample(const Experiment&,int){return {0,.75f,0,0,0,12};}
"""+src[end:]
change('    replace("applyScoop', '    replace("#define Rest 20.0","#define Rest 10000.0");\n    replace("applyScoop')
change('vector<Grain> asleep(N,{0,0,0,36});','vector<Grain> asleep(N,{0,0,0,0});')
change('        if(j<=10 && moved)throw runtime_error("Nonstationary seed");','')
change('        if(&e-work>=first-1)capture(device.Get(),ctx.Get(),root,reinterpret_cast<const Grain*>(data.data()),e);',
       """        vector<Grain> compressed(N);
        memcpy(compressed.data(),data.data(),data.size());
        for(auto& p:compressed)p.y=max(p.r,p.y*(1.f-compression[&e-work]));
        if(&e-work>=first-1)capture(device.Get(),ctx.Get(),root,compressed.data(),e);""")
(out/'Capture.cpp').write_text(src)
