"""3.14 InterpreterPoolExecutor: task burns DUR s inside a worker's subinterpreter; returns its thread_time CPU."""
import os, sys, time, json, threading
import pyroscope
from concurrent.futures import InterpreterPoolExecutor
TIMER = os.environ.get("TIMER", "CTimer"); IMPL = os.environ.get("IMPL", "Signal"); DUR = float(os.environ.get("DUR", "1"))
RESULT = os.environ.get("RESULT", "/out/result.json"); results = {}
assert pyroscope.configure(application_name="ipe", server_address="http://127.0.0.1:4040", sample_rate=100,
    upload_interval=10, cpu_implementation=getattr(pyroscope.ProfilerImplementation, IMPL),
    signal_timer=getattr(pyroscope.SignalTimer, TIMER))
with InterpreterPoolExecutor(1) as ex:
    cpu = ex.submit(eval, "__import__('w_ipe_mod').w_ipe(%r)" % DUR).result()
results["w_ipe"] = {"cpu_ns": cpu}
time.sleep(0.3); pyroscope.shutdown()
results["_process"] = {"cpu_ns": 0, "wall_ns": 0, "py": sys.version, "timer": TIMER, "rate": 100, "impl": IMPL, "spec": ["ipe"], "upload": 10}
json.dump(results, open(RESULT, "w"), indent=1)
