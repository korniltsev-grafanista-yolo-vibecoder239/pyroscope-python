# stackprobe.py : a thread with STACK_KB stack runs KIND at DEPTH, ITER times, optionally under the profiler.
# KIND: json (json.dumps nested lists), repr (repr nested lists), pyrec (plain Python recursion), sortkey (sorted with
# key callback recursing), eq (re-entrant __eq__ recursion). Prints OK / RecursionError counts. Crash = nonzero exit.
import os, sys, threading, time, json
IMPL = os.environ.get("IMPL", "none"); TIMER = os.environ.get("TIMER", "CTimer")
STACK = int(os.environ.get("STACK_KB", "64")) * 1024; KIND = os.environ.get("KIND", "json")
DEPTH = int(os.environ["DEPTH"]); ITER = int(os.environ.get("ITER", "200")); DUR = float(os.environ.get("DUR", "0"))
sys.setrecursionlimit(1_000_000)
if IMPL == "pysignal":
    # control: plain ITIMER_PROF at RATE Hz with CPython's own (C-level trip) signal handler
    import signal
    hits = [0]
    def _h(sig, frm): hits[0] += 1
    signal.signal(signal.SIGPROF, _h)
    signal.setitimer(signal.ITIMER_PROF, 1 / int(os.environ.get("RATE", "5000")), 1 / int(os.environ.get("RATE", "5000")))
elif IMPL == "csignal":
    # control 2: a minimal counting C handler (counthandler.so) on ITIMER_PROF at RATE Hz
    import ctypes
    CH = ctypes.CDLL(os.environ["COUNTHANDLER"])
    assert CH.start(int(os.environ.get("RATE", "5000"))) == 0
elif IMPL != "none":
    import pyroscope
    kw = dict(application_name="sp", server_address=os.environ.get("SERVER", "http://127.0.0.1:4041"), sample_rate=int(os.environ.get("RATE", "5000")), upload_interval=60)
    if IMPL != "default":
        kw.update(cpu_implementation=pyroscope.ProfilerImplementation.Signal, signal_timer=getattr(pyroscope.SignalTimer, TIMER))
    assert pyroscope.configure(**kw)
def nested(d):
    x = []
    for _ in range(d): x = [x]
    return x
def pyrec(n):
    return 0 if n == 0 else pyrec(n - 1) + 1
def sortkey(n):
    return sorted([n], key=lambda v: 0 if v == 0 else sortkey(v - 1))[0]
class E:
    def __init__(self, n): self.n = n
    def __eq__(self, o): return True if self.n == 0 else E(self.n - 1) == o
OBJ = nested(DEPTH) if KIND in ("json", "repr") else None
def op():
    if KIND == "json": json.dumps(OBJ)
    elif KIND == "repr": repr(OBJ)
    elif KIND == "pyrec": pyrec(DEPTH)
    elif KIND == "sortkey": sortkey(DEPTH)
    elif KIND == "eq": E(DEPTH) == 1
res = {}
def worker():
    ok = rec = 0; end = time.monotonic() + DUR
    i = 0
    while i < ITER or time.monotonic() < end:
        try: op(); ok += 1
        except RecursionError: rec += 1
        i += 1
    res.update(ok=ok, rec=rec)
threading.stack_size(STACK)
t = threading.Thread(target=worker); t.start(); t.join()
print("result", res, flush=True)
if IMPL == "pysignal":
    signal.setitimer(signal.ITIMER_PROF, 0, 0); signal.signal(signal.SIGPROF, signal.SIG_IGN); print("python handler calls", hits[0], flush=True)
elif IMPL == "csignal": print("C handler deliveries", CH.stop(), flush=True)
elif IMPL != "none": pyroscope.shutdown()
