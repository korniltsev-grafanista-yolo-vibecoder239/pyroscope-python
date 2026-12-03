import json, sys, glob, os, collections
sys.path.insert(0, os.path.dirname(__file__)); from decode import parse_push
segs = json.load(open(sys.argv[1])); files = sorted(glob.glob(sys.argv[2] + "/*.bin"))
print("measured per session:", [(s["label"], {k: round(v, 2) for k, v in s["cpu"].items()}) for s in segs])
for f in files:
    c = collections.Counter()
    for labels, profs in parse_push(open(f, "rb").read()):
        for p in profs:
            for frames, vals, _ in p["stacks"]:
                leaf = frames[-1].split("@")[0]; c[leaf] += vals[0] / 1e9
    print(os.path.basename(f), {k: round(v, 2) for k, v in c.items()})
