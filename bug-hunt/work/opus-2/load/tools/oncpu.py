import os, sys, time, warnings, json
import pyroscope
PORT = os.environ["PORT"]; LOG = os.environ.get("LOG") == "1"
if LOG:
    import logging; logging.basicConfig(level=logging.DEBUG)
warnings.simplefilter("always")
for timer in ("CTimer", "ITimer"):
    try:
        r = pyroscope.configure(application_name="oncpu", server_address=f"http://127.0.0.1:{PORT}", oncpu=False,
            enable_logging=LOG, upload_interval=1, cpu_implementation=pyroscope.ProfilerImplementation.Signal,
            signal_timer=getattr(pyroscope.SignalTimer, timer))
        print(f"{timer}: configure returned {r!r}", flush=True)
    except Exception as e:
        print(f"{timer}: configure raised {type(e).__name__}: {e}", flush=True)
end = time.monotonic() + 2.5
x = 0
while time.monotonic() < end: x += 1
print("shutdown returned", pyroscope.shutdown(), flush=True)
json.dump({}, open(os.environ["OUT"], "w"))
