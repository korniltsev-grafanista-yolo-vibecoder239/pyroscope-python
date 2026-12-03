import sys, os, collections
sys.path.insert(0, os.path.expanduser("~/signal-bug-hunt/artifacts/harness")); import pb
tot = collections.Counter()
for n in sorted(os.listdir(sys.argv[1])):
    if not n.endswith(".pprof"): continue
    p = pb.parse_pprof(open(os.path.join(sys.argv[1], n), "rb").read())
    for s in p["samples"]:
        names = [f[0] for f in s["stack"]]
        key = next((x for x in names if x.startswith("phase_")), names[0] if names else "<empty>")
        if len(names) > 1 and key == names[0]: key = " ; ".join(names[:3])
        tot[key] += s["values"][0]
for k, v in sorted(tot.items()): print("%-40s %7.0fms" % (k, v / 1e6))
