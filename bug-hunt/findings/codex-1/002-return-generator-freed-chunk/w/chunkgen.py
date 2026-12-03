# Generator function frames landing at a CPython data-stack chunk base: RETURN_GENERATOR pops (frees) the chunk
# before tstate->(cframe->)current_frame is moved to the caller.
import os, sys, time, pyroscope
def genf(a, b, c, d, e, f, g, h):
    yield a
def at_depth(n):
    if n:
        return at_depth(n - 1)
    for _ in range(200):
        genf(1, 2, 3, 4, 5, 6, 7, 8)
    return 0
timer = {'ctimer': pyroscope.SignalTimer.CTimer, 'itimer': pyroscope.SignalTimer.ITimer}[os.environ.get('TIMER', 'ctimer')]
if os.environ.get('NOPROF') != '1':
    pyroscope.configure(application_name='chunk', server_address=os.environ.get('SRV', 'http://127.0.0.1:1'), sample_rate=int(os.environ.get('RATE', '5000')),
                        cpu_implementation=pyroscope.ProfilerImplementation.Signal, signal_timer=timer, upload_interval=2)
sys.setrecursionlimit(5000)
end = time.time() + float(os.environ.get('DUR', '40'))
n = 0
while time.time() < end:
    for d in range(0, 700):
        at_depth(d)
    n += 1
print('ok loops', n, flush=True)
if os.environ.get('NOPROF') != '1':
    pyroscope.shutdown()
