import json, sys, glob, os, collections, re
sys.path.insert(0, os.path.dirname(__file__)); from decode import parse_push
c = collections.Counter(); bad = collections.Counter(); total = 0
for f in sorted(glob.glob(sys.argv[2] + "/*.bin")):
    for labels, profs in parse_push(open(f, "rb").read()):
        for p in profs:
            for frames, vals, _ in p["stacks"]:
                n = vals[0] // p["period"]; total += n
                names = [fr.split("@")[0] for fr in frames]
                leaf = names[-1] if names else ""
                parent = names[-2] if len(names) > 1 else ""
                if any(re.match(r"cold_\d+_\d+$", x) for x in names):
                    bad[";".join(frames[-3:])] += n
                key = re.sub(r"_\d+_\d+", "_K_N", leaf) + " <- " + re.sub(r"_\d+_\d+", "_K_N", parent)
                c[key] += n
print("counts:", json.load(open(sys.argv[1])), "total samples:", total)
for k, v in c.most_common(12): print(f"  {v:7d} {k}")
print(f"MISATTRIBUTED samples with a cold_* frame: {sum(bad.values())}")
for k, v in bad.most_common(8): print(f"  {v:5d} {k}")
