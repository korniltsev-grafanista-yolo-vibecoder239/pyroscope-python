"""Busy threads across configure/shutdown cycles. Thread A starts before session 1 and runs throughout;
thread B is started while the profiler is stopped (between sessions). Per-session CPU is measured per thread."""
import json, os, threading, time
import pyroscope
PORT = os.environ["PORT"]; TIMER = os.environ.get("TIMER", "ctimer"); SEG = float(os.environ.get("SEG", "3"))
def leaf_a(n):
    x = 0
    for i in range(n): x += i * i
def leaf_b(n):
    x = 0
    for i in range(n): x += i * i
stop = threading.Event()
cpu = {}
def run(name, leaf):
    while not stop.is_set():
        leaf(20000)
        cpu[name] = time.thread_time()
def cfg():
    assert pyroscope.configure(application_name="load", server_address=f"http://127.0.0.1:{PORT}", sample_rate=100,
        upload_interval=60, cpu_implementation=pyroscope.ProfilerImplementation.Signal,
        signal_timer=pyroscope.SignalTimer.CTimer if TIMER == "ctimer" else pyroscope.SignalTimer.ITimer)
ta = threading.Thread(target=run, args=("a", leaf_a)); ta.start()
segs = []
def session(label):
    s0 = dict(cpu); cfg(); time.sleep(SEG); s1 = dict(cpu); pyroscope.shutdown()
    segs.append({"label": label, "cpu": {k: s1.get(k, 0) - s0.get(k, 0) for k in s1}})
session("s1")
time.sleep(0.5)
tb = threading.Thread(target=run, args=("b", leaf_b)); tb.start()
time.sleep(0.5)
session("s2")
session("s3")
stop.set(); ta.join(); tb.join()
json.dump(segs, open(os.environ["OUT"], "w")); print(json.dumps(segs))
