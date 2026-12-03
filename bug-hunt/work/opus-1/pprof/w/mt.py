# NT threads, thread i runs its own generated stack t{i}_rec x DEPTH -> t{i}_leaf; work = hashlib on 1 MiB (GIL released) or pure python.
# Main thread samples (wall, process CPU) every 20 ms; prints JSON: timeline, per-thread cpu, phase times.
import os, sys, time, json, threading, hashlib
sys.path.insert(0, "/h2")
from common import start, stop
NT = int(os.environ.get("NT", "8")); DEPTH = int(os.environ.get("DEPTH", "50")); DUR = float(os.environ.get("DUR", "3"))
KIND = os.environ.get("KIND", "hash"); PRE = float(os.environ.get("PRE", "1.5")); POST = float(os.environ.get("POST", "2.5"))
buf = b"x" * (1 << 18)
src = []
for i in range(NT):
    if KIND == "hash":
        body = "    while time.time() < d:\n        sha(buf).digest()\n"
    else:
        body = "    x = 0\n    while time.time() < d:\n        x += 1\n"
    src.append(f"def t{i}_leaf(d):\n{body}def t{i}_rec(k, d):\n    if k == 0:\n        return t{i}_leaf(d)\n    return t{i}_rec(k - 1, d)\n")
ns = {"time": time, "sha": hashlib.sha256, "buf": buf}; exec(compile("".join(src), "/gen/mt.py", "exec"), ns)
cpu = {}
def run(i, start_at, d):
    while time.time() < start_at: time.sleep(0.005)
    t0 = time.thread_time(); ns[f"t{i}_rec"](DEPTH, d); cpu[i] = time.thread_time() - t0
start()
timeline = []
t_start = time.time() + PRE; t_end = t_start + DUR
ths = [threading.Thread(target=run, args=(i, t_start, t_end)) for i in range(NT)]
[t.start() for t in ths]
end = t_end + POST
while time.time() < end:
    timeline.append((time.time(), time.process_time())); time.sleep(0.02)
[t.join() for t in ths]
stop()
print(json.dumps({"timeline": timeline, "cpu": cpu, "t_start": t_start, "t_end": t_end}), flush=True)
