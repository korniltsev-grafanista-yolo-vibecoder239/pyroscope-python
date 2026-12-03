import sys, os, json, collections
sys.path.insert(0, os.path.expanduser("~/signal-bug-hunt/artifacts/harness-weights")); import decode
d = sys.argv[1]; r = json.load(open(d + "/result.json")); sdk = r.pop("_sdk_threads"); pr = r.pop("_process")
c = collections.Counter(); n = 0; nst = 0
for fn, l, p in decode.load(d + "/uploads"):
    n += 1
    for fr, v, lab in p["samples"]:
        nst += 1
        names = [f[0] for f in fr]
        k = "idle_main" if "idle_main" in names else "app_worker" if "app_worker" in names else (";".join(names) or "<empty>")
        c[k] += v[0]
print("py=%s timer=%s rate=%d uploads=%d samples=%d" % (pr["py"].split()[0], pr["timer"], pr["rate"], n, nst))
print("  app: " + "  ".join("%s cpu=%.3f prof=%.3f" % (k, v["cpu_ns"]/1e9, c.get(k, 0)/1e9) for k, v in r.items()))
print("  SDK/other threads cpu: %s total=%.3f" % ({"%s/%s" % (v[0], k): round(v[1]/1e9, 3) for k, v in sdk.items() if v[1] > 1e6}, sum(v[1] for v in sdk.values())/1e9))
print("  other stacks:", {k: round(v/1e9, 3) for k, v in c.items() if k not in r})
