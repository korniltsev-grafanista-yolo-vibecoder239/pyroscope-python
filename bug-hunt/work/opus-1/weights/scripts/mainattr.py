"""Main-thread attribution: configure() is called from a non-main thread (CALLER=thread: threading.Thread, CALLER=raw:
_thread.start_new_thread), then the main thread burns in main_burn and a second thread in other_burn.
Expect main_burn ~= main CPU and other_burn ~= its CPU."""
import os, sys, time, json, threading, _thread
import pyroscope
TIMER = os.environ.get("TIMER", "CTimer"); CALLER = os.environ.get("CALLER", "thread"); RESULT = os.environ.get("RESULT", "/out/result.json")
def cfg(done):
    assert pyroscope.configure(application_name="mainattr", server_address="http://127.0.0.1:4040", sample_rate=100, upload_interval=60,
        cpu_implementation=pyroscope.ProfilerImplementation.Signal, signal_timer=getattr(pyroscope.SignalTimer, TIMER))
    done.release()
done = _thread.allocate_lock(); done.acquire()
if CALLER == "raw": _thread.start_new_thread(cfg, (done,))
else: threading.Thread(target=cfg, args=(done,)).start()
done.acquire()
res = {}
def burn(stop):
    x = 0
    while time.monotonic() < stop:
        for i in range(2000): x += i
def main_burn(stop): burn(stop)
def other_burn(stop): burn(stop)
def other(stop):
    t0 = time.thread_time(); other_burn(stop); res["other_burn"] = {"kind": "o", "cpu_ns": int((time.thread_time() - t0) * 1e9)}
stop = time.monotonic() + 3
t = threading.Thread(target=other, args=(stop,)); t.start()
t0 = time.thread_time(); main_burn(stop); res["main_burn"] = {"kind": "m", "cpu_ns": int((time.thread_time() - t0) * 1e9)}
t.join(); time.sleep(0.3); pyroscope.shutdown()
res["_process"] = {"cpu_ns": 0, "wall_ns": 0, "py": sys.version, "timer": TIMER, "rate": 100, "impl": "Signal", "spec": ["caller=" + CALLER], "upload": 60}
json.dump(res, open(RESULT, "w"))
