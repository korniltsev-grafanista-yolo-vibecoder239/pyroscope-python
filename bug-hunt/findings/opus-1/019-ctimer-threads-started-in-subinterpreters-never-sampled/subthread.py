"""A threading.Thread started inside a subinterpreter (3.14 concurrent.interpreters) burns DUR s of CPU; for comparison
a threading.Thread in the main interpreter burns DUR s too, and the subinterpreter's own main code burns DUR s in the
calling (registered) thread. Thread CPU is measured with time.thread_time inside each thread."""
import os, sys, time, json, threading
import pyroscope
try:
    from concurrent import interpreters  # 3.14
    def run_sub(code):
        i = interpreters.create(); i.exec(code); i.close()
except ImportError:  # 3.10-3.13 private API, legacy (shared GIL) subinterpreter
    try: import _interpreters as _xi
    except ImportError: import _xxsubinterpreters as _xi
    def run_sub(code):
        i = _xi.create() if not hasattr(_xi, "new_config") else _xi.create(_xi.new_config("legacy"))
        r = _xi.run_string(i, code); assert r is None, r; _xi.destroy(i)
TIMER = os.environ.get("TIMER", "CTimer"); IMPL = os.environ.get("IMPL", "Signal"); DUR = float(os.environ.get("DUR", "1"))
RESULT = os.environ.get("RESULT", "/out/result.json"); results = {}
def burn(stop):
    x = 0
    while time.monotonic() < stop:
        for i in range(2000): x += i * i
def w_main_thread():
    t0 = time.thread_time(); burn(time.monotonic() + DUR); results["w_main_thread"] = {"cpu_ns": int((time.thread_time() - t0) * 1e9)}
assert pyroscope.configure(application_name="subthr", server_address="http://127.0.0.1:4040", sample_rate=100,
    upload_interval=10, cpu_implementation=getattr(pyroscope.ProfilerImplementation, IMPL),
    signal_timer=getattr(pyroscope.SignalTimer, TIMER))
t = threading.Thread(target=w_main_thread); t.start(); t.join()
run_sub("""if 1:
    import threading, time, json
    DUR = %r
    def burn(stop):
        x = 0
        while time.monotonic() < stop:
            for i in range(2000): x += i * i
    res = {}
    def w_sub_thread():
        t0 = time.thread_time(); burn(time.monotonic() + DUR); res["w_sub_thread"] = {"cpu_ns": int((time.thread_time() - t0) * 1e9)}
    def w_sub_caller():
        t0 = time.thread_time(); burn(time.monotonic() + DUR); res["w_sub_caller"] = {"cpu_ns": int((time.thread_time() - t0) * 1e9)}
    t = threading.Thread(target=w_sub_thread); t.start(); t.join()
    w_sub_caller()
    json.dump(res, open("/out/sub.json", "w"))
""" % DUR)
time.sleep(0.3)
pyroscope.shutdown()
results.update(json.load(open("/out/sub.json")))
results["_process"] = {"cpu_ns": 0, "wall_ns": 0, "py": sys.version, "timer": TIMER, "rate": 100, "impl": IMPL, "spec": ["subthread"], "upload": 10}
json.dump(results, open(RESULT, "w"), indent=1)
