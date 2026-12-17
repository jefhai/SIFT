"""Build two native EXAMM hosts with a domain-specific regression loss."""
import sys, subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parent
SHARED=ROOT.parent/'13-EXAMM-10/Evolution'
COMPAT=ROOT.parents[1]/'Research/EXAMM-pilot/WindowsCompat.h'
work=Path(sys.argv[1]).resolve()
cc=sys.argv[2]
src=work/'engine/derived'
lib=work/'engine/libs'
link=['examm/libexamm_strategy.a','time_series/libexact_time_series.a','common/libexact_common.a','weights/libexact_weights.a','rnn/libexamm_nn.a']
args=[cc,'-std=gnu++20','-O3','-DNDEBUG','-static','-include',COMPAT,'-I',src,'-I',src/'rnn']
# Do not edit the checkout. Compile the upstream RNN translation unit with
# the SIFT loss, before the static library, keeping native BPTT unchanged.
rnn=(src/'rnn/rnn.cxx').read_text()
rnn=rnn[:rnn.index('double RNN::calculate_error_mse(')]+(ROOT/'Loss.inc').read_text()+rnn[rnn.index('double RNN::calculate_error_mae('):]
from rollout import adapt
(work/'rnn.cxx').write_text(adapt(rnn))
subprocess.run([*args,'-c',work/'rnn.cxx','-o',work/'rnn.o'],check=True)
def build(version):
    folder=work/str(version)
    folder.mkdir(exist_ok=True)
    graph=(SHARED/'Graph.h').read_text().replace('I=20,O=8,L=32','I=10,O=4,L=48' if version==16 else 'I=11,O=4,L=16')
    (folder/'Graph.h').write_text(graph)
    base=(SHARED/'Search.cpp').read_text()
    common=base[:base.index('struct Dataset')]+base[base.index('string fingerprint('):base.index('RNN_Genome* initialGraph(')]
    (folder/'Common.hpp').write_text(common.replace('<<8<<','<<L<<'))
    subprocess.run([*args,'-I',folder,ROOT/'Search.cpp',work/'rnn.o','-Wl,--threads=1','-Wl,--start-group',
        *(lib/l for l in link),'-Wl,--end-group','-lpthread','-o',folder/'EXAMM.exe'],check=True)
with ThreadPoolExecutor(2) as pool:list(pool.map(build,[16,17]))
