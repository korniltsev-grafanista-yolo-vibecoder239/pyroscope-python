# Another in-process sampler (statprof/vmprof/plop style) uses SIGPROF + setitimer(ITIMER_PROF).
import os, sys, time, signal, resource, pyroenv
MODE = os.environ.get('SP', 'before')
HZ = float(os.environ.get('SP_HZ', '1000'))
DUR = float(os.environ.get('SP_DUR', '4'))
hits = 0
def h(sig, frm):
    global hits
    hits += 1
def burn(n):
    x = 0
    for i in range(n):
        x += i
    return x
def work():
    t0 = time.process_time()
    while time.process_time() - t0 < DUR:
        burn(2000)
if MODE == 'before':
    signal.signal(signal.SIGPROF, h)
    signal.setitimer(signal.ITIMER_PROF, 1 / HZ, 1 / HZ)
pyroenv.start()
if MODE == 'after':
    signal.signal(signal.SIGPROF, h)
    signal.setitimer(signal.ITIMER_PROF, 1 / HZ, 1 / HZ)
if MODE == 'disarm':
    signal.setitimer(signal.ITIMER_PROF, 0, 0)   # e.g. another sampler's stop() / cleanup
if MODE == 'itimer_only':
    signal.setitimer(signal.ITIMER_PROF, 1 / HZ, 1 / HZ)
c0 = time.process_time()
work()
c1 = time.process_time()
signal.setitimer(signal.ITIMER_PROF, 0, 0)
pyroenv.stop()
print('MODE', MODE, 'cpu_seconds_in_work %.2f' % (c1 - c0), 'app_handler_hits', hits, flush=True)
