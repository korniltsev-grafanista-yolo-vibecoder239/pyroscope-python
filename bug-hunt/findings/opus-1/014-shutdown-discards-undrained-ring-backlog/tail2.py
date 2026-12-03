"""Shutdown while busy: THREADS threads burn in busy_burn continuously; main sleeps STEADY s, sums the workers' CPU clocks
(pthread_getcpuclockid) and immediately calls pyroscope.shutdown(); workers stop after shutdown returns.
STOP_FIRST=1 (control): main stops and joins the workers, sums their CPU, sleeps 0.5 s, then calls shutdown().
Expect: busy_burn weight + [dropped: ...] ~= the workers' CPU counted up to the shutdown() call (minus <= ~1 period/thread)."""
import os, sys, time, json, threading, hashlib
import pyroscope
TIMER = os.environ.get("TIMER", "CTimer"); IMPL = os.environ.get("IMPL", "Signal"); RATE = int(os.environ.get("RATE", "100"))
THREADS = int(os.environ.get("THREADS", "1")); STEADY = float(os.environ.get("STEADY", "2")); STOP_FIRST = os.environ.get("STOP_FIRST") == "1"
KIND = os.environ.get("KIND", "py"); DEPTH = int(os.environ.get("DEPTH", "0")); RESULT = os.environ.get("RESULT", "/out/result.json")
BUF = os.urandom(1 << 20); stop = [False]; started = threading.Barrier(THREADS + 1)
lock = threading.Lock(); burned = [0]
def busy_burn():
    started.wait(); t0 = time.thread_time_ns()
    if KIND == "sha":
        while not stop[0]: hashlib.sha256(BUF).digest()
    else:
        x = 0
        while not stop[0]:
            for i in range(200): x += i
    with lock: burned[0] += time.thread_time_ns() - t0
def deep(n): return deep(n - 1) if n > 0 else busy_burn()
assert pyroscope.configure(application_name="tail2", server_address="http://127.0.0.1:4040", sample_rate=RATE, upload_interval=60, gil_only=os.environ.get("GIL_ONLY", "1") == "1",
    cpu_implementation=getattr(pyroscope.ProfilerImplementation, IMPL), signal_timer=getattr(pyroscope.SignalTimer, TIMER))
ths = [threading.Thread(target=deep, args=(DEPTH,)) for _ in range(THREADS)]
for t in ths: t.start()
clk = [time.pthread_getcpuclockid(t.ident) for t in ths]
started.wait()
time.sleep(STEADY)
if STOP_FIRST:
    stop[0] = True
    for t in ths: t.join()
    before = burned[0]
    time.sleep(0.5)
    w0 = time.monotonic(); pyroscope.shutdown(); w1 = time.monotonic(); during = 0
else:
    cs = sum(time.clock_gettime_ns(c) for c in clk)
    w0 = time.monotonic(); pyroscope.shutdown(); w1 = time.monotonic()
    ce = sum(time.clock_gettime_ns(c) for c in clk)
    stop[0] = True
    for t in ths: t.join()
    # burned[] counts from the barrier; subtract what was burned after the shutdown() call started
    before = burned[0] - (ce - cs) - 0
    during = ce - cs
    # CPU burned after shutdown() returned until stop is negligible (a few us) and is counted in burned[]; ignore it
json.dump({"busy_burn": {"kind": "busy", "cpu_ns": before, "cpu_during_shutdown_ns": during, "shutdown_s": w1 - w0},
    "_process": {"cpu_ns": 0, "wall_ns": 0, "py": sys.version, "timer": TIMER, "rate": RATE, "impl": IMPL,
    "spec": ["tail2", KIND, "threads=%d" % THREADS, "depth=%d" % DEPTH, "stop_first=%d" % STOP_FIRST], "upload": 60}}, open(RESULT, "w"), indent=1)
