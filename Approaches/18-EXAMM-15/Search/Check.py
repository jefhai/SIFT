"""Control test. Opposing synthetic scores must select opposite IDs."""
import argparse
import json
from pathlib import Path
import sys
import numpy as np
from Host import search

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "13-EXAMM-10/Evolution"))
from Train import verify

if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("exe", "fixtures", "out"):
        cli.add_argument(name, type=Path)
    args = cli.parse_args()
    valid = np.fromfile(args.fixtures / "valid.bin", "<f4").reshape(-1, 32, 28)
    # Earlier IDs win in the first control. The reverse is true in the second.
    for mode in ("first", "last"):
        ids = []
        def control(graph):
            ids.append(graph["id"])
            return graph["id"] if mode == "first" else 1. / (1 + graph["id"])
        folder = args.out / mode
        winner = search(args.exe, args.fixtures, folder, control)
        expected = min(ids) if mode == "first" else max(ids)
        assert len(set(ids)) > 1 and winner["id"] == expected
        report = verify(folder / "Run", valid)
        assert winner == json.loads((folder / "Run" / "proposals" / str(expected) / "winner.json").read_text())
        print(mode, "scored", len(ids), "winner", expected, "max parity error", report["parity_max_abs"])
