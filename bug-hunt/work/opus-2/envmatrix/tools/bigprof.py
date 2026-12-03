# K distinct functions (unique co_name via code.replace), each spins SLICE s; many distinct stacks per upload window.
import os, sys, time, json, types
import pyroscope
K = int(os.environ.get("K", "5000")); SLICE = float(os.environ.get("SLICE", "0.002")); RATE = int(os.environ.get("RATE", "1000"))
IMPL = os.environ.get("IMPL", "Signal"); RUN = os.environ.get("RUN_ID", "big")
kw = dict(application_name="envmatrix", server_address=os.environ["SERVER"], sample_rate=RATE,
          upload_interval=int(os.environ.get("UPLOAD", "2")), tags={"run": RUN}, enable_logging=True)
if IMPL != "default":
    kw.update(cpu_implementation=pyroscope.ProfilerImplementation.Signal, signal_timer=getattr(pyroscope.SignalTimer, os.environ.get("TIMER", "CTimer")))
print("configure", pyroscope.configure(**kw), flush=True)
def leaf(end):
    while time.monotonic() < end:
        pass
def mid(f, end):
    f(end)
fns = []
for i in range(K):
    c = leaf.__code__.replace(co_name="leaf_%d" % i, co_qualname="leaf_%d" % i)
    m = mid.__code__.replace(co_name="mid_%d" % (i % 97), co_qualname="mid_%d" % (i % 97))
    fns.append((types.FunctionType(c, globals()), types.FunctionType(m, globals())))
t0 = time.thread_time()
for f, m in fns:
    m(f, time.monotonic() + SLICE)
cpu = time.thread_time() - t0
print("shutdown", pyroscope.shutdown(), flush=True)
json.dump(dict(cpu=cpu, rate=RATE, run=RUN, k=K), open(os.environ["OUT_JSON"], "w"))
