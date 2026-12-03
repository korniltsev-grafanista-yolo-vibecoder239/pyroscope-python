"""usage: check_rotate.py OUTDIR LNMODE -- per upload window: which stack sets appear vs which phases overlapped it; exact stacks/lines."""
import sys, os, json, re, collections
sys.path.insert(0, os.path.expanduser("~/signal-bug-hunt/artifacts/harness")); import pb
out, mode = sys.argv[1], sys.argv[2]
log = json.loads([l for l in open(os.path.join(out, "workload.log")) if l.startswith("[")][0])
SLACK = 0.05; bad = 0
NF = 5
def expected_line(fn, kind):
    # /gen/setK.py: f_i occupies lines 5i+1..5i+5 (def, x=0, while, x+=1, return); mid at 5*NF+1..+3
    if fn == "mid": first, hot = 5 * NF + 1, {5 * NF + 3}
    else:
        i = int(fn[1:]); first, hot = 5 * i + 1, {5 * i + 3, 5 * i + 4}
    return {"First": {first}, "NoLine": {0}, "LastInstruction": hot}[kind]
for n in sorted(os.listdir(os.path.join(out, "uploads"))):
    if not n.endswith(".pprof"): continue
    p = pb.parse_pprof(open(os.path.join(out, "uploads", n), "rb").read())
    a = p["time_nanos"] / 1e9; b = a + p["duration_nanos"] / 1e9
    overl = {k for k, t0, t1 in log if t0 < b + SLACK and t1 > a - SLACK}
    seen = collections.Counter(); other = collections.Counter()
    for s in p["samples"]:
        st = s["stack"]; v = s["values"][0]
        gen = [f for f in st if f[1].startswith("/gen/")]
        if not gen:
            other[" ; ".join(f[0] for f in st)] += v; continue
        ks = {int(re.match(r"/gen/set(\d+)\.py", f[1]).group(1)) for f in gen}
        names = [f[0] for f in st]
        k = ks.pop() if len(ks) == 1 else None
        okshape = (k is not None and names[0] == "<module>" and names[1] == f"s{k}_mid" and len(st) in (2, 3)
                   and (len(st) == 2 or re.fullmatch(f"s{k}_f[0-4]", names[2])))
        for f in gen:
            fn = f[0].split("_", 1)[1]
            if f[2] not in expected_line(fn, mode) and not (mode == "LastInstruction" and f[2] == 5 * (int(fn[1:]) if fn != "mid" else NF) + 1):
                okshape = False
        if not okshape:
            bad += 1; print("  BAD STACK", n, st, v)
        if k is not None: seen[k] += v
    stray = set(seen) - overl
    if stray:
        bad += 1; print("  STRAY SETS", n, "window %.3f-%.3f" % (a, b), "seen", dict(seen), "overlapping phases", sorted(overl))
    print(n, "window %.2f-%.2f" % (a % 1000, b % 1000), "sets ms", {k: v // 10**6 for k, v in sorted(seen.items())}, "phases", sorted(overl), "other", dict(other))
print("violations", bad)
