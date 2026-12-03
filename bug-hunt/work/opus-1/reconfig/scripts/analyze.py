import sys, os, json, collections
sys.path.insert(0, os.path.expanduser("~/signal-bug-hunt/artifacts/harness-weights"))
import decode
d = sys.argv[1]; res = json.load(open(os.path.join(d, "result.json")))
sess = res.pop("_sess"); py = res.pop("_py")
print("py", py.split()[0])
per = collections.defaultdict(lambda: collections.Counter()); meta = collections.defaultdict(list); bad = []
for fn, labels, p in decode.load(os.path.join(d, "uploads")):
    app = labels.get("service_name"); meta[app].append((p["period"], {k: v for k, v in labels.items() if not k.startswith("__")}))
    for frames, vals, lab in p["samples"]:
        w = [f[0] for f in frames if f[0].startswith("w_")]
        key = w[0] if w else "OTHER:" + ";".join("%s:%d" % (f[0], f[2]) for f in frames)
        per[app][key] += vals[0]
        if w and frames:
            leaf = frames[-1] if frames[-1][0] == "burn" else frames[0]
        if w:
            lines = tuple(f[2] for f in frames if f[0] in ("burn",) or f[0].startswith("w_"))
            per[app]["__lines__" + w[0] + str(lines)] += vals[0]
for k, spec in enumerate(sess):
    app = "s%d" % k
    print("== session", k, spec, "uploads(period,labels):", meta.get(app))
    exp = {kk.split("/")[0]: v for kk, v in res.items() if kk.endswith("/%d" % k)}
    got = per.get(app, {})
    tot_exp = sum(exp.values()); tot_got = sum(v for kk, v in got.items() if not kk.startswith("__")) / 1e9
    print("   total cpu %.3f  weight %.3f  ratio %.3f" % (tot_exp, tot_got, tot_got / tot_exp if tot_exp else 0))
    keys = set("w_%s_%d" % (r, k) for r in exp) | set(kk for kk in got if not kk.startswith("__"))
    for kk in sorted(keys):
        role = kk[2:].rsplit("_", 1)[0] if kk.startswith("w_") else None
        e = exp.get(role, 0) if kk.endswith("_%d" % k) else 0
        g = got.get(kk, 0) / 1e9
        flag = "" if abs(g - e) < max(0.08 * e, 0.05) else "   <-- MISMATCH"
        print("   %-28s cpu %.3f weight %.3f%s" % (kk[:60], e, g, flag))
    lines = sorted((kk[9:], v / 1e9) for kk, v in got.items() if kk.startswith("__lines__"))
    print("   lines(w,burn):", collections.Counter(x[0].split("(")[1] for x in lines).most_common(6))
