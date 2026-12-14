"""Collect portable replacement checkpoints, scores and benchmark records."""
import argparse
import csv
import json
from pathlib import Path


def save_json(source, target):
    target.parent.mkdir(parents=True,exist_ok=True)
    content = source.read_text(encoding='utf8')
    value = json.loads(content)
    target.write_text(content,encoding='utf8',newline='\n')
    return value


def package(work, out):
    for f in ('latency.json','edge-share.json'):
        save_json(work/f,out/'Pruned'/f)
    timing = json.loads((work/'latency.json').read_text())
    rows = []
    for d in (2,3):
        save_json(work/'Pruned'/f'train{d}.json',out/'Pruned'/f'train{d}.json')
        item = timing[d-2]
        for k in ('Width12','Width8','Width4','Sweep'):
            name = k if k=='Sweep' else f'Pruned/{k}'
            rel = Path(name)/f'D{d}'
            folder = out/rel
            cell = save_json(work/rel/'edge.json',folder/'edge.json')
            info = save_json(work/'Replayed'/k/f'D{d}'/'run.json',folder/'run.json')
            assert info['dim']==d and info['variant']==name and info['packed']
            assert info['gru_modules']==0 and info['examm_calls']==info['forecasts']
            stats = item['details'][name]
            assert len(cell['maps']['b'])==stats['inputs']
            if k=='Sweep':
                log = save_json(work/rel/'sweep.json',folder/'sweep.json')
                masks = (work/rel/'masks.csv').read_text(encoding='utf8')
                ids = {int(r['mask_integer']) for r in csv.DictReader(masks.splitlines())}
                assert len(ids)==log['examined']==2048 and log['winner'] in ids
                assert all(all((i>>b)&1 for b in log['protected']) for i in ids)
                (folder/'masks.csv').write_text(masks,encoding='utf8',newline='\n')
            rows.append(dict(dim=d,variant=name,**stats,steps=info['forecasts'],pos_rmse=info['future_rmse'],
                             cell_ms=item['median_ms'][name],gru_ms=item['median_ms']['GRU']))
    with (out/'Pruned'/'results.csv').open('w',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('out',type=Path)
    args = p.parse_args()
    package(args.work,args.out)
