"""Assemble the small, reviewable artifacts of a completed run."""
import argparse
import csv
import json
from pathlib import Path
def copy_json(src, dst):
    raw = src.read_text(encoding='utf8')
    json.loads(raw)
    dst.write_text(raw, encoding='utf8', newline='\n')


def archive(work, out):
    out.mkdir(parents=True, exist_ok=False)
    copy_json(work/'diagnostic.json', out/'diagnostic.json')
    rows = []
    for d in (2, 3):
        name = f'D{d}'
        copy_json(work/f'Pairs/index-{d}.json', out/f'index-{d}.json')
        for variant, source, validation in [('Distilled','Run','Audit'), ('Motion','Motion','Calibrated'),
                                             ('Full','Wide','Full')]:
            dest = out / variant / name
            dest.mkdir(parents=True)
            run = work/source/name
            copy_json(run/'edge.json', dest/'edge.json')
            if variant == 'Motion':
                copy_json(run/'calibration.json', dest/'calibration.json')
            else:
                copy_json(run/'training.json', dest/'training.json')
                with (run/'Search/Run/candidates.csv').open(newline='') as f:
                    data = list(csv.DictReader(f))
                fields = ['order','id','hidden','depth','lag_edges','state_words','parameters',
                          'graph','selection','accepted','best_id']
                with (dest/'candidates.csv').open('w', newline='') as f:
                    table = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore', lineterminator='\n')
                    table.writeheader()
                    table.writerows(data)
            copy_json(work/validation/f'{name}.json', dest/'metrics.json')
            m = json.loads((dest/'metrics.json').read_text())
            pred = m['forecast']
            rows.append(dict(dim=d, variant=variant, case=pred['case'], steps=pred['steps'],
                             words=m['words']['examm'], coefficients=m['coefficients']['examm'],
                             hidden_rmse=m['teacher_hidden']['rmse'], trace_pos_rmse=pred['trace']['future_rmse'],
                             examm_pos_rmse=pred['examm15']['future_rmse'], reset_pos_rmse=pred['reset']['future_rmse'],
                             gru_ms=m['cpu_cell']['median_ms']['gru'], examm_ms=m['cpu_cell']['median_ms']['examm']))
    with (out/'comparison.csv').open('w', newline='') as f:
        table = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator='\n')
        table.writeheader()
        table.writerows(rows)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('out', type=Path)
    args = p.parse_args()
    archive(args.work, args.out)
