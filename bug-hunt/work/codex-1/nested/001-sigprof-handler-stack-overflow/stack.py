# Small-stack threads doing C-level recursion while SIGPROF lands.
# usage: stack.py KIND STACK_KB DEPTH SECONDS TIMER   (DEPTH=0 -> recurse until RecursionError)
import os, sys, threading, time
kind, skb, depth, secs, timer = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
sys.setrecursionlimit(int(os.environ.get("RECLIMIT", "100000")))
if os.environ.get("NOPROF") != "1":
    import pyroscope
    pyroscope.configure(application_name="x", server_address="http://127.0.0.1:1",
        cpu_implementation=pyroscope.ProfilerImplementation.Signal,
        signal_timer=getattr(pyroscope.SignalTimer, timer), sample_rate=int(os.environ.get("RATE", "10000")))
if os.environ.get("BASELINE_SIG") == "1":
    # Same SIGPROF delivery rate, but CPython's own tiny C signal handler instead of the profiler.
    import signal
    n = [0]
    def onprof(*a): n[0] += 1
    signal.signal(signal.SIGPROF, onprof)
    r = 1.0 / int(os.environ.get("RATE", "10000"))
    signal.setitimer(signal.ITIMER_PROF, r, r)
class R:
    __slots__ = ("c",)
    def __init__(self, c): self.c = c
    def __repr__(self):
        x = 0
        for i in range(20): x += i
        return "R(" + repr(self.c) + ")"
def build(n):
    o = None
    for _ in range(n): o = R(o)
    return o
def viasorted(n):
    if n == 0:
        x = 0
        for i in range(50): x += i
        return x
    return sorted([n], key=lambda v: viasorted(v - 1))[0]
errs = [0]; runs = [0]
def work():
    stop = time.time() + secs
    obj = build(depth) if (kind == "repr" and depth) else None
    while time.time() < stop:
        try:
            if kind == "repr":
                repr(obj if depth else build(200000))
            else:
                viasorted(depth if depth else 10**6)
            runs[0] += 1
        except RecursionError:
            errs[0] += 1
threading.stack_size(skb * 1024)
ths = [threading.Thread(target=work) for _ in range(int(os.environ.get("THREADS", "4")))]
for t in ths: t.start()
for t in ths: t.join()
if os.environ.get("BASELINE_SIG") == "1":
    signal.setitimer(signal.ITIMER_PROF, 0)
    signal.signal(signal.SIGPROF, signal.SIG_IGN)
print("OK runs", runs[0], "recursionerrors", errs[0])
