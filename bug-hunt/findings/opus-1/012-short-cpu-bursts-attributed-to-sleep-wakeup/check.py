"""usage: check_bursty.py OUTDIR -- weight attributed to each thread's complete stack vs its thread CPU."""
import sys, os, json, re, collections
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "harness")); import pb
out = sys.argv[1]
J = json.loads([l for l in open(os.path.join(out, "workload.log")) if l.startswith("{")][0])
w = collections.Counter(); stacks = collections.Counter(); total = 0
for n in sorted(os.listdir(os.path.join(out, "uploads"))):
    if not n.endswith(".pprof"): continue
    for s in pb.parse_pprof(open(os.path.join(out, "uploads", n), "rb").read())["samples"]:
        v = s["values"][0]; total += v
        names = [f[0] for f in s["stack"]]
        m = [re.fullmatch(r"t(\d+)_work", x) for x in names]
        ids = [int(x.group(1)) for x in m if x]
        key = " ; ".join(re.sub(r"t\d+_work", "tN_work", x) for x in names)
        stacks[key] += v
        if ids: w[ids[0]] += v
        elif names and names[-1] == "run": w["run-%s" % "x"] += v
cpu = {int(k): v for k, v in J["cpu"].items()}
tc = sum(cpu.values()); tw = sum(v for k, v in w.items() if isinstance(k, int)) / 1e9
print("work cpu (calls x burst) %.3fs" % J["work_cpu"]); print("process cpu %.3fs  sum thread cpu %.3fs  profile total %.3fs  weight in tN_work %.3fs  ratio work-weight/thread-cpu %.2f" % (
    J["process_cpu"], tc, total / 1e9, tw, tw / tc))
for k, v in stacks.most_common(6): print("   %7.0fms %5.1f%%  %s" % (v / 1e6, 100 * v / max(total, 1), k))
print("expected share of tN_work in the profile >= %.0f%% (work cpu / thread cpu); observed %.0f%%" % (100 * J["work_cpu"] / tc, 100 * tw / max(total / 1e9, 1e-9)))
