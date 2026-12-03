"""usage: subi2.py MODE N   MODE: create | exec_pass | exec_import | main_import"""
import sys, time, pyroenv
from concurrent import interpreters
mode, n = sys.argv[1], int(sys.argv[2])
pyroenv.start()
t0 = time.thread_time()
for i in range(n):
    if mode == 'main_import':
        for m in [k for k in sys.modules if k in ('traceback', 'dataclasses', '_colorize', 'textwrap', 'contextlib', 'linecache', 'tokenize')]:
            del sys.modules[m]
        import traceback
        continue
    it = interpreters.create()
    if mode == 'exec_pass': it.exec('pass')
    if mode == 'exec_import': it.exec('import traceback')
    it.close()
print('cpu', time.thread_time() - t0)
pyroenv.stop()
