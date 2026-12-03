import sys, os, json, collections
sys.path.insert(0, os.path.expanduser("~/signal-bug-hunt/artifacts/harness-weights"))
import decode
d = sys.argv[1]; res = json.load(open(os.path.join(d, "result.json"))); res.pop("_process")
print("measured:", {k: round(v["cpu_ns"]/1e9, 3) for k, v in res.items()})
for fn, labels, p in decode.load(os.path.join(d, "uploads")):
    c = collections.Counter()
    for frames, vals, lab in p["samples"]:
        c[";".join(f[0] for f in frames)] += vals[0]
    print(fn, labels.get("service_name"), {k: round(v/1e9, 3) for k, v in c.most_common()})
