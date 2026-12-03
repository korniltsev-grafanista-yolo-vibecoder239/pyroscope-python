"""Compile, run briefly (~2ms CPU for even i, ~0 for odd i; below the 10 ms drain period) and free code objects in a loop.
Each code object i has co_name f_<i>, co_filename /gen/file_<i>.py and its hot line at 3 + i % 50,
so every sample can be checked for self-consistency. usage: freed.py SECONDS [MS_PER_CODE]"""
import sys, time, gc, pyroenv
clk = time.thread_time
secs = float(sys.argv[1]); per = float(sys.argv[2]) / 1000 if len(sys.argv) > 2 else 0.002
def runner(i):
    src = 'def f_%d(end):\n    x = 1\n' % i + '\n' * (i % 50) + '    while clk() < end: pass\n'
    g = {'clk': clk}
    exec(compile(src, '/gen/file_%d.py' % i, 'exec'), g)
    g['f_%d' % i](clk() + (per if i % 2 == 0 else 0))
pyroenv.start()
stop = clk() + secs
i = 0
while clk() < stop:
    runner(i)
    i += 1
pyroenv.stop()
print('codes', i)
