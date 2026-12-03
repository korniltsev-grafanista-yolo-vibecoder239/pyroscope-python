"""Threads started BEFORE the first configure() keep burning across 3 sessions (shutdown/configure). Main idles.
p_py: pure python; p_sha: hashlib (GIL released). Per-session CPU of each thread measured from main via pthread_getcpuclockid.
Expect each session's upload to contain p_py/p_sha stacks with weight ~= their CPU during that session."""
import os, sys, time, json, threading, hashlib
import pyroscope
TIMER = os.environ.get("TIMER", "CTimer"); RATE = int(os.environ.get("RATE", "100")); DUR = float(os.environ.get("DUR", "2"))
RESULT = os.environ.get("RESULT", "/out/result.json"); SESSIONS = int(os.environ.get("SESSIONS", "3"))
stop = [False]; BUF = os.urandom(4 << 20)
def p_py():
    x = 0
    while not stop[0]:
        for i in range(2000): x += i * i
def p_sha():
    while not stop[0]: hashlib.sha256(BUF).digest()
ths = [threading.Thread(target=f, name=f.__name__) for f in (p_py, p_sha)]
for t in ths: t.start()
time.sleep(0.2)
clk = {t.name: time.pthread_getcpuclockid(t.ident) for t in ths}
cpu = lambda: {n: time.clock_gettime_ns(c) for n, c in clk.items()}
sessions = []
for s in range(SESSIONS):
    assert pyroscope.configure(application_name="persist%d" % (s + 1), server_address="http://127.0.0.1:4040",
        sample_rate=RATE, upload_interval=10, cpu_implementation=pyroscope.ProfilerImplementation.Signal,
        signal_timer=getattr(pyroscope.SignalTimer, TIMER))
    c0 = cpu(); time.sleep(DUR); c1 = cpu()
    assert pyroscope.shutdown()
    sessions.append({n: c1[n] - c0[n] for n in c0})
    time.sleep(0.3)
stop[0] = True
for t in ths: t.join()
json.dump({"sessions": sessions, "py": sys.version, "timer": TIMER}, open(RESULT, "w"))
