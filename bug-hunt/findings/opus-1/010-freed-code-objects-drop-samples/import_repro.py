"""Realistic case: CPU spent in module bodies during imports (application startup). Writes N modules whose
top-level body burns ~3 ms CPU on one known line (line 3), imports them all, and reports.
The <module> code object of an imported module is freed right after its body finishes."""
import sys, os, time, importlib, pyroenv
D = '/tmp/impmods'; os.makedirs(D, exist_ok=True); sys.path.insert(0, D)
N = 600
pad = ''.join('def f%d(a, b=%d):\n    return a + b * %d\n' % (i, i, i) for i in range(40))
for i in range(N):
    with open('%s/startup_mod_%d.py' % (D, i), 'w') as f:
        f.write('import time\nend = time.thread_time() + 0.003\nwhile time.thread_time() < end: pass\n' + pad)
importlib.invalidate_caches()
for i in range(N):  # byte-compile first so the profiled phase is module-body execution only
    __import__('startup_mod_%d' % i); del sys.modules['startup_mod_%d' % i]
pyroenv.start()
t = time.thread_time()
for i in range(N):
    importlib.import_module('startup_mod_%d' % i)
print('import phase cpu %.2fs' % (time.thread_time() - t))
pyroenv.stop()
