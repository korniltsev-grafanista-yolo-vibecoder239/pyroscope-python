"""usage: check_b23.py OUTDIR MODE(last|first) PYVER -> compares the 8 expected stacks (complete) and weights."""
import sys, os, collections
sys.path.insert(0, os.path.expanduser('~/signal-bug-hunt/artifacts/harness')); import pb
d, mode, ver = sys.argv[1], sys.argv[2], sys.argv[3]
fl = 'fl.qual' if ver != '3.10' else 'fl_name'
M, F = '/w/b23.py', '/swapped/fl.py'
# (name, file, last line, first line)
mod = lambda l: ('<module>', M, l, 1)
exp = {
 'interrupted2':        ([mod(52), ('interrupted2', M, 25, 22)], 1.0),  # 2 s deadline includes the 1 s handler
 'interrupted2;usr1':   ([mod(52), ('interrupted2', M, 25, 22), ('usr1', M, 14, 11)], 1.0),
 'nested':              ([mod(53), ('nested', M, 30, 27)], 2.0),
 'nested;alrm':         ([mod(53), ('nested', M, 30, 27), ('alrm', M, 20, 16)], 1.0),
 'nested;alrm;usr1':    ([mod(53), ('nested', M, 30, 27), ('alrm', M, 20, 16), ('usr1', M, 14, 11)], 1.0),
 'replaced_code':       ([mod(58), ('call_target', M, 37, 36), (fl, F, 5003, 5000)], 1.0),
 'swap_running_old':    ([mod(59), ('swapper', M, 43, 39)], 1.0),
 'swap_next_call_new':  ([mod(60), ('replacement', M, 47, 44)], 1.0),
}
obs = collections.Counter()
for n in os.listdir(d + '/cap'):
    if n.endswith('.pprof'):
        for s in pb.parse_pprof(open(os.path.join(d, 'cap', n), 'rb').read())['samples']:
            obs[tuple(map(tuple, s['stack']))] += s['values'][0]
conv = lambda st: tuple((n, f, l if mode == 'last' else fl_) for n, f, l, fl_ in st)
ws = {k: obs.get(conv(st), 0) / 1e9 / sec for k, (st, sec) in exp.items()}
norm = sorted(ws.values())[len(ws) // 2] or 1
bad = [k for k, w in ws.items() if not 0.7 <= w / norm <= 1.3]
matched = sum(obs.get(conv(st), 0) for st, _ in exp.values()) / max(sum(obs.values()), 1)
print('%-40s matched %.1f%%  norm %.2f  BAD: %s' % (os.path.basename(d), 100 * matched, norm, ' '.join('%s(%.2f)' % (k, ws[k] / norm) for k in bad) or '-'))
