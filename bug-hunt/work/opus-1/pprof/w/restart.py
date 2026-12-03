import os, sys, time, threading, hashlib
sys.path.insert(0, "/h2")
from common import start, stop, burn_until
NT = int(os.environ.get("NT", "12")); T1 = float(os.environ.get("T1", "6"))
buf = b"x" * (1 << 20)
def session1_worker(deadline):
    while time.time() < deadline:
        hashlib.sha256(buf).digest()
def session2_fn(deadline):
    return burn_until(deadline)
start(application_name="s1")
d = time.time() + T1
ts = [threading.Thread(target=session1_worker, args=(d,)) for _ in range(NT)]
[t.start() for t in ts]; [t.join() for t in ts]
stop()
print("session1 stopped", flush=True)
time.sleep(float(os.environ.get("GAP", "1")))
start(application_name="s2")
session2_fn(time.time() + 2.0)
stop()
print("session2 stopped", flush=True)
