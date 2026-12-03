# upcheck.py RESULT_JSON INGEST_DIR : per-request table (arrival, status, profile time window, samples) + totals.
import sys, os, json, glob; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pprofdec import decode_push
res = json.load(open(sys.argv[1])); rows = []; acc = 0; allsamples = 0; windows = []
for p in sorted(glob.glob(os.path.join(sys.argv[2], '*.bin'))):
    meta = json.load(open(p[:-4] + '.meta'))
    for s in decode_push(open(p, 'rb').read()):
        if s['labels'].get('run') != res['run']: continue
        for pr in s['profiles']:
            per = pr['period'] or 1
            n = sum(sm['val'][0] for sm in pr['samples'] if sm['stack'] and sm['stack'][-1][1].startswith('worker_spin')) / per
            t0 = (pr['time_nanos'] or 0) / 1e9; d = (pr['duration_nanos'] or 0) / 1e9
            rows.append((meta['t'], meta['code'], t0, d, n, len(pr['samples'])))
            allsamples += n
            if meta['code'] == 200: acc += n
            windows.append((t0, d, meta['code']))
if rows:
    base = min(r[0] for r in rows)
    for r in rows:
        print(f"  arrive +{r[0]-base:6.2f}s status {r[1]}  window start +{r[2]-base:7.2f}s dur {r[3]:5.2f}s  spin samples {r[4]:5.0f}  pprof samples {r[5]}")
exp = res['cpu'] * res['rate']
print(f"{res['run']}: requests {len(rows)}, expected ~{exp:.0f} spin samples; in accepted (200) uploads {acc:.0f} ({100*acc/max(exp,1):.1f}%); in all requests {allsamples:.0f}")
