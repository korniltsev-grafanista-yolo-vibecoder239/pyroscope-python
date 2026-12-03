#!/usr/bin/env python3
"""analyze.py RESULT.json UPLOAD_DIR  -> compares profiled weight per workload kind vs measured CPU time."""
import json, sys, os, glob, collections
sys.path.insert(0, os.path.dirname(__file__))
from decode import parse_push
res = json.load(open(sys.argv[1])); d = sys.argv[2]
files = sorted(glob.glob(os.path.join(d, "*.bin")))
cat = collections.Counter(); stacks = collections.Counter(); nup = 0; empty = 0; periods = set(); types = set()
uploads = []
for f in files:
    meta = json.load(open(f[:-4] + ".json"))
    for labels, profs in parse_push(open(f, "rb").read()):
        for p in profs:
            nup += 1
            if p is None: empty += 1; uploads.append((f, 0, 0, 0)); continue
            periods.add(p["period"]); types.update(p["types"])
            tot = 0
            for frames, vals, _ in p["stacks"]:
                v = vals[0]; tot += v; key = ";".join(frames); stacks[key] += v
                s = key
                if "[dropped" in s: c = s.split("@")[0]
                elif "burn_py_leaf" in s: c = "py"
                elif "burn_raw_leaf" in s: c = "raw"
                elif "burn_native_leaf" in s: c = "native"
                elif "leaf_a" in s: c = "a"
                elif "leaf_b" in s: c = "b"
                elif "masked_leaf" in s: c = "masked"
                elif "free_leaf" in s: c = "free"
                elif "churn_leaf" in s: c = "churn"
                elif "handle_leaf" in s: c = "handle"
                elif "burn_deephash" in s: c = "deephash"
                elif "burn_hash" in s: c = "hash"
                elif "burn_zlib" in s: c = "zlib"
                elif "idle_sleep" in s: c = "sleep"
                elif "idle_lock" in s: c = "lock"
                else: c = "other"
                cat[c] += v
            uploads.append((os.path.basename(f), p["time"], p["dur"], tot))
print(f"uploads={nup} empty={empty} periods={periods} types={types}")
for u in uploads: print("  upload", u)
exp = dict(res["per_kind_cpu"])
if res["main"] in ("py", "hash", "sleep") and res["main"] != "churn": exp[res["main"]] = exp.get(res["main"], 0) + res["main_cpu"]
print(f"process_cpu={res['process_cpu']:.3f}s wall={res['wall']:.3f}s rate={res['rate']} timer={res['timer']} impl={res['impl']}")
allk = set(cat) | set(exp)
for k in sorted(allk):
    got = cat.get(k, 0) / 1e9; e = exp.get(k)
    ratio = f"{got/e:.3f}" if e else "-"
    print(f"  {k:28s} profiled={got:9.3f}s measured_cpu={e if e is None else round(e,3)} ratio={ratio}")
print(f"  total profiled={sum(cat.values())/1e9:.3f}s")
if os.environ.get("STACKS"):
    for k, v in stacks.most_common(int(os.environ["STACKS"])): print(f"   {v/1e9:8.3f}s {k}")
meas = sum(v for k, v in exp.items())
work = sum(v for k, v in cat.items() if not k.startswith("[dropped") and k != "other") / 1e9
drops = sum(v for k, v in cat.items() if k.startswith("[dropped")) / 1e9
print(f"  ACCOUNTING measured_worker_cpu={meas:.3f}s profiled_worker={work:.3f}s drop_markers={drops:.3f}s unaccounted(silent)={meas - work - drops:.3f}s ({(meas - work - drops) / meas * 100 if meas else 0:.1f}%)")
