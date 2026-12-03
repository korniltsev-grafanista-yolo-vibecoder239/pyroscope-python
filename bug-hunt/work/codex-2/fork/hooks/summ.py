import sys, os, json, collections
sys.path.insert(0, os.path.expanduser('~/signal-bug-hunt/artifacts/harness'))
import pb
d = sys.argv[1]; by = collections.defaultdict(collections.Counter)
for n in sorted(os.listdir(d)):
    if not n.endswith('.pprof'): continue
    app = json.load(open(os.path.join(d, n[:-6] + '.labels.json'))).get('service_name')
    for s in pb.parse_pprof(open(os.path.join(d, n), 'rb').read())['samples']:
        by[app][' ; '.join(f[0] for f in s['stack'])] += s['values'][0]
for app, c in sorted(by.items()):
    tot = sum(c.values()); print('  == %s total %.2fs' % (app, tot / 1e9))
    for k, v in c.most_common(10):
        if v / tot > 0.02: print('    %5.2fs %5.1f%% %s' % (v / 1e9, 100 * v / tot, k))
