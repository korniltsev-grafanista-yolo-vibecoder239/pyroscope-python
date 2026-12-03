"""N threads, each with its own leaf function, started right before the first configure() (CTimer).
Reports per-thread CPU so the analyzer can find threads that never got a timer."""
import json, os, sys, threading, time
import logging, pyroscope
if os.environ.get("LOG"): logging.basicConfig(level=logging.DEBUG)
PORT = os.environ["PORT"]; N = int(os.environ.get("N", "50")); DUR = float(os.environ.get("DUR", "3"))
if os.environ.get("SWITCH"): sys.setswitchinterval(float(os.environ["SWITCH"]))
stop_at = 0
cpu = {}
stop_ev = threading.Event()
ns = {}
for i in range(N):
    exec(f"def leaf_{i}(n):\n    x = 0\n    for j in range(n): x += j * j\n", ns)
def run(i):
    leaf = ns[f"leaf_{i}"]; t0 = time.thread_time()
    while time.monotonic() < stop_at: leaf(5000)
    while not stop_ev.is_set(): leaf(5000)
    cpu[f"leaf_{i}"] = time.thread_time() - t0
ts = [threading.Thread(target=run, args=(i,)) for i in range(N)]
for t in ts: t.start()
assert pyroscope.configure(application_name="race", server_address=f"http://127.0.0.1:{PORT}", sample_rate=100,
    upload_interval=int(os.environ.get("UPLOAD", "60")), enable_logging=bool(os.environ.get("LOG")), cpu_implementation=pyroscope.ProfilerImplementation.Signal, signal_timer=pyroscope.SignalTimer.CTimer)
time.sleep(DUR); stop_ev.set()
for t in ts: t.join()
pyroscope.shutdown()
json.dump(cpu, open(os.environ["OUT"], "w"))
