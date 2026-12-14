"""Compile a synchronous candidate-scoring host against SIFT's EXACT libraries."""
import argparse
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ORIGINAL = HERE.parents[1] / "13-EXAMM-10/Evolution"


def build(compiler, fitbuild, out, rank=8):
    if rank not in (8, 16):
        raise ValueError("Expected rank 8 or 16")
    out = Path(out).resolve()
    if out == ORIGINAL.resolve():
        raise ValueError("Choose a separate build directory")
    out.mkdir(parents=True, exist_ok=True)
    fitbuild = Path(fitbuild).resolve()
    source = (ORIGINAL / "Search.cpp").read_text(encoding="utf-8")
    # Host.cpp includes the adjacent Graph.h. Always regenerate it, even when
    # rebuilding the default rank in a previously wide output directory.
    graph = (ORIGINAL / "Graph.h").read_text(encoding="utf-8")
    shape = "constexpr int I=20,O=8,L=32;"
    if graph.count(shape) != 1:
        raise ValueError("Unexpected V10 Graph.h dimensions")
    graph = graph.replace(shape, f"constexpr int I={12 + rank},O={rank},L=32;")
    (out / "Graph.h").write_text(graph, encoding="utf-8")

    def change(old, new):
        nonlocal source
        if source.count(old) != 1:
            raise ValueError("Unexpected V10 source: " + old)
        source = source.replace(old, new)

    change('words<=4&&net.feedback', 'words<=3&&net.maxLag==1&&net.feedback')
    change('max(0,words-4)', 'max(0,words-3)')
    change('Use Train.py', 'Use Host.py')
    change('EXAMM-10 search', 'EXAMM-15 search')
    change('g->selection_score=score;', r'''
        // The EXACT optimizer still fits the auxiliary sequences with BPTT.
        // The callback owns the entire selection score for eligible candidates.
        // A failed callback aborts before insert_genome.
        if(eligible){
            const int id=g->get_generation_id();
            Path folder=out/"proposals"/to_string(id);
            require(filesystem::create_directories(folder),"Duplicate proposal id");
            exportGraph(folder,net,id,mse,reset);
            cout<<"SIFT_SCORE "<<id<<endl;
            int reply=-1;
            require(bool(cin>>reply>>score)&&reply==id,"Missing or mismatched response");
            require(isfinite(score)&&score>=0&&score<1000,"Invalid external score");
        }
        g->selection_score=score;''')
    change('if(i%20==0)log.flush();', 'log.flush();')
    host = out / "Host.cpp"
    host.write_text(source, encoding="utf-8")
    pilot = HERE.parents[2] / "Research/EXAMM-pilot/WindowsCompat.h"
    libs = ["examm/libexamm_strategy.a", "time_series/libexact_time_series.a",
            "common/libexact_common.a", "weights/libexact_weights.a", "rnn/libexamm_nn.a"]
    subprocess.run([compiler, "-std=gnu++20", "-O3", "-DNDEBUG", "-static", "-include",
                    pilot, "-I", fitbuild/"derived", "-I", ORIGINAL, host, "-Wl,--threads=1",
                    "-Wl,--start-group", *(fitbuild/"libs"/lib for lib in libs), "-Wl,--end-group",
                    "-lpthread", "-o", out/"Host.exe"], check=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("compiler")
    cli.add_argument("fitbuild", type=Path)
    cli.add_argument("out", type=Path)
    cli.add_argument("--rank", type=int, choices=(8, 16), default=8)
    build(**vars(cli.parse_args()))
