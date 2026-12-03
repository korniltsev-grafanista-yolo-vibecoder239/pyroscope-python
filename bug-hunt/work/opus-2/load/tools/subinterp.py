"""CPU burned inside a subinterpreter (3.14 concurrent.interpreters) on a threading.Thread, next to a control thread."""
import json, os, threading, time
import pyroscope
from concurrent import interpreters
PORT = os.environ["PORT"]; DUR = float(os.environ.get("DUR", "5"))
res = {}
def burn_py_leaf(n):
    x = 0
    for i in range(n): x += i * i
def control():
    t0 = time.thread_time(); end = time.monotonic() + DUR
    while time.monotonic() < end: burn_py_leaf(20000)
    res["py"] = time.thread_time() - t0
SUB = f"""
import time
def sub_leaf(n):
    x = 0
    for i in range(n): x += i * i
def sub_main():
    end = time.monotonic() + {DUR}
    while time.monotonic() < end: sub_leaf(20000)
sub_main()
"""
def in_sub():
    interp = interpreters.create()
    t0 = time.thread_time()
    interp.exec(SUB)
    res["sub"] = time.thread_time() - t0
assert pyroscope.configure(application_name="load", server_address=f"http://127.0.0.1:{PORT}", sample_rate=100,
    upload_interval=10, cpu_implementation=pyroscope.ProfilerImplementation.Signal,
    signal_timer=pyroscope.SignalTimer.CTimer if os.environ.get("TIMER", "ctimer") == "ctimer" else pyroscope.SignalTimer.ITimer)
ts = [threading.Thread(target=control), threading.Thread(target=in_sub)]
for t in ts: t.start()
for t in ts: t.join()
pyroscope.shutdown()
out = {"rate": 100, "timer": os.environ.get("TIMER", "ctimer"), "impl": "signal", "workers": "", "main": "none", "main_cpu": 0,
       "per_kind_cpu": res, "process_cpu": 0, "wall": 0}
json.dump(out, open(os.environ["OUT"], "w")); print(out)
