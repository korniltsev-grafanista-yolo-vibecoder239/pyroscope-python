"""usage: repro.py SIZE KEEP  (SIZE small|large, KEEP 0|1)
Repeatedly compiles a fresh code object (module body), runs it for ~3 ms of CPU on one known line, then
either drops it (KEEP=0, freed right away, like a module body after import or an exec'd snippet) or keeps a
reference (KEEP=1). 3 s CPU total. 'large' pads the code with 300 dead statements so the code object is
larger than pymalloc's 512-byte limit (allocated with malloc)."""
import sys, time, pyroenv
clk = time.thread_time
size, keep = sys.argv[1], sys.argv[2] == '1'
pad = ''.join('if end < 0: x%d = %d\n' % (i, i) for i in range(300)) if size == 'large' else ''
kept = []
def run(i):
    src = 'end = clk() + 0.003\n' + pad + 'while clk() < end: pass\n'
    code = compile(src, '/gen/snippet_%d.py' % (i % 10), 'exec')
    exec(code, {'clk': clk})
    if keep:
        kept.append(code)
pyroenv.start()
stop = clk() + 3
i = 0
while clk() < stop:
    run(i)
    i += 1
pyroenv.stop()
print('snippets', i, 'code object size', sys.getsizeof(compile('end = clk() + 0.003\n' + pad + 'while clk() < end: pass\n', 'x', 'exec')))
