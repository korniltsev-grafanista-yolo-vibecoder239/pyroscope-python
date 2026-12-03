"""Worker blocks all signals (pthread_sigmask) and burns CPU in masked_leaf; a control worker burns in free_leaf;
main thread waits in Thread.join (off CPU). Expected: masked_leaf CPU attributed to masked_leaf (or reported missing),
never to the main thread's join stack."""
import json, os, signal, threading, time
import pyroscope
PORT = os.environ["PORT"]; DUR = float(os.environ.get("DUR", "5")); TIMER = os.environ.get("TIMER", "itimer")
IMPL = os.environ.get("IMPL", "signal"); res = {}
def masked_leaf(n):
    x = 0
    for i in range(n): x += i * i
def free_leaf(n):
    x = 0
    for i in range(n): x += i * i
def masked():
    signal.pthread_sigmask(signal.SIG_BLOCK, signal.valid_signals())
    t0 = time.thread_time(); end = time.monotonic() + DUR
    while time.monotonic() < end: masked_leaf(20000)
    res["masked"] = time.thread_time() - t0
def free():
    t0 = time.thread_time(); end = time.monotonic() + DUR
    while time.monotonic() < end: free_leaf(20000)
    res["free"] = time.thread_time() - t0
kw = dict(application_name="mask", server_address=f"http://127.0.0.1:{PORT}", sample_rate=100, upload_interval=60)
if IMPL == "signal":
    kw.update(cpu_implementation=pyroscope.ProfilerImplementation.Signal,
              signal_timer=pyroscope.SignalTimer.CTimer if TIMER == "ctimer" else pyroscope.SignalTimer.ITimer)
assert pyroscope.configure(**kw)
ts = [threading.Thread(target=masked), threading.Thread(target=free)]
for t in ts: t.start()
for t in ts: t.join()
pyroscope.shutdown()
json.dump(res, open(os.environ["OUT"], "w")); print(res)
