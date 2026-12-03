"""Code-object address reuse vs deferred resolution.
hot threads: compile a fresh function hot_<n>, run it ~HOT_MS of CPU, drop it (its code object is freed).
cold threads: keep compiling functions cold_<n> that are NEVER called, then drop them (reuse the freed memory).
Any sampled frame named cold_<n> is a misattributed sample. Optional HASH threads add drain backlog."""
import hashlib, json, os, threading, time
import pyroscope
PORT = os.environ["PORT"]; DUR = float(os.environ.get("DUR", "8")); HOT_MS = float(os.environ.get("HOT_MS", "2"))
RATE = int(os.environ.get("RATE", "100")); NHASH = int(os.environ.get("HASH", "0")); NHOT = int(os.environ.get("HOT", "2"))
NCOLD = int(os.environ.get("COLD", "2"))
stop = threading.Event(); cnt = {"hot": 0, "cold": 0}
SRC = "def {name}(end):\n    x = 0\n    while _tt() < end:\n        for i in range(200): x += i\n    return x\n"
def hot_loop(k):
    n = 0
    while not stop.is_set():
        ns = {"_tt": time.thread_time}; exec(SRC.format(name=f"hot_{k}_{n}"), ns)
        ns[f"hot_{k}_{n}"](time.thread_time() + HOT_MS / 1000); del ns; n += 1
    cnt["hot"] += n
def cold_loop(k):
    n = 0
    while not stop.is_set():
        ns = {"_tt": time.thread_time}; exec(SRC.format(name=f"cold_{k}_{n}"), ns); del ns; n += 1
    cnt["cold"] += n
BUF = b"x" * (8 << 20)
def hash_loop():
    while not stop.is_set(): hashlib.sha256(BUF).digest()
kw = dict(application_name="reuse", server_address=f"http://127.0.0.1:{PORT}", sample_rate=RATE, upload_interval=60)
if os.environ.get("IMPL", "signal") == "signal":
    kw.update(cpu_implementation=pyroscope.ProfilerImplementation.Signal,
              signal_timer=pyroscope.SignalTimer.CTimer if os.environ.get("TIMER", "ctimer") == "ctimer" else pyroscope.SignalTimer.ITimer)
assert pyroscope.configure(**kw)
ts = [threading.Thread(target=hot_loop, args=(i,)) for i in range(NHOT)] + [threading.Thread(target=cold_loop, args=(i,)) for i in range(NCOLD)] + [threading.Thread(target=hash_loop) for _ in range(NHASH)]
for t in ts: t.start()
time.sleep(DUR); stop.set()
for t in ts: t.join()
time.sleep(float(os.environ.get("TAIL", "2")))
pyroscope.shutdown()
json.dump(cnt, open(os.environ["OUT"], "w")); print(cnt)
