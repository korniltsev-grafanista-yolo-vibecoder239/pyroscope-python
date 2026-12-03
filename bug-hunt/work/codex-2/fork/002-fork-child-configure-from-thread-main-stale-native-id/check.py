"""check.py CAPDIR: child profile must contain the main thread's 1.0 s CPU burn and the helper's 0.3 s."""
import sys, os, json, collections
sys.path.insert(0, os.path.expanduser('~/signal-bug-hunt/artifacts/harness'))
import pb
d = sys.argv[1]; c = collections.Counter()
for n in sorted(os.listdir(d)):
    if not n.endswith('.pprof'): continue
    if json.load(open(os.path.join(d, n[:-6] + '.labels.json'))).get('service_name') != 'child': continue
    for s in pb.parse_pprof(open(os.path.join(d, n), 'rb').read())['samples']:
        c[tuple(f[0] for f in s['stack'])] += s['values'][0]
tot = sum(c.values())
print('  child total %.2fs' % (tot / 1e9))
for k, v in c.most_common(): print('    %5.2fs %5.1f%%  %s' % (v / 1e9, 100 * v / (tot or 1), ' ; '.join(k)))
MAIN = ('<module>', 'child_main', 'burn_cpu')
helper = sum(v for k, v in c.items() if k[-2:] == ('child_helper', 'burn_cpu'))
# expected: main ~1.0 s (~77%), helper ~0.3 s (~23%); 10% sampling tolerance
ok = tot > 1.1e9 and 0.65 < c[MAIN] / tot < 0.88 and 0.12 < helper / tot < 0.35
print('PASS' if ok else 'FAIL: expected %s ~1.0s (~77%%) + <bootstrap> ; child_helper ; burn_cpu ~0.3s' % ' ; '.join(MAIN))
