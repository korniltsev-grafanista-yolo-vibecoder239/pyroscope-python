# NT threads, each loops: burn BURST_US of CPU in t{i}_work, then sleep SLEEP_MS. Prints per-thread CPU (thread_time) as JSON.
import os, sys, time, json, threading
sys.path.insert(0, "/h2")
from common import start, stop
NT = int(os.environ.get("NT", "4")); DUR = float(os.environ.get("DUR", "6"))
BURST = float(os.environ.get("BURST_US", "200")) / 1e6; SLEEP = float(os.environ.get("SLEEP_MS", "5")) / 1e3
src = "".join(f"def t{i}_work(b):\n    t = time.thread_time() + b\n    while time.thread_time() < t:\n        pass\n" for i in range(NT))
ns = {"time": time}; exec(compile(src, "/gen/bursty.py", "exec"), ns)
cpu = {}; calls = {}
def run(i, d):
    w = ns[f"t{i}_work"]; t0 = time.thread_time(); n = 0
    while time.time() < d:
        w(BURST)
        time.sleep(SLEEP)
        n += 1
    cpu[i] = time.thread_time() - t0; calls[i] = n
start()
d = time.time() + DUR
ths = [threading.Thread(target=run, args=(i, d)) for i in range(NT)]
p0 = time.process_time()
[t.start() for t in ths]; [t.join() for t in ths]
pc = time.process_time() - p0
time.sleep(1.2)
stop()
print(json.dumps({"cpu": cpu, "process_cpu": pc, "work_cpu": sum(calls.values()) * BURST}), flush=True)
