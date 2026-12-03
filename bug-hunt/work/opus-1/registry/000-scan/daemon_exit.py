"""Daemon thread burns forever; main sleeps 1.5 s and exits without shutdown(); pyroscope's atexit hook does the final
upload. Our atexit hook (registered after pyroscope import -> runs first) records the daemon's CPU via its cpu clock."""
import os, sys, time, json, threading, atexit
import pyroscope
TIMER = os.environ.get("TIMER", "CTimer"); IMPL = os.environ.get("IMPL", "Signal")
RESULT = os.environ.get("RESULT", "/out/result.json"); results = {}
def burn():
    x = 0
    while True:
        for i in range(2000): x += i * i
def w_daemon(): burn()
assert pyroscope.configure(application_name="dexit", server_address="http://127.0.0.1:4040", sample_rate=100,
    upload_interval=10, cpu_implementation=getattr(pyroscope.ProfilerImplementation, IMPL),
    signal_timer=getattr(pyroscope.SignalTimer, TIMER))
t = threading.Thread(target=w_daemon, daemon=True); t.start()
def rec():
    results["w_daemon"] = {"cpu_ns": int(time.clock_gettime(time.pthread_getcpuclockid(t.ident)) * 1e9)}
    results["_process"] = {"cpu_ns": 0, "wall_ns": 0, "py": sys.version, "timer": TIMER, "rate": 100, "impl": IMPL, "spec": ["daemon_exit"], "upload": 10}
    json.dump(results, open(RESULT, "w"), indent=1)
atexit.register(rec)
time.sleep(1.5)
