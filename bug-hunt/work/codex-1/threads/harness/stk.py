# stk.py STACK DEPTH [prof]: C-recursion (via map/list) to DEPTH in a thread with a small stack, burning CPU at the bottom
import os, sys, threading, time
S, DEP = int(sys.argv[1]), int(sys.argv[2]); PROF = len(sys.argv) > 3
sys.setrecursionlimit(100000)
if PROF:
    import pyroscope
    pyroscope.configure(application_name="x", server_address="http://127.0.0.1:1",
        cpu_implementation=pyroscope.ProfilerImplementation.Signal,
        signal_timer=getattr(pyroscope.SignalTimer, os.environ.get("TIMER", "CTimer")), sample_rate=int(os.environ.get("RATE", "10000")))
def bottom():
    end = time.time() + float(os.environ.get("SECS", "2")); s = 0
    while time.time() < end:
        for i in range(1000): s += i
    return s
def rec(n):
    if n == 0: return bottom()
    return list(map(rec, [n - 1]))[0]
threading.stack_size(S)
r = []
t = threading.Thread(target=lambda: r.append(rec(DEP))); t.start(); t.join()
print("OK", S, DEP, bool(r)); sys.exit(0 if r else 3)
