# Restart-in-place: generation 0 profiles with ITimer and re-execs itself; generation 1 configures pyroscope at import time.
import os, sys, time
gen = int(sys.argv[2]) if len(sys.argv) > 2 else 0
timer = sys.argv[1]
import pyroscope
pyroscope.configure(app_name='x', server_address='http://127.0.0.1:1', sample_rate=100,
    cpu_implementation=pyroscope.ProfilerImplementation.Signal,
    signal_timer={'ctimer': pyroscope.SignalTimer.CTimer, 'itimer': pyroscope.SignalTimer.ITimer}[timer])
print('generation', gen, 'configured', flush=True)
t = time.process_time()
while time.process_time() - t < 0.3: pass
if gen == 0:
    os.execv(sys.executable, [sys.executable] + [sys.argv[0], timer, '1'])
print('generation 1 finished OK')
