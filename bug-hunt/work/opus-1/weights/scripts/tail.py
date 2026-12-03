"""Shutdown tail: THREADS threads burn in steady_burn for STEADY s, then in tail_burn for TAIL_MS ms; main joins them and
calls pyroscope.shutdown() immediately (no sleep). Per-phase thread CPU measured with time.thread_time().
KIND=py (pure python, GIL) or sha (hashlib, GIL released). DEPTH = extra recursion frames above the burn functions.
Expect: steady_burn and tail_burn weights ~= their CPU (plus any [dropped: ...] pseudo-frames)."""
import os, sys, time, json, threading, hashlib
import pyroscope
TIMER = os.environ.get("TIMER", "CTimer"); IMPL = os.environ.get("IMPL", "Signal"); RATE = int(os.environ.get("RATE", "100"))
THREADS = int(os.environ.get("THREADS", "1")); STEADY = float(os.environ.get("STEADY", "1")); TAIL_MS = float(os.environ.get("TAIL_MS", "200"))
KIND = os.environ.get("KIND", "py"); DEPTH = int(os.environ.get("DEPTH", "0")); RESULT = os.environ.get("RESULT", "/out/result.json")
BUF = os.urandom(1 << 20)
def spin(stop):
    if KIND == "sha":
        while time.monotonic() < stop: hashlib.sha256(BUF).digest()
    else:
        x = 0
        while time.monotonic() < stop:
            for i in range(200): x += i
def steady_burn(stop): spin(stop)
def tail_burn(stop): spin(stop)
lock = threading.Lock(); cpu = {"steady_burn": 0, "tail_burn": 0}
def deep(n, f):
    return deep(n - 1, f) if n > 0 else f()
def body(t_switch, t_end):
    def f():
        t0 = time.thread_time(); steady_burn(t_switch); t1 = time.thread_time(); tail_burn(t_end); t2 = time.thread_time()
        with lock:
            cpu["steady_burn"] += int((t1 - t0) * 1e9); cpu["tail_burn"] += int((t2 - t1) * 1e9)
    deep(DEPTH, f)
assert pyroscope.configure(application_name="tail", server_address="http://127.0.0.1:4040", sample_rate=RATE, upload_interval=60,
    cpu_implementation=getattr(pyroscope.ProfilerImplementation, IMPL), signal_timer=getattr(pyroscope.SignalTimer, TIMER))
t_switch = time.monotonic() + STEADY; t_end = t_switch + TAIL_MS / 1000
ths = [threading.Thread(target=body, args=(t_switch, t_end)) for _ in range(THREADS)]
for t in ths: t.start()
for t in ths: t.join()
pyroscope.shutdown()
json.dump({k: {"kind": k, "cpu_ns": v} for k, v in cpu.items()} | {"_process": {"cpu_ns": 0, "wall_ns": 0, "py": sys.version,
    "timer": TIMER, "rate": RATE, "impl": IMPL, "spec": ["tail", KIND, "threads=%d" % THREADS, "depth=%d" % DEPTH, "tail_ms=%s" % TAIL_MS], "upload": 60}},
    open(RESULT, "w"), indent=1)
