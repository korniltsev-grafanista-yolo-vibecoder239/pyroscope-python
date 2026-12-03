"""Restart: burn in phase_a under session 1, shutdown, configure again, burn in phase_b; each session uploads to its own port path dir.
Expect session1 uploads contain only phase_a weight ~= its CPU; session2 only phase_b."""
import os, sys, time, json, threading
import pyroscope
TIMER = os.environ.get("TIMER", "CTimer"); RATE = int(os.environ.get("RATE", "100")); DUR = float(os.environ.get("DUR", "2"))
RESULT = os.environ.get("RESULT", "/out/result.json"); THREADED = os.environ.get("THREADED") == "1"
def burn(stop):
    x = 0
    while time.monotonic() < stop:
        for i in range(2000): x += i * i
results = {}
def phase_a(stop): burn(stop)
def phase_b(stop): burn(stop)
def phase_c(stop): burn(stop)
def run_phase(fn, name):
    def body():
        t0 = time.thread_time(); fn(time.monotonic() + DUR); results[name] = {"kind": name, "cpu_ns": int((time.thread_time() - t0) * 1e9)}
    if THREADED:
        t = threading.Thread(target=body, name="t_" + name); t.start(); t.join()
    else:
        body()
# a persistent thread created before the first configure, burning in every session
for i, (fn, name) in enumerate([(phase_a, "s1"), (phase_b, "s2"), (phase_c, "s3")]):
    assert pyroscope.configure(application_name="restart%d" % (i + 1), server_address="http://127.0.0.1:4040",
        sample_rate=int(os.environ.get("RATES", "%d,%d,%d" % (RATE, RATE, RATE)).split(",")[i]), upload_interval=10, cpu_implementation=pyroscope.ProfilerImplementation.Signal,
        signal_timer=getattr(pyroscope.SignalTimer, TIMER))
    run_phase(fn, name)
    assert pyroscope.shutdown()
    burn(time.monotonic() + 0.3)  # unprofiled CPU between sessions
results["_process"] = {"cpu_ns": 0, "wall_ns": 0, "py": sys.version, "timer": TIMER, "rate": RATE, "impl": "Signal", "spec": ["restart"], "upload": 10}
json.dump(results, open(RESULT, "w"), indent=1)
