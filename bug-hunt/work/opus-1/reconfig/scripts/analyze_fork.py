import sys, os, json, collections
sys.path.insert(0, os.path.expanduser("~/signal-bug-hunt/artifacts/harness-weights")); import decode
d = sys.argv[1]; res = json.load(open(d + "/result.json")); ch = json.load(open(d + "/result.json.child"))
exp = {}
for k, v in res.items():
    if not k.endswith("_child"): exp[k] = v
for k, v in ch.items():
    if k.endswith("_child"): exp[k] = v
got = collections.Counter(); apps = {}
for fn, labels, p in decode.load(d + "/uploads"):
    app = labels["service_name"]; apps.setdefault(app, []).append(p["period"])
    for frames, vals, lab in p["samples"]:
        w = [f[0] for f in frames if f[0].startswith("w_")]
        got[(app, w[0] if w else ";".join(f[0] for f in frames))] += vals[0] / 1e9
print("periods", apps)
for (app, k), v in sorted(got.items()): print("  %-8s %-30s weight %.3f cpu %s" % (app, k[:60], v, "%.3f" % exp[k] if k in exp else "-"))
for k, v in exp.items():
    if not any(kk == k for (_, kk) in got): print("  MISSING", k, "cpu %.3f" % v)
