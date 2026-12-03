# ASAN: parent samples with Signal at 1000 Hz and forks repeatedly. Each child (never configures) starts threads
# doing deep recursion, so the parent's leaked CTimer session samples them inside the child.
import os, sys, time, threading, warnings, signal
warnings.simplefilter('ignore')
import pyroscope
pyroscope.configure(app_name='p', server_address='http://127.0.0.1:9', sample_rate=1000,
                    cpu_implementation=pyroscope.ProfilerImplementation.Signal,
                    signal_timer=getattr(pyroscope.SignalTimer, os.environ.get('TIMER', 'CTimer')))
stop = False
def rec(n):
    if n == 0:
        x = 0
        for i in range(2000): x += i
        return x
    return rec(n - 1)
def busy():
    while not stop: rec(40)
def child_busy(t_end):
    while time.time() < t_end: rec(60)
ths = [threading.Thread(target=busy, daemon=True) for _ in range(4)]
for t in ths: t.start()
bad = 0
N = int(os.environ.get('NFORK', '30'))
for i in range(N):
    pid = os.fork()
    if pid == 0:
        t_end = time.time() + 0.5
        cts = [threading.Thread(target=child_busy, args=(t_end,)) for _ in range(6)]
        for t in cts: t.start()
        child_busy(t_end)
        for t in cts: t.join()
        os._exit(0)
    _, st = os.waitpid(pid, 0)
    if st: bad += 1; print('child', i, 'status', hex(st), flush=True)
print('forks', N, 'bad', bad, flush=True)
stop = True
for t in ths: t.join()
pyroscope.shutdown()
