"""3.14: CPU burned inside a subinterpreter (concurrent.interpreters), from the main thread and from a worker thread.
Expected stacks include the subinterpreter frames (sub_burn) or at least the weight lands on the frame that runs it."""
import os, sys, time, json, threading
import pyroscope
from concurrent import interpreters
RESULT = os.environ.get("RESULT", "/out/result.json"); TIMER = os.environ.get("TIMER", "CTimer")
assert pyroscope.configure(application_name="subinterp", server_address="http://127.0.0.1:4040", sample_rate=100, upload_interval=10,
    cpu_implementation=pyroscope.ProfilerImplementation.Signal, signal_timer=getattr(pyroscope.SignalTimer, TIMER))
CODE = """
import time
def sub_burn():
    x = 0; e = time.monotonic() + 1.5
    while time.monotonic() < e:
        for i in range(2000): x += i
sub_burn()
"""
res = {}
def run_in_sub(name):
    interp = interpreters.create()
    t0 = time.thread_time(); interp.exec(CODE); res[name] = time.thread_time() - t0
    interp.close()
def main_caller(): run_in_sub("main_caller")
def thread_caller(): run_in_sub("thread_caller")
main_caller()
t = threading.Thread(target=thread_caller); t.start(); t.join()
time.sleep(0.3); pyroscope.shutdown()
print("thread cpu:", {k: round(v, 3) for k, v in res.items()})
