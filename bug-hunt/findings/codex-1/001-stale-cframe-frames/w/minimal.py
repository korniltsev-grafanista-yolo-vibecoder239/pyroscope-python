# Minimal ASAN reproducer: nested C->Python re-entry (map callback recursion) under 5 kHz signal sampling.
import os, sys, time, pyroscope
def leaf():
    s = 0
    for i in range(5):
        s += i
def c_rec(n):
    if n > 0:
        list(map(c_rec, [n - 1]))
    else:
        leaf()
    return n
timer = {'ctimer': pyroscope.SignalTimer.CTimer, 'itimer': pyroscope.SignalTimer.ITimer}[os.environ.get('TIMER', 'ctimer')]
if os.environ.get('NOPROF') != '1':
    pyroscope.configure(application_name='min', server_address='http://127.0.0.1:1', sample_rate=5000,
                        cpu_implementation=pyroscope.ProfilerImplementation.Signal, signal_timer=timer)
end = time.time() + float(os.environ.get('DUR', '60'))
n = 0
while time.time() < end:
    c_rec(40); n += 1
print('ok loops', n, flush=True)
