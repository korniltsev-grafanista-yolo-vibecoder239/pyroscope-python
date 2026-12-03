# check.py INGEST_DIR RUN_ID : every sample whose leaf is spin_<i> must end with the exact frames
#   <module>@F_i:8 ; outer_<i>@F_i:7 ; spin_<i>@F_i:4|5   where F_i = <gen_i> (exec) or .../gen_mod_i.py (import)
# Prints the share of CPU attributed to a wrong parent frame. Exit 1 if > 1%.
import sys, os, re, collections; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pprofdec import load_dir
good = bad = other = 0; bad_ex = collections.Counter(); good_ex = collections.Counter()
for s in load_dir(sys.argv[1]):
    if s['labels'].get('run') != sys.argv[2]: continue
    for p in s['profiles']:
        for smp in p['samples']:
            st = [(os.path.basename(f), n, l) for f, n, l in smp['stack']]; v = smp['val'][0]
            m = re.fullmatch(r'spin_(\d+)', st[-1][1]) if st else None
            if not m: other += v; continue
            i = m.group(1); F = st[-1][0]
            ok = F in (f'<gen_{i}>', f'gen_mod_{i}.py') and len(st) >= 3 and st[-3] == (F, '<module>', 8) \
                 and st[-2] == (F, f'outer_{i}', 7) and st[-1][2] in (4, 5)
            key = ' ; '.join(f"{n}@{f}:{l}" for f, n, l in st[-4:])
            if ok: good += v; good_ex[re.sub(r'\d+', 'N', key)] += v
            else: bad += v; bad_ex[key] += v
tot = good + bad
print(f"{sys.argv[2]}: samples in spin_<i>: {tot/1e6:.0f} ms; correct stack {good/1e6:.0f} ms; WRONG parent {bad/1e6:.0f} ms ({100*bad/max(tot,1):.1f}%); other stacks {other/1e6:.0f} ms")
for k, v in good_ex.most_common(2): print(f"   correct (digits->N) {v/1e6:6.0f} ms  {k}")
for k, v in bad_ex.most_common(5): print(f"   WRONG {v/1e6:6.0f} ms  {k}")
sys.exit(1 if bad > 0.01 * max(tot, 1) else 0)
