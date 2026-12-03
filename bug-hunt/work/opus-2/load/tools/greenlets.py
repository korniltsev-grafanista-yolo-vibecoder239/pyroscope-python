"""Many greenlets switching rapidly while burning CPU; leaf per greenlet group. Checks for crashes and that every
sampled stack is a plausible greenlet stack."""
import json, os, time
import greenlet, pyroscope
PORT = os.environ["PORT"]; DUR = float(os.environ.get("DUR", "6")); RATE = int(os.environ.get("RATE", "1000"))
def g_leaf(n):
    x = 0
    for i in range(n): x += i * i
    return x
def g_body(k):
    while True:
        g_leaf(200)
        main.switch()
main = greenlet.getcurrent()
gs = [greenlet.greenlet(g_body) for _ in range(200)]
assert pyroscope.configure(application_name="g", server_address=f"http://127.0.0.1:{PORT}", sample_rate=RATE, upload_interval=60,
    cpu_implementation=pyroscope.ProfilerImplementation.Signal,
    signal_timer=pyroscope.SignalTimer.CTimer if os.environ.get("TIMER", "ctimer") == "ctimer" else pyroscope.SignalTimer.ITimer)
t0 = time.thread_time(); end = time.monotonic() + DUR; sw = 0
def driver():
    global sw
    while time.monotonic() < end:
        for i, g in enumerate(gs):
            g.switch(i); sw += 1
driver()
cpu = time.thread_time() - t0
pyroscope.shutdown()
json.dump({"cpu": cpu, "switches": sw}, open(os.environ["OUT"], "w")); print("cpu", cpu, "switches", sw, flush=True)
