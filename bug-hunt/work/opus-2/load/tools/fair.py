"""N GIL-free threads (hashlib on 8 MiB), each through its own function h_i; optional sleeper-then-burner thread.
Per-thread profiled weight vs per-thread CPU."""
import hashlib, json, os, threading, time
import pyroscope
PORT = os.environ["PORT"]; N = int(os.environ.get("N", "12")); DUR = float(os.environ.get("DUR", "8"))
RATE = int(os.environ.get("RATE", "100")); TIMER = os.environ.get("TIMER", "itimer"); IMPL = os.environ.get("IMPL", "signal")
BUF = b"x" * (8 << 20); ns = {"hashlib": hashlib, "BUF": BUF}; cpu = {}; stop = threading.Event()
for i in range(N):
    exec(f"def leaf_{i}():\n    hashlib.sha256(BUF).digest()\n", ns)
def run(i):
    f = ns[f"leaf_{i}"]; t0 = time.thread_time()
    while not stop.is_set(): f()
    cpu[f"leaf_{i}"] = time.thread_time() - t0
kw = dict(application_name="fair", server_address=f"http://127.0.0.1:{PORT}", sample_rate=RATE, upload_interval=60)
if IMPL == "signal":
    kw.update(cpu_implementation=pyroscope.ProfilerImplementation.Signal,
              signal_timer=pyroscope.SignalTimer.CTimer if TIMER == "ctimer" else pyroscope.SignalTimer.ITimer)
assert pyroscope.configure(**kw)
ts = [threading.Thread(target=run, args=(i,)) for i in range(N)]
for t in ts: t.start()
time.sleep(DUR); stop.set()
for t in ts: t.join()
pyroscope.shutdown()
json.dump(cpu, open(os.environ["OUT"], "w"))
