"""Two sequential foreign pthreads (ctypes), each calls threading.current_thread() then burns CPU.
glibc usually gives the second the same pthread_t (threading ident) as the first."""
import ctypes, ctypes.util, json, os, threading, time
import pyroscope
PORT = os.environ["PORT"]; DUR = float(os.environ.get("DUR", "2"))
res = {}; idents = {}
def leaf_a(n):
    x = 0
    for i in range(n): x += i * i
def leaf_b(n):
    x = 0
    for i in range(n): x += i * i
CB = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p)
def make(name, leaf):
    @CB
    def entry(arg):
        t = threading.current_thread()
        idents[name] = (threading.get_ident(), threading.get_native_id(), type(t).__name__, t.native_id)
        t0 = time.thread_time(); end = time.monotonic() + DUR
        while time.monotonic() < end: leaf(20000)
        res[name] = time.thread_time() - t0
        return None
    return entry
ea, eb = make("a", leaf_a), make("b", leaf_b)
assert pyroscope.configure(application_name="load", server_address=f"http://127.0.0.1:{PORT}", sample_rate=100, upload_interval=60,
    cpu_implementation=pyroscope.ProfilerImplementation.Signal, signal_timer=pyroscope.SignalTimer.CTimer)
libc = ctypes.CDLL(ctypes.util.find_library("c"))
for e in (ea, eb):
    tid = ctypes.c_ulong(); assert libc.pthread_create(ctypes.byref(tid), None, e, None) == 0; libc.pthread_join(tid, None)
    time.sleep(0.2)
pyroscope.shutdown()
print("idents", idents)
json.dump({"rate": 100, "timer": "ctimer", "impl": "signal", "workers": "", "main": "none", "main_cpu": 0,
           "per_kind_cpu": res, "process_cpu": 0, "wall": 0, "idents": idents}, open(os.environ["OUT"], "w"))
