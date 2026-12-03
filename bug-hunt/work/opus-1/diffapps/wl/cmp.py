# usage: cmp.py DIR_A DIR_B ... : compare normalized share of complete stacks (func,file,line) across decoded captures
import sys, os, collections
sys.path.insert(0, os.path.expanduser('~/signal-bug-hunt/artifacts/harness'))
import pb
def load(d):
    c = collections.Counter()
    for n in sorted(os.listdir(d + '/cap')):
        if n.endswith('.pprof'):
            for s in pb.parse_pprof(open(d + '/cap/' + n, 'rb').read())['samples']:
                c[tuple(map(tuple, s['stack']))] += s['values'][0]
    return c
cs = [load(d) for d in sys.argv[1:]]
tot = [sum(c.values()) or 1 for c in cs]
keys = sorted(set().union(*cs), key=lambda k: -max(c[k] / t for c, t in zip(cs, tot)))
print('totals', tot, [os.path.basename(d) for d in sys.argv[1:]])
strip = os.environ.get('FULL') is None
for k in keys[:int(os.environ.get('TOP', '25'))]:
    sh = ['%5.1f' % (100 * c[k] / t) for c, t in zip(cs, tot)]
    fr = k
    if strip:
        fr = [f for f in k if 'site-packages' not in f[1] and '/w/wl.py' not in f[1] or True]
    print(' '.join(sh), ' ; '.join('%s(%s:%d)' % (a, b.replace('/usr/local/lib/python3', 'L').replace('/tmp/site2/', 'S/'), c) for a, b, c in fr[-int(os.environ.get('LEAF', '6')):]))
