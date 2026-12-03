"""Parent session A (CTimer 100) with threads; shutdown; fork; child configures B (CTimer 250, app child) and parent
configures C (CTimer 1000, app parent2). Each burns in distinct functions in main + 2 new threads + (parent) a thread
that kept running from A. Per-role CPU vs weight per app."""
import os, sys, time, json, threading
import pyroscope
RESULT = os.environ.get("RESULT", "/out/result.json")
def burn(stop):
    x = 0
    while time.monotonic() < stop:
        for i in range(2000): x += i * i
F = {}
def fn(name):
    if name not in F:
        g = {"burn": burn}; exec("def %s(stop):\n    burn(stop)\n" % name, g); F[name] = g[name]
    return F[name]
res = {}
def phase(name, dur=1.0):
    t0 = time.thread_time(); fn(name)(time.monotonic() + dur); res[name] = time.thread_time() - t0
def conf(app, rate):
    assert pyroscope.configure(application_name=app, server_address="http://127.0.0.1:4040", sample_rate=rate, upload_interval=10,
        cpu_implementation=pyroscope.ProfilerImplementation.Signal, signal_timer=pyroscope.SignalTimer.CTimer)
go = threading.Event()
def persistent():
    phase("w_P_A"); go.wait(); phase("w_P_C")
conf("parentA", 100)
tp = threading.Thread(target=persistent); tp.start()
phase("w_main_A"); time.sleep(0.3)
pyroscope.shutdown()
pid = os.fork()
who = "child" if pid == 0 else "parent2"
conf(who, 250 if pid == 0 else 1000)
ts = [threading.Thread(target=phase, args=("w_t%d_%s" % (i, who),)) for i in range(2)]
for t in ts: t.start()
if pid != 0: go.set()
phase("w_main_" + who)
for t in ts: t.join()
if pid != 0: tp.join()
time.sleep(0.05)
pyroscope.shutdown()
if pid == 0:
    json.dump(res, open(RESULT + ".child", "w")); os._exit(0)
os.waitpid(pid, 0)
json.dump(res, open(RESULT, "w")); print(res)
