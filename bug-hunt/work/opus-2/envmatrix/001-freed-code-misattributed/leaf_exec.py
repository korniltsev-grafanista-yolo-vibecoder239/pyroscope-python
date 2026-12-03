# The exec'd module code itself is the leaf: each snippet spins SPIN s at module level in file <leaf_i>, then is freed.
import os, sys, time
import pyroscope
IMPL = os.environ.get("IMPL", "Signal")
kw = dict(application_name="freed-code", server_address=os.environ["SERVER"], sample_rate=int(os.environ.get("RATE", "100")),
          upload_interval=60, tags={"run": os.environ["RUN_ID"]})
if IMPL == "Signal":
    kw.update(cpu_implementation=pyroscope.ProfilerImplementation.Signal, signal_timer=getattr(pyroscope.SignalTimer, os.environ.get("TIMER", "CTimer")))
print("configure", pyroscope.configure(**kw), flush=True)
N = int(sys.argv[1]); SPIN = float(sys.argv[2])
for i in range(N):
    src = "import time\n" + "\n" * (i % 7) + "end = time.monotonic() + %r\nx = 0\nwhile time.monotonic() < end:\n    x += 1\n" % SPIN
    exec(compile(src, "<leaf_%d>" % i, "exec"), {})
print("shutdown", pyroscope.shutdown(), flush=True)
