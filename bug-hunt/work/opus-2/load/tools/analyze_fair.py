import json, sys, glob, os, collections
sys.path.insert(0, os.path.dirname(__file__)); from decode import parse_push
cpu = json.load(open(sys.argv[1])); c = collections.Counter(); other = collections.Counter()
for f in sorted(glob.glob(sys.argv[2] + "/*.bin")):
    for labels, profs in parse_push(open(f, "rb").read()):
        for p in profs:
            for frames, vals, _ in p["stacks"]:
                names = [fr.split("@")[0] for fr in frames]
                hit = [n for n in names if n.startswith("leaf_")]
                if hit: c[hit[-1]] += vals[0] / 1e9
                else: other[names[-1] if names else ""] += vals[0] / 1e9
r = {k: c.get(k, 0) / v for k, v in cpu.items()}
tot = sum(c.values()) / sum(cpu.values())
rs = sorted(r.values())
print(f"threads={len(cpu)} total_ratio={tot:.3f} per-thread ratio min={rs[0]:.3f} max={rs[-1]:.3f} spread(max/min)={rs[-1]/max(rs[0],1e-9):.2f} normalized min/max={rs[0]/tot:.2f}/{rs[-1]/tot:.2f}")
print("  per-thread:", " ".join(f"{k[5:]}:{v:.2f}" for k, v in sorted(r.items(), key=lambda kv: int(kv[0][5:]))))
print("  other:", {k: round(v, 2) for k, v in other.most_common(4)})
import math
period = 0.01
for k in sorted(cpu, key=lambda k: int(k[5:]))[:4]:
    n = c.get(k, 0) / period; exp = cpu[k] * tot / period
    print(f"  {k}: cpu={cpu[k]:.2f}s samples={n:.0f} expected(at total ratio)={exp:.0f} z={(n-exp)/math.sqrt(exp):+.1f}")
zs = [((c.get(k, 0) / period) - cpu[k] * tot / period) / math.sqrt(cpu[k] * tot / period) for k in cpu]
print(f"  z-scores: min={min(zs):+.1f} max={max(zs):+.1f} (|z|>3 is beyond Poisson noise)")
