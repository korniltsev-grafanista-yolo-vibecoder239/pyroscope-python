# Control for asan_exit.py without fork: the profiled process itself exits via sys.exit while daemon threads run.
import os, sys, time, threading, warnings
warnings.simplefilter('ignore')
import pyroscope
pyroscope.configure(app_name='p', server_address='http://127.0.0.1:9', sample_rate=1000,
                    cpu_implementation=pyroscope.ProfilerImplementation.Signal,
                    signal_timer=getattr(pyroscope.SignalTimer, os.environ.get('TIMER', 'CTimer')))
def rec(n):
    if n == 0:
        return sum(range(500))
    return rec(n - 1)
def busy():
    while True: rec(30)
for t in [threading.Thread(target=busy, daemon=True) for _ in range(4)]: t.start()
time.sleep(0.05 + int(os.environ.get('I', '0')) % 5 * 0.02)
sys.exit(0)
