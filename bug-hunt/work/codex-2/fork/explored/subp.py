# Signal profiler at high rate with busy threads; the main thread spawns many subprocesses
# (preexec_fn forces fork+exec through Python's at-fork hooks; also plain Popen / posix_spawn).
import os, sys, time, threading, subprocess, warnings
import pyroenv
warnings.simplefilter('ignore')
stop = False
def busy_worker():
    x = 0
    while not stop: x += 1
pyroenv.start(app_name='parent')
ths = [threading.Thread(target=busy_worker, daemon=True) for _ in range(8)]
for t in ths: t.start()
N = int(os.environ.get('NFORK', '150'))
bad = 0; t0 = time.time()
for i in range(N):
    kind = i % 3
    try:
        if kind == 0:
            r = subprocess.run([sys.executable, '-c', 'import time; t=time.time()+0.02\nwhile time.time()<t: pass'], preexec_fn=lambda: None, timeout=20)
        elif kind == 1:
            r = subprocess.run(['/bin/true'], timeout=20)
        else:
            pid = os.posix_spawn('/bin/true', ['/bin/true'], os.environ)
            _, st = os.waitpid(pid, 0); r = subprocess.CompletedProcess([], os.waitstatus_to_exitcode(st))
        if r.returncode != 0:
            bad += 1; print('iter', i, 'kind', kind, 'rc', r.returncode)
    except subprocess.TimeoutExpired as e:
        bad += 1; print('iter', i, 'kind', kind, 'TIMEOUT')
print('subprocesses=%d bad=%d elapsed=%.1f' % (N, bad, time.time() - t0))
stop = True
for t in ths: t.join()
pyroenv.stop()
