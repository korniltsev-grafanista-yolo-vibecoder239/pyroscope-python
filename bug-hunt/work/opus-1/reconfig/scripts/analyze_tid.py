import sys, os, json, collections
sys.path.insert(0, os.path.expanduser("~/signal-bug-hunt/artifacts/harness-weights"))
import decode
d = sys.argv[1]; res = json.load(open(os.path.join(d, "result.json"))); print(res)
c = collections.Counter()
for fn, labels, p in decode.load(os.path.join(d, "uploads")):
    for frames, vals, lab in p["samples"]:
        c[";".join("%s:%d" % (f[0], f[2]) for f in frames)] += vals[0]
for k, v in c.most_common(): print("  %.3f s  %s" % (v / 1e9, k))
w = collections.Counter()
for k, v in c.items():
    names = [f.split(":")[0] for f in k.split(";")]
    w[next((n for n in names if n.startswith("w_")), "other")] += v / 1e9
print("weight by w_*:", {k: round(v, 3) for k, v in w.items()}, " expected victim ~%.3f main ~%.3f" % (res.get("victim_cpu") or 0, res["main_cpu"]))
