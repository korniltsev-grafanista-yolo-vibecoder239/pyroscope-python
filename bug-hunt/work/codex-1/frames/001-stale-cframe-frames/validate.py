"""Validate every sampled stack of churn.py against its call grammar. usage: validate.py CAPDIR"""
import sys, os, collections
sys.path.insert(0, os.path.expanduser('~/signal-bug-hunt/artifacts/harness'))
import pb
W = '/w/churn.py'
ANY_GC = {'__del__', 'gfin', 'wr_cb', 'gc_cb'}
P = {  # child -> allowed parents (short names)
 'main': {'<module>', 'worker'},
 'leaf': {'k_sorted','k_map','k_reduce','gen_inner','gen_t','cleanup','__del__','__hash__','__eq__','c_rec','gfin','wr_cb','mat_inner','phase_eg'},
 'k_sorted': {'phase_sorted'}, 'k_map': {'phase_map'}, 'k_reduce': {'phase_reduce'},
 'gen_outer': {'phase_gen'}, 'gen_inner': {'gen_outer'}, 'gen_t': {'phase_genthrow'},
 'rec_exc': {'phase_exc','rec_exc'}, 'boom': {'rec_exc'}, 'cleanup': {'rec_exc'},
 'rec_inf': {'phase_recerr','rec_inf'}, '__hash__': {'phase_hash'}, '__eq__': {'phase_hash'},
 'c_rec': {'phase_crec','c_rec'}, 'qcmp': {'phase_qsort'}, 'mat_inner': {'phase_frames'},
}
def short(n): return n.rsplit('.', 1)[-1]
def check(stack):
    # stack: root-to-leaf [(func, file, line)]
    if not stack: return 'empty'
    if len(stack) == 1 and stack[0][0].startswith('['): return 'dropped:' + stack[0][0]
    i = 0
    while i < len(stack) and stack[i][1] != W: i += 1
    if i == len(stack): return 'nonw'  # only foreign frames (threading bootstrap, sdk)
    if i > 0 and short(stack[i][0]) != 'worker': return 'BAD root %s under foreign' % stack[i][0]
    if i == 0 and stack[0][0] != '<module>': return 'BAD root %s' % stack[0][0]
    for j in range(i + 1, len(stack)):
        par, ch = stack[j - 1], stack[j]
        if ch[1] != W:
            if par[0] == '<module>': return 'ok'
            return 'BAD foreign child %s under %s' % (ch[0], par[0])
        c, p = short(ch[0]), short(par[0])
        if c.startswith('phase_'):
            ok = p == 'main'
        elif c in ANY_GC: ok = True
        elif c in P: ok = p in P[c]
        else: ok = False
        if not ok: return 'BAD edge %s -> %s' % (par[0], ch[0])
    return 'ok'
tot = collections.Counter(); bad = collections.Counter(); badstacks = collections.Counter()
for d in sys.argv[1:]:
    for n in sorted(os.listdir(d)):
        if not n.endswith('.pprof'): continue
        p = pb.parse_pprof(open(os.path.join(d, n), 'rb').read())
        for s in p['samples']:
            v = s['values'][0] if s['values'] else 0
            r = check(s['stack'])
            k = r.split(' ')[0] if not r.startswith('dropped') else r
            tot[k] += v
            if r.startswith('BAD'):
                bad[r] += v
                badstacks[' ; '.join('%s(%s:%d)' % (f, os.path.basename(fi), l) for f, fi, l in s['stack'])] += v
g = sum(tot.values()) or 1
for k, v in tot.most_common(): print('%-40s %6.2f%% %d' % (k, 100 * v / g, v))
for k, v in bad.most_common(20): print('  ', v, k)
for k, v in badstacks.most_common(8): print('  STACK', v, k[:900])
print('BAD_TOTAL', sum(bad.values()), 'of', g)
