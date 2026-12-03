import os, sys, signal, time
prof = sys.argv[1]; which = sys.argv[2]
if prof != 'none':
    import pyroscope
    pyroscope.configure(app_name='x', server_address='http://127.0.0.1:1', sample_rate=100,
        cpu_implementation=pyroscope.ProfilerImplementation.Signal,
        signal_timer={'ctimer': pyroscope.SignalTimer.CTimer, 'itimer': pyroscope.SignalTimer.ITimer}[prof.split('-')[1]])
n = 0
def handler(s, f):
    global n; n += 1
sig, it = (signal.SIGALRM, signal.ITIMER_REAL) if which == 'real' else (signal.SIGVTALRM, signal.ITIMER_VIRTUAL)
signal.signal(sig, handler)
signal.setitimer(it, 0.004, 0.004)
t0 = time.thread_time(); w0 = time.time()
x = 0
while time.thread_time() - t0 < 2.0: x += 1
signal.setitimer(it, 0)
print(prof, which, 'handler calls', n, 'cpu', round(time.thread_time() - t0, 2), 'wall', round(time.time() - w0, 2), 'expected ~500')
