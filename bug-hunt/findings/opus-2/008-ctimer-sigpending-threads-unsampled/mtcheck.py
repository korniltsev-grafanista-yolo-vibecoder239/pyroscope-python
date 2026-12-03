# mtcheck.py RESULT_JSON INGEST_DIR: total worker_spin weight vs sum(thread cpu)*rate; lists [dropped:*] frames.
import sys, os, json, collections; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pprofdec import load_dir
res = json.load(open(sys.argv[1])); per_thread = collections.Counter(); spin = 0; other = collections.Counter(); uploads = 0
for s in load_dir(sys.argv[2]):
    if s['labels'].get('run') != res['run']: continue
    uploads += 1
    for p in s['profiles']:
        per = p['period'] or 1
        for smp in p['samples']:
            v = smp['val'][0] / per
            if smp['stack'] and smp['stack'][-1][1].startswith('worker_spin'):
                spin += v; per_thread[smp['stack'][-1][1]] += v
            else: other[' ; '.join(n for _, n, _ in smp['stack'][-3:])] += v
exp = res['cpu'] * res['rate']
print(f"{res['run']}: uploads {uploads}, threads {res['n']}, cpu {res['cpu']:.2f}s, expected ~{exp:.0f} samples, worker_spin samples {spin:.0f} ({100*spin/max(exp,1):.1f}%)")
for k, v in other.most_common(5): print(f"   other {v:.0f}  {k}")
pc = res.get('percpu', {})
if pc:
    zero = [i for i in pc if per_thread.get('worker_spin_' + i, 0) == 0]
    zcpu = sum(pc[i] for i in zero)
    print(f"   threads with 0 samples: {len(zero)} of {len(pc)}; their measured CPU {zcpu:.2f}s (~{zcpu*res['rate']:.0f} samples expected)")
    have = [i for i in pc if i not in zero]
    hc = sum(pc[i] for i in have); hs = sum(per_thread['worker_spin_' + i] for i in have)
    print(f"   threads with samples: {len(have)}, cpu {hc:.2f}s, samples {hs:.0f} ({100*hs/max(hc*res['rate'],1):.1f}% of their expected)")
