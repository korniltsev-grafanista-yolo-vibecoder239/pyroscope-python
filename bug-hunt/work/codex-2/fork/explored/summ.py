import sys, os, json, collections
sys.path.insert(0, os.path.expanduser('~/signal-bug-hunt/artifacts/harness'))
import pb
d = sys.argv[1]
by = collections.defaultdict(collections.Counter)
for n in sorted(os.listdir(d)):
    if not n.endswith('.pprof'): continue
    p = pb.parse_pprof(open(os.path.join(d, n), 'rb').read())
    lab = json.load(open(os.path.join(d, n[:-6] + '.labels.json')))
    app = lab.get('service_name') or lab.get('__name__')
    for s in p['samples']:
        by[str(app)][' ; '.join('%s:%d' % (f[0], f[2]) for f in s['stack'])] += s['values'][0]
for app, c in sorted(by.items()):
    tot = sum(c.values())
    print('== %s total=%d (%.2fs)' % (app, tot, tot / 1e9 if tot > 1e6 else tot))
    for k, v in c.most_common(8):
        print('  %9d %5.1f%% %s' % (v, 100 * v / tot, k))
