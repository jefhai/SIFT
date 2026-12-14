"""Rebuild the V10 host with the transport objective, leaving its sources intact."""
import argparse,subprocess
from pathlib import Path
root=Path(__file__).resolve().parent
old=root.parents[1]/'13-EXAMM-10/Evolution'
p=argparse.ArgumentParser()
p.add_argument('compiler')
p.add_argument('fitbuild',type=Path)
p.add_argument('out',type=Path)
args=p.parse_args()
build=args.fitbuild.resolve()
out=args.out.resolve()
out.mkdir(parents=True,exist_ok=True)
s=(old/'Search.cpp').read_text()
def swap(src,repl):
    global s
    assert s.count(src)==1,src
    s=s.replace(src,repl)
swap('int main(', '#include "Score.h"\nint main(')
swap('Dataset train("train.bin"),valid("valid.bin");','Dataset train("train.bin"),valid("valid.bin");\n    MotionScore transport(valid.samples.size()*L);')
swap('graph,selection,accepted','graph,vector_mm,carry_mm,drift_mm,selection,accepted')
swap('double score=response*','auto m=transport.measure(net);\n        response=.18*response+m.error+.75*m.carry+.04*m.drift;\n        double score=response*')
swap("<<score<<','<<accepted","<<m.error<<','<<m.carry<<','<<m.drift<<','<<score<<','<<accepted")
(out/'Search.cpp').write_text(s)
pilot=root.parents[2]/'Research/EXAMM-pilot/WindowsCompat.h'
libs=['examm/libexamm_strategy.a','time_series/libexact_time_series.a','common/libexact_common.a',
      'weights/libexact_weights.a','rnn/libexamm_nn.a']
subprocess.run([args.compiler,'-std=gnu++20','-O3','-DNDEBUG','-static','-include',pilot,'-I',build/'derived',
                '-I',old,'-I',root,out/'Search.cpp','-Wl,--threads=1','-Wl,--start-group',
                *(build/'libs'/q for q in libs),'-Wl,--end-group','-lpthread','-o',out/'Transport.exe'],check=True)
