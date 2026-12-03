"""usage: check.py OUTDIR MODE(last|first|none) [RATE]
Compares decoded captured profile (OUTDIR/cap) against OUTDIR/gt.json. Prints per scenario
expected full stack, observed weight of exactly that stack vs CPU time, and all unexpected stacks."""
import sys, os, json, collections
sys.path.insert(0, os.path.expanduser('~/signal-bug-hunt/artifacts/harness'))
import pb
out, mode = sys.argv[1], sys.argv[2]
g = json.load(open(os.path.join(out, 'gt.json')))
obs = collections.Counter()
for n in sorted(os.listdir(os.path.join(out, 'cap'))):
    if n.endswith('.pprof'):
        p = pb.parse_pprof(open(os.path.join(out, 'cap', n), 'rb').read())
        for s in p['samples']:
            obs[tuple(map(tuple, s['stack']))] += s['values'][0]
def conv(stack):
    r = []
    for name, fn, line, first in stack:
        l = {'last': line, 'first': first, 'none': 0}[mode]
        if l is None: l = -1
        r.append((name, fn, l))
    return tuple(r)
total = sum(obs.values())
fmt = lambda st: '\n      '.join('%s (%s:%d)' % (n[:80] + ('...[%d]' % len(n) if len(n) > 80 else ''), f[:80], l) for n, f, l in st)
matched = set(); bad = 0
cpu_by_stack = {}
for label, stack in g['expect'].items():
    cpu_by_stack[conv(stack)] = cpu_by_stack.get(conv(stack), 0) + g['cpu'].get(label, 0)
ratios = sorted(obs.get(s_, 0) / (c * 1e9) for s_, c in cpu_by_stack.items() if c)
norm = ratios[len(ratios) // 2] if ratios and ratios[len(ratios) // 2] > 0 else 1
print('median observed/cpu ratio %.2f (per-scenario ratios below are normalized by it)' % norm)
for label, stack in g['expect'].items():
    exp = conv(stack); w = obs.get(exp, 0); matched.add(exp)
    cpu = cpu_by_stack[exp] * 1e9  # labels sharing an identical expected stack are merged
    ratio = w / cpu / norm if cpu else float('nan')
    ok = 0.7 <= ratio <= 1.3
    bad += not ok
    print('%-4s %-28s observed %6.0fms / cpu %6.0fms (%.2f)' % ('OK' if ok else 'BAD', label, w / 1e6, cpu / 1e6, ratio))
    if not ok:
        print('      expected:\n      ' + fmt(exp))
print('--- unexpected stacks (>= 20ms):')
for st, w in obs.most_common():
    if st not in matched and w >= 20e6:
        print('  %6.0fms  %s' % (w / 1e6, fmt(st)))
print('total observed %.0fms; matched %.1f%%; bad scenarios %d' % (total / 1e6, 100 * sum(obs[s] for s in matched) / max(total, 1), bad))
