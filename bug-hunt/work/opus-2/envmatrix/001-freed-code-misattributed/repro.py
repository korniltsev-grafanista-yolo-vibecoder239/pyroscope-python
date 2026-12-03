# repro.py SCENARIO N SPIN : runs short-lived code objects under the Signal profiler.
#  exec:   exec(compile(src_i)) N times; the module code object of each exec is freed when exec returns.
#  import: imports N generated modules; each module's <module> code object is freed after the import.
# Each piece of code spins SPIN seconds of CPU inside spin_<i>, called from outer_<i>, called at module level.
import os, sys, time, tempfile
import pyroscope
SCEN, N, SPIN = sys.argv[1], int(sys.argv[2]), float(sys.argv[3])
TIMER = os.environ.get("TIMER", "CTimer"); IMPL = os.environ.get("IMPL", "Signal")
kw = dict(application_name="freed-code", server_address=os.environ["SERVER"], sample_rate=int(os.environ.get("RATE", "100")),
          upload_interval=60, tags={"run": os.environ["RUN_ID"]})
if IMPL == "Signal":
    kw.update(cpu_implementation=pyroscope.ProfilerImplementation.Signal, signal_timer=getattr(pyroscope.SignalTimer, TIMER))
SRC = '''import time
def spin_{i}(deadline):
    x = 0
    while time.monotonic() < deadline:
        x += 1
def outer_{i}(deadline):
    spin_{i}(deadline)
outer_{i}(time.monotonic() + {spin})
'''
# line numbers in SRC: spin body 4-5, outer call 7, module-level call 8
if SCEN == "import":
    d = tempfile.mkdtemp()
    for i in range(N):
        with open(os.path.join(d, f"gen_mod_{i}.py"), "w") as f:
            f.write(SRC.format(i=i, spin=SPIN))
    sys.path.insert(0, d)
    sys.dont_write_bytecode = True
print("configure", pyroscope.configure(**kw), flush=True)
import importlib
KEEP = []  # KEEP=1: keep every compiled module code object alive (causal check: no address reuse -> no misattribution)
for i in range(N):
    if SCEN == "exec":
        code = compile(SRC.format(i=i, spin=SPIN), f"<gen_{i}>", "exec")
        if os.environ.get("KEEP") == "1":
            KEEP.append(code)
        exec(code, {"__name__": "gen"})
        del code
    else:
        importlib.import_module(f"gen_mod_{i}")
print("shutdown", pyroscope.shutdown(), flush=True)
