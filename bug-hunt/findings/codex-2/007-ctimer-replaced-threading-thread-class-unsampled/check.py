"""check.py CAPDIR: replace_class scenario; each of w_timer / w_lib / w_plain burned 0.4 s of thread CPU."""
import sys, os, json, collections
sys.path.insert(0, os.path.expanduser('~/signal-bug-hunt/artifacts/harness'))
import pb
d = sys.argv[1]; c = collections.Counter()
for n in sorted(os.listdir(d)):
    if n.endswith('.pprof'):
        for s in pb.parse_pprof(open(os.path.join(d, n), 'rb').read())['samples']:
            c[tuple(f[0] for f in s['stack'])] += s['values'][0]
tot = sum(c.values()); print('  total %.2fs' % (tot / 1e9))
for k, v in c.most_common(8): print('    %5.2fs %5.1f%%  %s' % (v / 1e9, 100 * v / (tot or 1), ' ; '.join(k)))
# version-specific bootstrap frames differ (3.10: _bootstrap ; _bootstrap_inner ; _bootstrap_inner ; run), so match the
# complete stack below the thread entry: <bootstrap frames...> ; <run method> ; w_X ; burn
share = {w: sum(v for k, v in c.items() if k[-2:] == (w, 'burn') and k[0].endswith('_bootstrap')) / (tot or 1)
         for w in ('w_timer', 'w_lib', 'w_plain')}
print('  shares', {k: round(v, 3) for k, v in share.items()})
ok = all(0.2 < v < 0.47 for v in share.values())
print('PASS' if ok else 'FAIL: expected each of w_timer (threading.Timer), w_lib (LibThread), w_plain (original Thread) ~1/3')
