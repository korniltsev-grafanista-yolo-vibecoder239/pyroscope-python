# Worker thread with a small stack repeatedly recurses through C calls until RecursionError, under the profiler.
import os, sys, threading, time
import pyroscope
IMPL = os.environ.get("IMPL", "Signal"); TIMER = os.environ.get("TIMER", "CTimer")
STACK = int(os.environ.get("STACK_KB", "256")) * 1024; DUR = float(os.environ.get("DUR", "5"))
if IMPL != "none":
    kw = dict(application_name="envmatrix", server_address=os.environ.get("SERVER", "http://127.0.0.1:4041"), sample_rate=int(os.environ.get("RATE", "1000")),
              upload_interval=60, tags={"run": os.environ.get("RUN_ID", "ss")})
    if IMPL != "default":
        kw.update(cpu_implementation=getattr(pyroscope.ProfilerImplementation, IMPL), signal_timer=getattr(pyroscope.SignalTimer, TIMER))
    print("configure", pyroscope.configure(**kw), flush=True)
threading.stack_size(STACK)
def f(n):
    return list(map(f, [n + 1]))
res = {}
def worker():
    n = errs = 0
    end = time.monotonic() + DUR
    while time.monotonic() < end:
        try:
            f(0)
        except RecursionError:
            errs += 1
        n += 1
    res["errs"] = errs
th = threading.Thread(target=worker); th.start(); th.join()
print("recursion errors", res, flush=True)
if IMPL != "none": print("shutdown", pyroscope.shutdown())
