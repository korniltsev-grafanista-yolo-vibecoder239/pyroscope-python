# namecheck.py RUN : print every distinct (file, function) in the run's uploads and flag implausible ones
import sys, os, re, collections; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pprofdec import load_dir
names = collections.Counter(); stacks = collections.Counter()
for s in load_dir(os.path.expanduser('~/.cache/opus-2/envmatrix/ingest')):
    if s['labels'].get('run') != sys.argv[1]: continue
    for p in s['profiles']:
        for smp in p['samples']:
            for f, n, l in smp['stack']: names[(f, n)] += smp['val'][0]
            stacks[tuple(smp['stack'])] += smp['val'][0]
ident = re.compile(r'^(<[a-z_]+>|\[dropped: [a-z_]+\]|[A-Za-z_][A-Za-z0-9_]*(\.(<locals>|[A-Za-z_][A-Za-z0-9_]*))*)$')
bad = 0
for (f, n), v in sorted(names.items(), key=lambda x: -x[1]):
    ok = ident.match(n) and (f in ('', '<script>') or f.startswith('<frozen ') or f.endswith('.py'))
    if not ok: bad += 1; print("SUSPECT", repr(f), repr(n), v)
# churn function pairing: churn_spin_i must be called from churn_outer_i
for st, v in stacks.items():
    ns = [n for _, n, _ in st]
    for a, b in zip(ns, ns[1:]):
        if b.startswith('churn_spin_') and a != 'churn_outer_' + b.split('_')[-1]:
            bad += 1; print("MISPAIRED", st, v)
print("distinct names", len(names), "suspect", bad)
# Template line numbers (subchurn.py): spin body lines 5-6, outer call line 8, module call line 9
for st, v in stacks.items():
    for f, n, l in st:
        if f == '<script>' and ((n.startswith('churn_spin_') and l not in (5, 6)) or (n.startswith('churn_outer_') and l != 8) or (n == '<module>' and l != 9)):
            print("BADLINE", st, v); break
    if any(f == '<script>' for f, _, _ in st) and not [n for _, n, _ in st if n.startswith('churn_spin_')] :
        print("SCRIPT-NO-SPIN", st, v)
