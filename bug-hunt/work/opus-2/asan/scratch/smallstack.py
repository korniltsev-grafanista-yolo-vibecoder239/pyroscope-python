import os, sys, threading, time
import pyroscope
PROF = os.environ.get('PROF', '1') == '1'
if PROF:
    assert pyroscope.configure(application_name='x', server_address='http://127.0.0.1:9', upload_interval=60, sample_rate=int(os.environ.get('RATE', '1000')),
                               cpu_implementation=pyroscope.ProfilerImplementation.Signal, signal_timer=getattr(pyroscope.SignalTimer, os.environ.get('SIGNAL_TIMER', 'CTimer')))
sys.setrecursionlimit(1000000)
threading.stack_size(int(os.environ.get('STACK', str(64 * 1024))))
def viac(n):
    # recursion through C (sorted key callback) consumes C stack on every level
    return sorted([n], key=lambda x: viac(x + 1))
def worker():
    end = time.time() + float(os.environ.get('SECS', '10'))
    n = 0
    while time.time() < end:
        try:
            viac(0)
        except RecursionError:
            n += 1
    print('recursion errors', n, flush=True)
ts = [threading.Thread(target=worker) for _ in range(4)]
[t.start() for t in ts]; [t.join() for t in ts]
print('done', flush=True)
