"""A threading.Thread burns DUR s in run() (w_run), then exits; an object stored only in a threading.local() of that
thread burns DUR s in __del__ (w_tls_del) when CPython clears the exiting thread's state (after Thread._delete).
Both CPU amounts are measured with time.thread_time() inside the thread."""
import os, sys, time, json, threading
import pyroscope
TIMER = os.environ.get("TIMER", "CTimer"); IMPL = os.environ.get("IMPL", "Signal"); DUR = float(os.environ.get("DUR", "1"))
RESULT = os.environ.get("RESULT", "/out/result.json"); results = {}
def burn(stop):
    x = 0
    while time.monotonic() < stop:
        for i in range(2000): x += i * i
def w_run():
    t0 = time.thread_time(); burn(time.monotonic() + DUR); results["w_run"] = {"cpu_ns": int((time.thread_time() - t0) * 1e9)}
def w_tls_del():
    t0 = time.thread_time(); burn(time.monotonic() + DUR); results["w_tls_del"] = {"cpu_ns": int((time.thread_time() - t0) * 1e9)}
class Conn:
    def __del__(self): w_tls_del()
tls = threading.local()
def body():
    tls.conn = Conn(); w_run()
assert pyroscope.configure(application_name="tlsdel", server_address="http://127.0.0.1:4040", sample_rate=100,
    upload_interval=10, cpu_implementation=getattr(pyroscope.ProfilerImplementation, IMPL),
    signal_timer=getattr(pyroscope.SignalTimer, TIMER))
t = threading.Thread(target=body); t.start(); t.join()
while "w_tls_del" not in results: time.sleep(0.01)
time.sleep(0.3)
pyroscope.shutdown()
results["_process"] = {"cpu_ns": 0, "wall_ns": 0, "py": sys.version, "timer": TIMER, "rate": 100, "impl": IMPL, "spec": ["tlsdel"], "upload": 10}
json.dump(results, open(RESULT, "w"), indent=1)
