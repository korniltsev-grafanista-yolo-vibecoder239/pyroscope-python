# check.py RESULT_JSON INGEST_DIR : compare decoded signal/pyspy profile with the workload's known stacks.
# Prints full observed profile for the run and PASS/FAIL lines. Exit 1 on FAIL.
import json, sys, os, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pprofdec import load_dir

res = json.load(open(sys.argv[1])); d = sys.argv[2]
TOL = float(os.environ.get("TOL", "0.25"))   # relative tolerance on sample counts
SHARE = float(os.environ.get("SHARE", "0.90"))  # expected stack share of the thread's weight
run = res['run']; rate = res['rate']
series = [s for s in load_dir(d) if s['labels'].get('run') == run]
fails = []
if not series:
    print("FAIL: no upload with run label", run); sys.exit(1)
agg = collections.Counter(); stypes = set(); nsamples = 0
for s in series:
    for p in s['profiles']:
        stypes.add((tuple(map(tuple, p['sample_type'])), p['period'], p['period_type']))
        for smp in p['samples']:
            nsamples += 1
            agg[(tuple(sorted((k, str(v)) for k, v in smp['labels'].items())), tuple(smp['stack']))] += smp['val'][0]
print("series labels:", sorted({tuple(sorted(s['labels'].items())) for s in series}))
print("sample types:", stypes)
total = sum(agg.values())
print(f"observed profile ({nsamples} pprof samples, total value {total}):")
for (lb, st), v in agg.most_common():
    print(f"  {v:8d} {dict(lb)}")
    for fr in st: print("        ", fr)

def matches(stack, exp):
    # exp: root->leaf incl. the spin frame (line = capture line). Non-leaf frames exact, leaf same file/func,
    # leaf line inside the loop (capture line +1 .. +4).
    if len(stack) != len(exp): return False
    for i, (o, e) in enumerate(zip(stack, exp)):
        if o[0] != e[0] or o[1] != e[1]: return False
        if i < len(exp) - 1 and o[2] != e[2]: return False
        if i == len(exp) - 1 and not (e[2] + 1 <= o[2] <= e[2] + 4): return False
    return True

# value unit: pyspy/signal profiles report sample counts ("samples"/"count") unless cpu nanoseconds
unit_ns = any('nanoseconds' in str(x) for x in stypes)
per_sample = (1e9 / rate) if unit_ns else 1
for key, tname in (("main", "MainThread"), ("worker", "worker-thread")):
    exp = [tuple(x) for x in res['expected'][key]]
    cpu = res['cpu'][key]
    want = cpu * rate
    leaf = exp[-1][1]
    mine = {k: v for k, v in agg.items() if any(fr[1] == leaf for fr in k[1]) or dict(k[0]).get('thread_name') == tname}
    got_total = sum(mine.values()) / per_sample
    got_exp = sum(v for k, v in mine.items() if matches(k[1], exp)) / per_sample
    print(f"[{key}] thread_name={tname} cpu={cpu:.3f}s expected~{want:.0f} samples; thread total {got_total:.0f}, expected-stack {got_exp:.0f}")
    if not mine:
        fails.append(f"{key}: no samples for {key}")
        continue
    if abs(got_total - want) > TOL * want:
        fails.append(f"{key}: thread total {got_total:.0f} vs expected {want:.0f} (tol {TOL:.0%})")
    if got_exp < SHARE * got_total:
        fails.append(f"{key}: expected stack share {got_exp/got_total:.2%} < {SHARE:.0%}")
    tids = {dict(k[0]).get('thread_id') for k in mine}
    print(f"   thread_id labels: {tids}; native_id {res['cpu'].get(key+'_native_id')}")
other = {k: v for k, v in agg.items() if not any(fr[1] in ('spin_main', 'spin_worker') for fr in k[1])}
if other:
    print("samples outside the spin stacks:", sum(other.values()) / per_sample)
for f in fails: print("FAIL:", f)
if not fails: print("PASS")
sys.exit(1 if fails else 0)
