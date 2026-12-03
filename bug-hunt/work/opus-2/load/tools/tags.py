import json, os, threading, time
import pyroscope
PORT = os.environ["PORT"]; IMPL = os.environ.get("IMPL", "signal")
def leaf_a(n):
    x = 0
    for i in range(n): x += i * i
kw = dict(application_name="load", server_address=f"http://127.0.0.1:{PORT}", sample_rate=100, upload_interval=60)
if IMPL == "signal": kw.update(cpu_implementation=pyroscope.ProfilerImplementation.Signal)
assert pyroscope.configure(**kw)
t0 = time.thread_time()
with pyroscope.tag_wrapper({"endpoint": "/a"}):
    end = time.monotonic() + 3
    while time.monotonic() < end: leaf_a(20000)
pyroscope.shutdown()
json.dump({"rate": 100, "timer": "ctimer", "impl": IMPL, "workers": "", "main": "none", "main_cpu": 0, "per_kind_cpu": {"a": time.thread_time() - t0}, "process_cpu": 0, "wall": 0}, open(os.environ["OUT"], "w"))
