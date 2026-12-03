"""Python code running on a native pthread (ctypes callback; ctypes calls PyGILState_Ensure),
the way C libraries call back into Python. Compares profiled CPU for that thread vs a threading.Thread."""
import ctypes, ctypes.util, json, os, threading, time
import pyroscope
PORT = os.environ["PORT"]; DUR = float(os.environ.get("DUR", "5"))
TIMER = os.environ.get("TIMER", "ctimer"); IMPL = os.environ.get("IMPL", "signal")
res = {}
def burn_native_leaf(n):
    x = 0
    for i in range(n): x += i * i
    return x
def burn_py_leaf(n):
    x = 0
    for i in range(n): x += i * i
    return x
stop = [0.0]
CB = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p)
@CB
def native_entry(arg):
    threading.current_thread()  # creates a _DummyThread for this foreign thread
    t0 = time.thread_time()
    while time.monotonic() < stop[0]: burn_native_leaf(20000)
    res["native"] = time.thread_time() - t0
    return None
def py_thread():
    t0 = time.thread_time()
    while time.monotonic() < stop[0]: burn_py_leaf(20000)
    res["py"] = time.thread_time() - t0
kw = dict(application_name="load", server_address=f"http://127.0.0.1:{PORT}", sample_rate=100, upload_interval=10)
if IMPL == "signal":
    kw["cpu_implementation"] = pyroscope.ProfilerImplementation.Signal
    kw["signal_timer"] = pyroscope.SignalTimer.CTimer if TIMER == "ctimer" else pyroscope.SignalTimer.ITimer
assert pyroscope.configure(**kw)
stop[0] = time.monotonic() + DUR
libc = ctypes.CDLL(ctypes.util.find_library("c"))
tid = ctypes.c_ulong()
assert libc.pthread_create(ctypes.byref(tid), None, native_entry, None) == 0
t = threading.Thread(target=py_thread); t.start()
t0 = time.process_time(); w0 = time.monotonic()
t.join(); libc.pthread_join(tid, None)
p = time.process_time() - t0; w = time.monotonic() - w0
pyroscope.shutdown()
out = {"rate": 100, "timer": TIMER, "impl": IMPL, "workers": "", "main": "none", "main_cpu": 0,
       "per_kind_cpu": res, "process_cpu": p, "wall": w}
json.dump(out, open(os.environ["OUT"], "w")); print(out)
