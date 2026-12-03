"""A worker thread blocks all signals (signal.pthread_sigmask(SIG_BLOCK, signal.valid_signals())) and burns 2 s of
pure-python CPU in masked_worker; main waits in Thread.join (idle). Expect: masked_worker gets the weight or the CPU is
reported as lost; idle main must not get CPU weight."""
import os, sys, time, json, threading, signal
import pyroscope
TIMER = os.environ.get("TIMER", "CTimer"); IMPL = os.environ.get("IMPL", "Signal"); RESULT = os.environ.get("RESULT", "/out/result.json")
assert pyroscope.configure(application_name="masked", server_address="http://127.0.0.1:4040", sample_rate=100, upload_interval=60,
    cpu_implementation=getattr(pyroscope.ProfilerImplementation, IMPL), signal_timer=getattr(pyroscope.SignalTimer, TIMER))
res = {}
def masked_worker():
    signal.pthread_sigmask(signal.SIG_BLOCK, signal.valid_signals())
    t0 = time.thread_time(); x = 0; e = time.monotonic() + 2
    while time.monotonic() < e:
        for i in range(2000): x += i
    res["masked_worker"] = {"kind": "m", "cpu_ns": int((time.thread_time() - t0) * 1e9)}
def main_wait(t):
    t0 = time.thread_time(); t.join(); res["main_wait"] = {"kind": "w", "cpu_ns": int((time.thread_time() - t0) * 1e9)}
t = threading.Thread(target=masked_worker); t.start(); main_wait(t)
time.sleep(0.3); pyroscope.shutdown()
res["_process"] = {"cpu_ns": 0, "wall_ns": 0, "py": sys.version, "timer": TIMER, "rate": 100, "impl": IMPL, "spec": ["masked"], "upload": 60}
json.dump(res, open(RESULT, "w"))
