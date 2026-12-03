# execcheck.py RUN : every sample whose leaf is churn_spin_<i> must have the exact parent chain
#   ... ; run ; <module>@<script>:9 ; churn_outer_<i>@<script>:8 ; churn_spin_<i>@<script>:5|6
import sys, os, collections, re; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pprofdec import load_dir
good = bad = other = 0; bad_ex = collections.Counter()
for s in load_dir(os.path.expanduser('~/.cache/opus-2/envmatrix/ingest')):
    if s['labels'].get('run') != sys.argv[1]: continue
    for p in s['profiles']:
        for smp in p['samples']:
            st = [(os.path.basename(f), n, l) for f, n, l in smp['stack']]; v = smp['val'][0]
            m = re.fullmatch(r'churn_spin_(\d+)', st[-1][1]) if st else None
            if not m or st[-1][0] != '<script>':
                other += v; continue
            i = m.group(1)
            exp_tail = [('<script>', '<module>', 9), ('<script>', 'churn_outer_' + i, 8)]
            ok = len(st) >= 3 and st[-3:-1] == exp_tail and st[-1][2] in (5, 6)
            if ok: good += v
            else:
                bad += v; bad_ex[' ; '.join(f"{n}@{f}:{l}" for f, n, l in st[-4:])] += v
tot = good + bad
print(f"{sys.argv[1]}: churn samples {tot//1000000} ms, correct {good//1000000} ms, WRONG {bad//1000000} ms ({100*bad/max(tot,1):.1f}%), other {other//1000000} ms")
for k, v in bad_ex.most_common(int(os.environ.get('SHOW', '6'))): print(f"   {v//1000000:5d} ms  {k}")
