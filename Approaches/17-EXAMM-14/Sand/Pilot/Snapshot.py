"""Read the paused archive once. Store only the selected parents and trend statistics."""
from pathlib import Path
import argparse
import json
import statistics
import numpy as np


def snapshot(run,dest):
    state = json.loads((run/'Latest.json').read_text())
    out = dict(rollouts=state['done'], seconds=state['elapsed'], models={})
    for d in (2,3):
        track = state['models'][str(d)]
        best = track['best']
        hist = [r for r in state['history'] if r['d']==d]
        weights = np.fromfile(run/f'D{d}.weights',dtype='<f4').reshape(-1,285)
        assert len(hist)==len(weights)==track['gen']+1
        assert best['score']==min(r['score'] for r in hist)
        np.testing.assert_array_equal(weights[best['gen']],np.asarray(best['genome'],dtype='<f4'))
        windows = []
        for start in range(0,len(hist),25):
            rows = hist[start:start+25]
            windows.append(dict(first=start,last=rows[-1]['gen'],
                                median_rmse=statistics.median(r['rmse'] for r in rows),
                                best_rmse=min(r['rmse'] for r in rows),
                                selected=[r['gen'] for r in rows if r['selected']]))
        out['models'][d]=dict(generation=track['gen'],start=hist[0],windows=windows,best=best)
    with dest.open('x',encoding='utf8',newline='\n') as f:
        json.dump(out,f,indent=2,allow_nan=False)
        f.write('\n')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('run',type=Path)
    cli.add_argument('dest',type=Path)
    snapshot(**vars(cli.parse_args()))
