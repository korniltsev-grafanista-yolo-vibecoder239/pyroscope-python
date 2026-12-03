"""usage: check.py OUTDIR -- prints every complete root-to-leaf stack (func file:line) with ms and share."""
import sys, os, collections
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "harness")); import pb
tot = collections.Counter()
for n in sorted(os.listdir(os.path.join(sys.argv[1], "uploads"))):
    if n.endswith(".pprof"):
        for s in pb.parse_pprof(open(os.path.join(sys.argv[1], "uploads", n), "rb").read())["samples"]:
            tot[" ; ".join("%s(%s:%d)" % (f[0], f[1].replace("/tmp/site/", ""), f[2]) for f in s["stack"])] += s["values"][0]
g = sum(tot.values()) or 1
for k, v in tot.most_common(): print("  %6.0fms %5.1f%%  %s" % (v / 1e6, 100 * v / g, k))
sdk = sum(v for k, v in tot.items() if "pyroscope/__init__.py" in k)
print("  share of weight whose stack contains a pyroscope/__init__.py frame: %.1f%%" % (100 * sdk / g))
