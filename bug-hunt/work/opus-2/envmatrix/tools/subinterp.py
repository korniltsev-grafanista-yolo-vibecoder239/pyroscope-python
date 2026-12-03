# Main thread runs CPU-bound code inside a subinterpreter (3.14 concurrent.interpreters / 3.13 _interpreters)
import os, sys, time, json
import pyroscope
IMPL = os.environ.get("IMPL", "Signal"); TIMER = os.environ.get("TIMER", "CTimer"); RUN = os.environ.get("RUN_ID", "sub")
kw = dict(application_name="envmatrix", server_address="http://127.0.0.1:4041", sample_rate=100, upload_interval=60, tags={"run": RUN})
if IMPL != "default":
    kw["cpu_implementation"] = getattr(pyroscope.ProfilerImplementation, IMPL)
    kw["signal_timer"] = getattr(pyroscope.SignalTimer, TIMER)
print("configure", pyroscope.configure(**kw), flush=True)
CODE = '''
import time
def sub_spin(deadline):
    x = 0
    while time.monotonic() < deadline:
        x += 1
def sub_outer(deadline):
    sub_spin(deadline)
sub_outer(time.monotonic() + 3)
'''
def run_in_subinterp():
    if sys.version_info >= (3, 14):
        from concurrent import interpreters
        interp = interpreters.create()
        interp.exec(CODE)
        interp.close()
    else:
        import _interpreters
        i = _interpreters.create()
        _interpreters.exec(i, CODE)
        _interpreters.destroy(i)
def main_side():
    run_in_subinterp()
t0 = time.thread_time(); main_side(); cpu = time.thread_time() - t0
print("cpu", cpu, "shutdown", pyroscope.shutdown(), flush=True)
