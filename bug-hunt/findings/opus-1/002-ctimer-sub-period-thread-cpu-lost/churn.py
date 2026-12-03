"""Thread churn: COUNT short-lived threading.Threads run one after another (2 at a time), each burning CPU_MS of
pure-python CPU in w_short (thread CPU measured inside). A long-lived thread w_long burns the same total CPU in one thread.
Expect: profile weight of w_short ~= its summed thread CPU, like w_long."""
import os, sys, time, json, threading
import pyroscope
TIMER = os.environ.get("TIMER", "CTimer"); IMPL = os.environ.get("IMPL", "Signal"); RATE = int(os.environ.get("RATE", "100"))
COUNT = int(os.environ.get("COUNT", "400")); CPU_MS = float(os.environ.get("CPU_MS", "5")); RESULT = os.environ.get("RESULT", "/out/result.json")
lock = threading.Lock(); short_ns = [0]; long_ns = [0]
def spin(sec):
    t0 = time.thread_time(); x = 0
    while time.thread_time() - t0 < sec:
        for i in range(100): x += i
    return time.thread_time() - t0
def w_short():
    t = spin(CPU_MS / 1000)
    with lock: short_ns[0] += int(t * 1e9)
def w_long_body(total):
    t0 = time.thread_time(); left = total
    while time.thread_time() - t0 < total:
        spin(0.001); time.sleep(0.0005)
    long_ns[0] = int((time.thread_time() - t0) * 1e9)
def w_long(total): w_long_body(total)
assert pyroscope.configure(application_name="churn", server_address="http://127.0.0.1:4040", sample_rate=RATE,
    upload_interval=10, cpu_implementation=getattr(pyroscope.ProfilerImplementation, IMPL),
    signal_timer=getattr(pyroscope.SignalTimer, TIMER))
lt = threading.Thread(target=w_long, args=(COUNT * CPU_MS / 1000,)); lt.start()
for i in range(COUNT):
    t = threading.Thread(target=w_short); t.start(); t.join()
lt.join()
time.sleep(0.3)
pyroscope.shutdown()
json.dump({"w_short": {"kind": "short", "cpu_ns": short_ns[0]}, "w_long": {"kind": "long", "cpu_ns": long_ns[0]},
    "_process": {"cpu_ns": 0, "wall_ns": 0, "py": sys.version, "timer": TIMER, "rate": RATE, "impl": IMPL,
    "spec": ["churn", "count=%d" % COUNT, "cpu_ms=%s" % CPU_MS], "upload": 10}}, open(RESULT, "w"), indent=1)
