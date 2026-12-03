import sys, os, json, collections
sys.path.insert(0, os.path.expanduser("~/signal-bug-hunt/artifacts/harness-weights"))
import decode
d = sys.argv[1]; res = json.load(open(os.path.join(d, "result.json")))
print("py=%s timer=%s" % (res["py"].split()[0], res["timer"]))
ups = decode.load(os.path.join(d, "uploads"))
for i, s in enumerate(res["sessions"]):
    name = "persist%d" % (i + 1); c = collections.Counter(); stacks = collections.Counter()
    for fn, labels, p in ups:
        if labels.get("service_name") != name: continue
        for frames, vals, lab in p["samples"]:
            k = ";".join(f[0] for f in frames); stacks[k] += vals[0]
            w = [f[0] for f in frames if f[0] in s]; c[w[0] if w else k] += vals[0]
    print(" session %d: " % (i + 1) + "  ".join("%s cpu=%.3f prof=%.3f ratio=%.3f" % (n, s[n]/1e9, c.get(n, 0)/1e9, c.get(n, 0)/s[n]) for n in s),
          " other=%s" % {k: round(v/1e9, 3) for k, v in c.items() if k not in s})
