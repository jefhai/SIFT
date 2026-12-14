"""CPU EXAMM proposal loop with an external compare-before-insert callback."""
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess

def names(rank=8):
    if rank not in (8, 16):
        raise ValueError("Expected rank 8 or 16")
    return [f"x{i:02}" for i in range(12 + rank)] + [f"y{i:02}" for i in range(rank)]


NAMES = names()


def search(exe, fixtures, out, score, seed=15001, budget=24, iterations=2, rank=8):
    """Return the selected graph. score(graph) must return a loss in [0, 1000)."""
    fields = names(rank)
    width = 12 + rank
    if budget < 16 or iterations < 1:
        raise ValueError("At least 16 proposals and one BPTT iteration are required.")
    exe = Path(exe).resolve(strict=True)
    fixtures = Path(fixtures).resolve(strict=True)
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    inputs = {}
    for name in ("train.bin", "valid.bin", "valid.mask", "schema.csv"):
        path = out / name
        shutil.copyfile(fixtures / name, path)
        inputs[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    folder = out / "Run"
    flags = ["--number_threads", "1", "--training_filenames", "schema.csv",
             "--validation_filenames", "schema.csv", "--time_offset", "0", "--normalize", "none",
             "--input_parameter_names", *fields[:width], "--output_parameter_names", *fields[width:],
             "--number_islands", "2", "--island_size", "6", "--sift_budget", str(budget),
             "--max_genomes", str(budget*2+128), "--genome_size_log", "0",
             "--max_wallclock_seconds", "3600", "--bp_iterations", str(iterations),
             "--num_mutations", "3", "--min_recurrent_depth", "1", "--max_recurrent_depth", "1",
             "--possible_node_types", "simple", "--std_message_level", "ERROR",
             "--file_message_level", "NONE", "--output_directory", folder.name]
    with (out/"host.log").open("w", encoding="utf8") as log:
        proc = subprocess.Popen([exe, *flags], cwd=out,
                                env={**os.environ, "SIFT_SEARCH_SEED": str(seed)},
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log,
                                encoding="utf8", errors="replace", bufsize=1)
        replies = {}
        try:
            for line in proc.stdout:
                log.write(line)
                log.flush()
                if not line.startswith("SIFT_SCORE "):
                    continue
                idx = int(line.split()[1])
                graph = json.loads((folder / "proposals" / str(idx) / "winner.json").read_text())
                if (graph["inputs"], graph["outputs"]) != (width, rank):
                    raise ValueError("Host and requested rank do not match")
                if graph["id"] != idx or idx in replies or not 1 <= len(graph["state"]) <= 3:
                    raise ValueError(f"Invalid proposal {idx}")
                value = float(score(graph))
                if not math.isfinite(value) or not 0 <= value < 1000:
                    raise ValueError(f"Invalid score for proposal {idx}: {value}")
                replies[idx] = value
                proc.stdin.write(f"{idx} {value:.17g}\n")
                proc.stdin.flush()
            if proc.wait() != 0:
                raise RuntimeError(f"EXACT host failed. See {out/'host.log'}")
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.wait()
            proc.stdin.close()
            proc.stdout.close()
    winner = json.loads((folder / "winner.json").read_text())
    with (folder / "candidates.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    fit = {int(r["id"]): float(r["selection"]) for r in rows if float(r["selection"]) < 1000}
    if len(rows) != budget or set(fit) != set(replies) or any(
            not math.isclose(fit[i], value, rel_tol=1e-12) for i, value in replies.items()):
        raise RuntimeError("Candidate log disagrees with external fitness")
    if not replies or replies[winner["id"]] != min(replies.values()):
        raise RuntimeError("Winner does not minimize external fitness")
    audit = dict(seed=seed, iterations=iterations, proposals=budget, scored=len(fit),
                 distinct_eligible=len({r["graph"] for r in rows if int(r["id"]) in fit}),
                 accepted=sum(int(r["accepted"]) for r in rows if int(r["id"]) in fit),
                 winner=winner["id"], loss=replies[winner["id"]], inputs=inputs)
    (out / "audit.json").write_text(json.dumps(audit, indent=2)+"\n", encoding="utf8")
    return winner
