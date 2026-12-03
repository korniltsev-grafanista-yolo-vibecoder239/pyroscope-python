# Each generation configures CTimer at a high rate, burns CPU, then execs the next generation without shutdown.
import os, sys, time
gen = int(sys.argv[1]); N = int(sys.argv[2]); timer = sys.argv[3]
if gen >= N:
    print('chain finished', gen); sys.exit(0)
import pyroscope
pyroscope.configure(app_name='x', server_address='http://127.0.0.1:1', sample_rate=int(os.environ.get('RATE', '1000')),
    cpu_implementation=pyroscope.ProfilerImplementation.Signal,
    signal_timer={'ctimer': pyroscope.SignalTimer.CTimer, 'itimer': pyroscope.SignalTimer.ITimer}[timer])
t = time.process_time()
while time.process_time() - t < 0.02: pass
os.execv(sys.executable, [sys.executable, sys.argv[0], str(gen + 1), str(N), timer])
