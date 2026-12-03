"""CPU burned by Python threads that were not created by threading.Thread.
KINDS: thread (threading.Thread), raw (_thread.start_new_thread), native (pthread_create via ctypes -> PyGILState_Ensure).
Each burns DUR seconds of pure python CPU in a uniquely named function. Main thread sleeps (idle)."""
import os, sys, time, json, threading, _thread, ctypes
import pyroscope
TIMER = os.environ.get("TIMER", "CTimer"); IMPL = os.environ.get("IMPL", "Signal"); DUR = float(os.environ.get("DUR", "2"))
RESULT = os.environ.get("RESULT", "/out/result.json"); KINDS = os.environ.get("KINDS", "thread,raw,native").split(",")
CONFIGURE_FIRST = os.environ.get("LATE", "0") == "0"  # start foreign threads after configure (default)
results = {}; done = []
def burn(stop):
    x = 0
    while time.monotonic() < stop:
        for i in range(2000): x += i * i
def w_thread(stop): burn(stop)
def w_raw(stop): burn(stop)
def w_native(stop): burn(stop)
FN = {"thread": w_thread, "raw": w_raw, "native": w_native}
def body(kind):
    if os.environ.get("CURRENT_THREAD") == "1" and kind != "thread":
        threading.current_thread()  # creates a _DummyThread, as logging would
    t0 = time.thread_time(); FN[kind](time.monotonic() + DUR)
    results["w_" + kind] = {"kind": kind, "cpu_ns": int((time.thread_time() - t0) * 1e9)}
    done.append(kind)
libc = ctypes.CDLL(None)
START = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p)
def native_entry(arg):
    body("native"); return None
native_cb = START(native_entry)
def start_all():
    for k in KINDS:
        if k == "thread": threading.Thread(target=body, args=("thread",)).start()
        elif k == "raw": _thread.start_new_thread(body, ("raw",))
        elif k == "native":
            tid = ctypes.c_ulong(); assert libc.pthread_create(ctypes.byref(tid), None, native_cb, None) == 0
            libc.pthread_detach(tid)
def configure():
    assert pyroscope.configure(application_name="foreign", server_address="http://127.0.0.1:4040", sample_rate=100,
        upload_interval=10, cpu_implementation=getattr(pyroscope.ProfilerImplementation, IMPL),
        signal_timer=getattr(pyroscope.SignalTimer, TIMER))
if CONFIGURE_FIRST: configure(); start_all()
else: start_all(); time.sleep(0.05); configure()
while len(done) < len(KINDS): time.sleep(0.05)
time.sleep(0.3)
pyroscope.shutdown()
results["_process"] = {"cpu_ns": 0, "wall_ns": 0, "py": sys.version, "timer": TIMER, "rate": 100, "impl": IMPL, "spec": KINDS, "upload": 10}
json.dump(results, open(RESULT, "w"), indent=1)
