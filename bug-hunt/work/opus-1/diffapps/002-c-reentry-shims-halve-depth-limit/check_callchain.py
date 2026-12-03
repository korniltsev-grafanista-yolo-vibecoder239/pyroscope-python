import sys, os, collections
sys.path.insert(0, os.path.expanduser('~/signal-bug-hunt/artifacts/harness')); import pb
d = sys.argv[1]; good = collections.Counter(); other = collections.Counter()
for n in sorted(os.listdir(d + '/cap')):
    if not n.endswith('.pprof'): continue
    for s in pb.parse_pprof(open(d + '/cap/' + n, 'rb').read())['samples']:
        st = [f[0] for f in s['stack']]; ms = s['values'][0] / 1e6; k = st.count('M.__call__')
        if st[:2] == ['<module>', 'run'] and st[2:2 + k] == ['M.__call__'] * k and st[2 + k:] == ['burn']: good[k] += ms
        else: other[' ; '.join(st) if len(st) < 6 else '%s ... (%d frames) ... %s' % (' ; '.join(st[:3]), len(st), st[-1])] += ms
print('  depth  python_frames  ms_with_complete_expected_stack')
for k in (100, 126, 127, 150): print('  %5d  %13d  %8.0f' % (k, k + 3, good[k]))
for k, v in other.most_common(4): print('  other %8.0fms  %s' % (v, k))
