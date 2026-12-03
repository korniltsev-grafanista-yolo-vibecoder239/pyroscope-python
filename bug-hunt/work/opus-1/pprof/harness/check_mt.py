"""usage: check_mt.py OUTDIR -- per upload window: profile weight (real, dropped by reason) vs process CPU burned in that window; per-thread weight vs thread CPU."""
import sys, os, json, re, bisect, collections
sys.path.insert(0, os.path.expanduser("~/signal-bug-hunt/artifacts/harness")); import pb
out = sys.argv[1]
J = json.loads([l for l in open(os.path.join(out, "workload.log")) if l.startswith("{")][0])
tl = J["timeline"]; ts = [x[0] for x in tl]
def cpu_at(t):
    i = bisect.bisect_left(ts, t)
    if i <= 0: return tl[0][1]
    if i >= len(tl): return tl[-1][1]
    (a, ca), (b, cb) = tl[i - 1], tl[i]
    return ca + (cb - ca) * (t - a) / (b - a)
per_thread = collections.Counter(); drops_total = collections.Counter(); W = []
for n in sorted(os.listdir(os.path.join(out, "uploads"))):
    if not n.endswith(".pprof"): continue
    p = pb.parse_pprof(open(os.path.join(out, "uploads", n), "rb").read())
    a = p["time_nanos"] / 1e9; b = a + p["duration_nanos"] / 1e9
    real = drop = 0; dr = collections.Counter()
    for s in p["samples"]:
        v = s["values"][0]; st = s["stack"]
        if st and st[0][0].startswith("[dropped"):
            drop += v; dr[st[0][0][10:-1]] += v; drops_total[st[0][0][10:-1]] += v; continue
        real += v
        m = [re.fullmatch(r"t(\d+)_(rec|leaf)", f[0]) for f in st]
        ids = {int(x.group(1)) for x in m if x}
        if len(ids) == 1: per_thread[ids.pop()] += v
        elif len(ids) > 1: print("  MIXED THREAD STACK", st[:3])
    c = cpu_at(b) - cpu_at(a)
    W.append((a, b, real, drop, c))
    print("%s win %+6.2f..%+6.2f  cpu %7.0fms  real %7.0fms  dropped %6.0fms %s  ratio(real+drop)/cpu %.2f" % (
        n, a - J["t_start"], b - J["t_start"], c * 1e3, real / 1e6, drop / 1e6, {k: v // 10**6 for k, v in dr.items()}, (real + drop) / 1e9 / c if c > 0.05 else float("nan")))
tc = sum(x[4] for x in W); tr = sum(x[2] for x in W) / 1e9; td = sum(x[3] for x in W) / 1e9
print("TOTAL cpu %.2fs real %.2fs dropped %.2fs %s  ratio %.3f" % (tc, tr, td, {k: round(v / 1e9, 2) for k, v in drops_total.items()}, (tr + td) / tc))
thr = J["cpu"]; ratios = sorted((per_thread[int(i)] / 1e9) / c for i, c in thr.items() if c > 0)
print("threads %d  thread cpu total %.2fs  attributed %.2fs  per-thread weight/cpu ratio min %.2f median %.2f max %.2f" % (
    len(thr), sum(thr.values()), sum(per_thread.values()) / 1e9, ratios[0], ratios[len(ratios) // 2], ratios[-1]))
