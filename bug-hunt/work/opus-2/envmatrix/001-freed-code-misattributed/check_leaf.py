# check_leaf.py INGEST_DIR RUN_ID : samples whose leaf file is <leaf_i> must be <module>@<leaf_i>:4|5 directly under
# leaf_exec.py's <module> frame at the exec line. Reports the share with wrong name/line.
import sys, os, re, collections; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pprofdec import load_dir
good = bad = 0; ex = collections.Counter()
for s in load_dir(sys.argv[1]):
    if s['labels'].get('run') != sys.argv[2]: continue
    for p in s['profiles']:
        for smp in p['samples']:
            st = [(os.path.basename(f), n, l) for f, n, l in smp['stack']]; v = smp['val'][0]
            if len(st) == 2 and st[0][0] == 'leaf_exec.py':
                f, n, l = st[1]
                m = re.fullmatch(r'<leaf_(\d+)>', f); k = int(m.group(1)) % 7 if m else 0
                if m and n == '<module>' and l in (4 + k, 5 + k): good += v
                else: bad += v; ex[f"{n}@{f}:{l}"] += v
            elif any(re.fullmatch(r'<leaf_\d+>', f) for f, _, _ in st):
                bad += v; ex[' ; '.join(f"{n}@{f}:{l}" for f, n, l in st)] += v
tot = good + bad
print(f"{sys.argv[2]}: leaf samples {tot/1e6:.0f} ms, correct {good/1e6:.0f} ms, WRONG {bad/1e6:.0f} ms ({100*bad/max(tot,1):.1f}%)")
for k, v in ex.most_common(5): print(f"   WRONG {v/1e6:5.0f} ms  {k}")
