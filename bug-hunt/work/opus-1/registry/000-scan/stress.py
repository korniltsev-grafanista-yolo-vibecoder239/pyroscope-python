"""configure()/shutdown() loop while threads start/exit concurrently; then N burner threads (started at random points
of the loop) burn in a final session. Each burner must have weight ~= its thread CPU."""
import os, sys, time, json, threading, random
import pyroscope
TIMER = os.environ.get("TIMER", "CTimer"); IMPL = os.environ.get("IMPL", "Signal"); DUR = float(os.environ.get("DUR", "0.3"))
RESULT = os.environ.get("RESULT", "/out/result.json"); results = {}; N = int(os.environ.get("N", "16")); LOOPS = int(os.environ.get("LOOPS", "40"))
def burn(stop):
    x = 0
    while time.monotonic() < stop:
        for i in range(2000): x += i * i
def configure():
    assert pyroscope.configure(application_name="reg", server_address="http://127.0.0.1:4040", sample_rate=100,
        upload_interval=10, cpu_implementation=getattr(pyroscope.ProfilerImplementation, IMPL),
        signal_timer=getattr(pyroscope.SignalTimer, TIMER))
stop_churn = False
def churn():
    while not stop_churn:
        ts = [threading.Thread(target=lambda: None) for _ in range(4)]
        for t in ts: t.start()
        for t in ts: t.join()
go = threading.Event()
FNS = {}
for i in range(N):
    exec("def w_b%02d(rec, stop):\n    burn(stop)\n" % i, globals())
def burner(i):
    go.wait(); name = "w_b%02d" % i; t0 = time.thread_time(); globals()[name](None, time.monotonic() + DUR)
    results[name] = {"cpu_ns": int((time.thread_time() - t0) * 1e9)}
churners = [threading.Thread(target=churn) for _ in range(3)]
for c in churners: c.start()
burners = []; starts = sorted(random.sample(range(LOOPS * 2), N))
k = 0
for it in range(LOOPS * 2):
    if it % 2 == 0: configure()
    else: pyroscope.shutdown()
    while k < N and starts[k] == it:
        b = threading.Thread(target=burner, args=(k,)); b.start(); burners.append(b); k += 1
configure()
stop_churn = True
for c in churners: c.join()
go.set()
for b in burners: b.join()
time.sleep(0.3); pyroscope.shutdown()
results["_process"] = {"cpu_ns": 0, "wall_ns": 0, "py": sys.version, "timer": TIMER, "rate": 100, "impl": IMPL, "spec": ["stress"], "upload": 10}
json.dump(results, open(RESULT, "w"), indent=1)
