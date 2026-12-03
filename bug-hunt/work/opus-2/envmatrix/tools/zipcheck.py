# zipcheck.py RESULT_JSON INGEST_DIR : zip-imported zspin stack must match the captured stack (non-leaf exact, leaf within loop);
# prints the full observed profile (all stacks) for inspection of frozen-module frames.
import sys, os, json, collections; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pprofdec import load_dir
res = json.load(open(sys.argv[1])); agg = collections.Counter()
for s in load_dir(sys.argv[2]):
    if s['labels'].get('run') != res['run']: continue
    for p in s['profiles']:
        for sm in p['samples']: agg[tuple(sm['stack'])] += sm['val'][0] // (p['period'] or 1)
exp = [tuple(x) for x in res['expected']]
def ok(st):
    if len(st) != len(exp): return False
    for i, (o, e) in enumerate(zip(st, exp)):
        if o[0] != e[0] or o[1] != e[1]: return False
        if i < len(exp) - 1 and o[2] != e[2]: return False
        if i == len(exp) - 1 and not (e[2] + 1 <= o[2] <= e[2] + 3): return False
    return True
z = sum(v for st, v in agg.items() if st and st[-1][1] == 'zspin'); zg = sum(v for st, v in agg.items() if st and st[-1][1] == 'zspin' and ok(st))
print(f"{res['run']}: zspin samples {z} (expected ~{res['cpu']*100:.0f}), matching captured stack {zg}; frozen_work cpu {res['cpu2']:.2f}s (~{res['cpu2']*100:.0f})")
print("  expected zspin stack:", ' ; '.join(f"{n}@{f}:{l}" for f, n, l in exp))
for st, v in agg.most_common(8):
    print(f"  {v:4d}  " + ' ; '.join(f"{n}@{f}:{l}" for f, n, l in st[-4:]))
