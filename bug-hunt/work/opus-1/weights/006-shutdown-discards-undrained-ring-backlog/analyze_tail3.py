import sys, os, json, collections
sys.path.insert(0, os.path.expanduser("~/signal-bug-hunt/artifacts/harness-weights")); import decode
d = sys.argv[1]; r = json.load(open(d + "/result.json")); c = collections.Counter()
for fn, l, p in decode.load(d + "/uploads"):
    for fr, v, lab in p["samples"]:
        c[";".join(f[0] for f in fr) or "<empty>"] += v[0]
print("py=%s rate=%d threads=%d gap=%.1fs: masked CPU=%.3f s | upload stacks=%s total=%.3f s | missing=%.3f s" % (r["py"].split()[0], r["rate"], r["threads"], r["gap"],
    r["cpu_masked_ns"]/1e9, {k: round(v/1e9, 3) for k, v in c.items()}, sum(c.values())/1e9, (r["cpu_masked_ns"] - sum(c.values()))/1e9))
