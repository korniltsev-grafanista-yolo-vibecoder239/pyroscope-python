# Exhaust the container's pids limit with idle threads, leave FREE slots, then call configure().
import os, sys, threading, time
import pyroscope
FREE = int(os.environ.get("FREE", "0")); IMPL = os.environ.get("IMPL", "Signal"); TIMER = os.environ.get("TIMER", "CTimer")
stop = threading.Event(); held = []
while True:
    t = threading.Thread(target=stop.wait, daemon=True)
    try:
        t.start()
    except RuntimeError:
        break
    held.append(t)
for _ in range(min(FREE, len(held))):
    pass
# free FREE slots
victims = []
if FREE:
    ev = threading.Event()
    # restart: stop all, then re-hold all but FREE
    stop.set()
    for t in held: t.join()
    stop = threading.Event(); n = len(held) - FREE; held = []
    for _ in range(n):
        t = threading.Thread(target=stop.wait, daemon=True); t.start(); held.append(t)
print("holding", len(held), "threads, free slots", FREE, flush=True)
kw = dict(application_name="x", server_address="http://127.0.0.1:4041", enable_logging=True, upload_interval=1)
if IMPL != "default":
    kw.update(cpu_implementation=getattr(pyroscope.ProfilerImplementation, IMPL), signal_timer=getattr(pyroscope.SignalTimer, TIMER))
try:
    r = pyroscope.configure(**kw)
    print("configure returned", r, flush=True)
except BaseException as e:
    print("configure raised", type(e).__name__, str(e)[:200], flush=True)
t0 = time.monotonic()
while time.monotonic() - t0 < 2.5: pass
try:
    print("shutdown", pyroscope.shutdown(), flush=True)
except BaseException as e:
    print("shutdown raised", type(e).__name__, str(e)[:200], flush=True)
print("end", flush=True)
