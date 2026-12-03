import json, sys, glob, os, collections
sys.path.insert(0, os.path.dirname(__file__)); from decode import parse_push
cpu = json.load(open(sys.argv[1])); c = collections.Counter()
for f in sorted(glob.glob(sys.argv[2] + "/*.bin")):
    for labels, profs in parse_push(open(f, "rb").read()):
        for p in profs:
            for frames, vals, _ in p["stacks"]:
                for fr in frames:
                    n = fr.split("@")[0]
                    if n.startswith("leaf_"): c[n] += vals[0] / 1e9
zero = [k for k in cpu if c.get(k, 0) == 0]
ratios = sorted(round(c.get(k, 0) / v, 2) for k, v in cpu.items())
print(f"threads={len(cpu)} zero_sample_threads={len(zero)} {zero} min/median ratio={ratios[0]}/{ratios[len(ratios)//2]}")
