"""usage: summ.py UPLOAD_DIR  -- totals per full root-to-leaf stack (run-length compressed frames), in ms."""
import sys, os, collections
sys.path.insert(0, os.path.expanduser("~/signal-bug-hunt/artifacts/harness"))
import pb
def rle(stack):
    out = []
    for fr in stack:
        if out and out[-1][0] == fr:
            out[-1][1] += 1
        else:
            out.append([fr, 1])
    return " ; ".join("%s(%s:%d)%s" % (f[0], os.path.basename(f[1]), f[2], "" if n == 1 else " x%d" % n) for f, n in out)
tot = collections.Counter(); nfiles = 0
for n in sorted(os.listdir(sys.argv[1])):
    if not n.endswith(".pprof"): continue
    nfiles += 1
    p = pb.parse_pprof(open(os.path.join(sys.argv[1], n), "rb").read())
    for s in p["samples"]:
        tot[rle(s["stack"])] += s["values"][0]
g = sum(tot.values())
for k, v in tot.most_common(int(os.environ.get("TOP", "60"))):
    print("%9.0fms %5.1f%%  %s" % (v / 1e6, 100 * v / max(g, 1), k))
print("files", nfiles, "grand total ms", g / 1e6, "distinct stacks", len(tot))
