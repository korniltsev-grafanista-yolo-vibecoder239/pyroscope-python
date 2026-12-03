import sys, os, json, collections
sys.path.insert(0, os.path.expanduser("~/signal-bug-hunt/artifacts/harness-weights"))
import decode
d = sys.argv[1]; res = json.load(open(os.path.join(d, "result.json"))); res.pop("_process")
unarmed = set(json.load(open(os.path.join(d, "result.json.unarmed"))))
c = collections.Counter(); ex = {}
for fn, labels, p in decode.load(os.path.join(d, "uploads")):
    for frames, vals, lab in p["samples"]:
        w = [f[0] for f in frames if f[0] in res]
        k = w[0] if w else ";".join(f[0] for f in frames)
        c[k] += vals[0]
        if w and w[0] not in ex: ex[w[0]] = ";".join(f[0] for f in frames)
def agg(names):
    cpu = sum(res[n]["cpu_ns"] for n in names); prof = sum(c.get(n, 0) for n in names)
    return len(names), cpu / 1e9, prof / 1e9
armed = [n for n in res if n not in unarmed]
print("armed   workers=%d cpu=%.3fs profile=%.3fs" % agg(armed))
print("unarmed workers=%d cpu=%.3fs profile=%.3fs" % agg(sorted(unarmed & set(res))))
for n in sorted(unarmed)[:5]: print("  %s cpu=%.3f profile=%.3f" % (n, res[n]["cpu_ns"]/1e9, c.get(n, 0)/1e9))
if ex: print("  example armed stack:", next(iter(ex.values())))
print("  non-worker stacks:", {k: round(v/1e9, 3) for k, v in c.items() if k not in res})
