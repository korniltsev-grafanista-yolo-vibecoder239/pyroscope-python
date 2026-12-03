"""Count sampled stacks not rooted at <module> (usage: rootcheck.py CAPDIR)."""
import sys, os, collections
sys.path.insert(0, os.path.expanduser('~/signal-bug-hunt/artifacts/harness'))
import pb
tot = collections.Counter(); bad = collections.Counter()
for n in sorted(os.listdir(sys.argv[1])):
    if not n.endswith('.pprof'): continue
    for s in pb.parse_pprof(open(os.path.join(sys.argv[1], n), 'rb').read())['samples']:
        v = s['values'][0]; st = s['stack']
        if not st: k = 'empty'
        elif st[0][0].startswith('[dropped'): k = st[0][0]
        elif st[0][0] == '<module>': k = 'ok'
        else:
            k = 'BAD'; bad[' ; '.join('%s(%s:%d)' % (f, os.path.basename(fi), l) for f, fi, l in st)] += v
        tot[k] += v
g = sum(tot.values()) or 1
for k, v in tot.most_common(): print('%-36s %6.2f%% %d' % (k, 100 * v / g, v))
for k, v in bad.most_common(8): print('  BAD', '%.3f%%' % (100 * v / g), k[:300])
