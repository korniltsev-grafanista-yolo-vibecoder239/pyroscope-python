import sys, os, json, collections
sys.path.insert(0, os.path.expanduser("~/signal-bug-hunt/artifacts/harness-weights")); import decode
d = sys.argv[1]; r = json.load(open(d + "/result.json")); pr = r["_process"]; r = r["busy_burn"]; c = collections.Counter(); ex = None
for fn, l, p in decode.load(d + "/uploads"):
    for fr, v, lab in p["samples"]:
        k = "busy_burn" if any(f[0] == "busy_burn" for f in fr) else ";".join(f[0] for f in fr) or "<empty>"
        c[k] += v[0]
        if k == "busy_burn" and ex is None: ex = ";".join(f[0] for f in fr if f[0] != "deep") + " (deep frames elided)"
tot = sum(c.values())
print("py=%s %s %s rate=%d %s: cpu_before_shutdown=%.3f cpu_during_shutdown=%.3f shutdown_took=%.3fs | profile busy_burn=%.3f other=%s total=%.3f | missing=%.3f s (%.1f%%)" % (
    pr["py"].split()[0], pr["impl"], pr["timer"], pr["rate"], ",".join(pr["spec"][1:]), r["cpu_ns"]/1e9, r["cpu_during_shutdown_ns"]/1e9, r["shutdown_s"], c["busy_burn"]/1e9,
    {k: round(v/1e9, 3) for k, v in c.items() if k != "busy_burn"}, tot/1e9, (r["cpu_ns"] - tot)/1e9, 100*(r["cpu_ns"] - tot)/max(r["cpu_ns"], 1)))
if "-v" in sys.argv: print("  stack:", ex)
