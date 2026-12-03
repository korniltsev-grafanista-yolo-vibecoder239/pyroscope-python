# usage: check.py OUTDIR : per depth, ms of CPU with the complete expected stack, plus all other stacks' weight.
import sys, os, collections
sys.path.insert(0, os.path.expanduser('~/signal-bug-hunt/artifacts/harness')); import pb
d = sys.argv[1]; good = collections.Counter(); other = collections.Counter()
for n in sorted(os.listdir(d + '/cap')):
    if not n.endswith('.pprof'): continue
    for s in pb.parse_pprof(open(d + '/cap/' + n, 'rb').read())['samples']:
        st = [('Node.__repr__' if f[0] == '__repr__' else f[0]) for f in s['stack']]  # 3.10 has no co_qualname
        ms = s['values'][0] / 1e6
        k = st.count('Node.__repr__')
        if st[:2] == ['<module>', 'phase'] and st[2:2 + k] == ['Node.__repr__'] * k and st[2 + k:] == ['burn']:
            good[k] += ms
        else:
            other[' ; '.join(st) if len(st) < 6 else '%s ... (%d frames) ... %s' % (' ; '.join(st[:3]), len(st), st[-1])] += ms
print('  depth  python_frames  ms_with_complete_expected_stack')
for k in [int(x) for x in os.environ.get('DEPTHS', '60 120 124 125 126 127 128 140 200').split()]:
    print('  %5d  %13d  %8.0f' % (k, k + 3, good[k]))
print('  other stacks:')
for k, v in other.most_common(6): print('  %8.0fms  %s' % (v, k))
