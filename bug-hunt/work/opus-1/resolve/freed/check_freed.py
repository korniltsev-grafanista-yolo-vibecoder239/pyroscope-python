import sys, os, re, collections
sys.path.insert(0, os.path.expanduser('~/signal-bug-hunt/artifacts/harness'))
import pb
out = sys.argv[1]; mode = sys.argv[2] if len(sys.argv) > 2 else 'last'
c = collections.Counter(); bad = collections.Counter(); total = 0
for n in sorted(os.listdir(os.path.join(out, 'cap'))):
    if not n.endswith('.pprof'): continue
    for s in pb.parse_pprof(open(os.path.join(out, 'cap', n), 'rb').read())['samples']:
        w = s['values'][0]; total += w
        st = s['stack']; leaf = st[-1]
        if len(st) >= 2 and st[-2][0] == 'runner':
            m1 = re.fullmatch(r'f_(\d+)', leaf[0]); m2 = re.fullmatch(r'/gen/file_(\d+)\.py', leaf[1])
            if m1 and m2:
                i, j = int(m1.group(1)), int(m2.group(1))
                exp = {'last': 3 + i % 50, 'first': 1, 'none': 0}[mode]
                if i == j and leaf[2] == exp:
                    c['consistent ' + ('even' if i % 2 == 0 else 'ODD (misattributed: odd codes burn ~0 CPU)')] += w
                else:
                    c['INCONSISTENT'] += w; bad[(leaf[0], leaf[1], leaf[2])] += w
            else:
                c['GARBAGE'] += w; bad[tuple(leaf)] += w
        else:
            c[' ; '.join('%s(%s:%d)' % tuple(f) for f in st[-2:])[:150]] += w
for k, v in c.most_common(15): print('%8.0fms %s' % (v / 1e6, k))
print('inconsistent/garbage examples:')
for k, v in bad.most_common(10): print('  %6.0fms %r' % (v / 1e6, k))
print('total %.0fms' % (total / 1e6))
