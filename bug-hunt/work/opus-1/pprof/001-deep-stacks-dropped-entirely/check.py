"""usage: check.py OUTDIR DEPTHS -- per-depth weight of the complete expected stack vs [dropped: truncated]."""
import sys, os, collections
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "harness")); import pb
out, depths = sys.argv[1], [int(x) for x in sys.argv[2].split(",")]
ok = collections.Counter(); other = collections.Counter(); total = 0
for n in sorted(os.listdir(os.path.join(out, "uploads"))):
    if not n.endswith(".pprof"): continue
    for s in pb.parse_pprof(open(os.path.join(out, "uploads", n), "rb").read())["samples"]:
        names = [f[0] for f in s["stack"]]; v = s["values"][0]; total += v
        matched = False
        for d in depths:
            exp = ["<module>"] + ["rec_%d" % d] * (d + 1) + ["leaf_%d" % d, "burn_until"]
            if names == exp: ok[d] += v; matched = True
        if not matched: other[" ; ".join(names) if len(names) < 6 else names[0] + " ; ... (%d frames)" % len(names)] += v
print("depth  python_frames  ms_with_complete_expected_stack")
for d in depths: print("%5d  %13d  %8.0f" % (d, d + 4, ok[d] / 1e6))
print("other stacks:"); [print("  %8.0fms  %s" % (v / 1e6, k)) for k, v in other.most_common(8)]
print("total ms %.0f" % (total / 1e6))
