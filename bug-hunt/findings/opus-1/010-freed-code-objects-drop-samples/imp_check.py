import sys, os, collections
sys.path.insert(0, os.path.expanduser('~/signal-bug-hunt/artifacts/harness')); import pb
c = collections.Counter(); d = sys.argv[1] + '/cap'
for n in sorted(os.listdir(d)):
    if n.endswith('.pprof'):
        for s in pb.parse_pprof(open(os.path.join(d, n), 'rb').read())['samples']:
            st = s['stack']; leaf = st[-1]
            if leaf[0] == '<module>' and leaf[1].startswith('/tmp/impmods/startup_mod_'):
                # full stack shape: repro <module> ; import_module ; importlib frames... ; module body
                k = '%s ; ... %d importlib frames ... ; <module> (/tmp/impmods/startup_mod_N.py:%d)' % (' ; '.join('%s (%s:%d)' % tuple(f) for f in st[:2]), len(st) - 3, leaf[2])
            else:
                k = ' ; '.join('%s (%s:%d)' % tuple(f) for f in st)[:200]
            c[k] += s['values'][0]
tot = sum(c.values())
for k, v in c.most_common(5): print('  %6.0fms %5.1f%% %s' % (v / 1e6, 100 * v / tot, k))
