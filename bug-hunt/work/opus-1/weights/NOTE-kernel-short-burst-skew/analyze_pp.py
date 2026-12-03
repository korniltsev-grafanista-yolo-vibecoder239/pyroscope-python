import sys, os, json, collections
sys.path.insert(0, os.path.expanduser("~/signal-bug-hunt/artifacts/harness-weights")); import decode
d = sys.argv[1]; r = json.load(open(d + "/result.json")); pr = r.pop("_process"); c = collections.Counter()
for fn, l, p in decode.load(d + "/uploads"):
    for fr, v, lab in p["samples"]:
        names = [f[0] for f in fr]
        b = [n for n in names if n in r]
        k = b[0] if b else ("pp_wait/set (" + ";".join(names[4:]) + ")" if "loop" in names else ";".join(names) or "<empty>")
        c[k] += v[0]
tot = sum(v["cpu_ns"] for v in r.values()); burst = sum(v["burst_cpu_ns"] for v in r.values()); ptot = sum(c.values())
print("py=%s %s %s rate=%d %s: thread cpu=%.3f (in bursts %.3f = %.0f%%) | profile total=%.3f, on bursts %.3f = %.0f%%" % (pr["py"].split()[0], pr["impl"], pr["timer"], pr["rate"], ",".join(pr["spec"]),
    tot/1e9, burst/1e9, 100*burst/tot, ptot/1e9, sum(c[k] for k in r)/1e9, 100*sum(c[k] for k in r)/max(ptot,1)))
for k in r: print("   %s: cpu=%.3f burst_cpu=%.3f turns=%d profile=%.3f" % (k, r[k]["cpu_ns"]/1e9, r[k]["burst_cpu_ns"]/1e9, r[k]["turns"], c[k]/1e9))
for k, v in c.most_common(4):
    if k not in r: print("   other: %.3f %s" % (v/1e9, k))
