"""check.py CAPDIR: asserts the child and parent profiles have the expected complete stacks and weights."""
import sys, os, json, collections
sys.path.insert(0, os.path.expanduser('~/signal-bug-hunt/artifacts/harness'))
import pb
d = sys.argv[1]
by = collections.defaultdict(collections.Counter)
for n in sorted(os.listdir(d)):
    if not n.endswith('.pprof'): continue
    p = pb.parse_pprof(open(os.path.join(d, n), 'rb').read())
    app = json.load(open(os.path.join(d, n[:-6] + '.labels.json'))).get('service_name')
    for s in p['samples']:
        # function names only (line numbers vary with the burn loop line)
        by[app][tuple(f[0] for f in s['stack'])] += s['values'][0]
def show(app):
    c = by.get(app, {}); tot = sum(c.values())
    print('  %s: total %.2fs' % (app, tot / 1e9))
    for k, v in sorted(c.items(), key=lambda kv: -kv[1]):
        print('    %6.2fs %5.1f%%  %s' % (v / 1e9, 100 * v / (tot or 1), ' ; '.join(k)))
    return c, tot
ok = True
pc, pt = show('parent')
PARENT = ('<module>', 'parent_burn', 'burn_until')
# ~2 s of parent CPU; ITimer reports only ~60-75% on this VM (known finding F5), so the floor is 1.0 s.
if not (pt > 1.0e9 and pc[PARENT] / pt > 0.95): ok = False; print('  FAIL parent: expected >1s (~2s), >95% in', PARENT)
cc, ct = show('child')
MAIN = ('<module>', 'child_main', 'burn_until')
THR = tuple(k for k in cc if k[-2:] == ('child_thread', 'burn_until'))
thr = sum(cc[k] for k in THR)
if not (ct > 1.2e9 and (cc[MAIN] + thr) / ct > 0.95 and 0.25 < cc[MAIN] / ct < 0.75):
    ok = False; print('  FAIL child: expected ~1.5s split between', MAIN, 'and <bootstrap frames> ; child_thread ; burn_until')
print('PASS' if ok else 'FAIL')
