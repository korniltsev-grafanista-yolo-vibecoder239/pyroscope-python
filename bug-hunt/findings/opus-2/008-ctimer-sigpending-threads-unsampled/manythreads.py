# N threading threads spin until a shared deadline; reports per-thread CPU. Profile weight of worker_spin is compared later.
import os, sys, threading, time, json, resource
import pyroscope
N = int(os.environ.get("NTHREADS", "300")); DUR = float(os.environ.get("DUR", "4")); RATE = int(os.environ.get("RATE", "100"))
IMPL = os.environ.get("IMPL", "Signal"); TIMER = os.environ.get("TIMER", "CTimer")
kw = dict(application_name="envmatrix", server_address=os.environ.get("SERVER", "http://127.0.0.1:4041"), sample_rate=RATE,
          upload_interval=int(os.environ.get("UPLOAD", "60")), tags={"run": os.environ.get("RUN_ID", "mt")}, enable_logging=True)
if IMPL != "default":
    kw.update(cpu_implementation=getattr(pyroscope.ProfilerImplementation, IMPL), signal_timer=getattr(pyroscope.SignalTimer, TIMER))
import logging; logging.basicConfig(level=logging.WARNING)
print("sigpending limit", resource.getrlimit(resource.RLIMIT_SIGPENDING), "uid", os.getuid(), flush=True)
print("configure", pyroscope.configure(**kw), flush=True)
cpu = {}
start = threading.Barrier(N + 1)
def worker_spin(i):
    start.wait()
    t0 = time.thread_time(); end = deadline[0]; x = 0
    while time.monotonic() < end:
        x += 1
    cpu[i] = time.thread_time() - t0
deadline = [0]
import types
def named(i):  # per-thread copy of worker_spin with a unique co_name/co_qualname so each thread is visible in the profile
    c = worker_spin.__code__
    c = c.replace(co_name="worker_spin_%d" % i, **({"co_qualname": "worker_spin_%d" % i} if sys.version_info >= (3, 11) else {}))
    return types.FunctionType(c, globals())
ths = [threading.Thread(target=named(i), args=(i,)) for i in range(N)]
for t in ths: t.start()
deadline[0] = time.monotonic() + DUR
start.wait()
for t in ths: t.join()
print("shutdown", pyroscope.shutdown(), flush=True)
json.dump(dict(cpu=sum(cpu.values()), percpu={str(k): v for k, v in cpu.items()}, n=len(cpu), rate=RATE, run=os.environ.get("RUN_ID", "mt")), open(os.environ["OUT_JSON"], "w"))
print("threads", len(cpu), "total cpu %.2f" % sum(cpu.values()), flush=True)
