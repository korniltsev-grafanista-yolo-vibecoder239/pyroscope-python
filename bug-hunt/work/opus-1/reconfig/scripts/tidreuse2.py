"""Cross-session variant: session A (CTimer) has a _DummyThread with tid T that exits (stale registry entry).
While stopped, tids wrap and a native C thread (nativeburn.so, no Python thread state, signals not blocked) gets tid T.
Session B configure() re-arms every registered tid, including T -> the native thread now gets SIGPROF.
Main sleeps in w_idle during B. Expected: native CPU is not sampled (CTimer never samples non-registered native threads,
as in finding 001). Observed: see analyze."""
import os, sys, time, json, threading, _thread, ctypes, mmap
import pyroscope
RESULT = os.environ.get("RESULT", "/out/result.json")
lib = ctypes.CDLL("/work/nativeburn.so"); lib.start_burn.argtypes = [ctypes.c_double, ctypes.c_int]; lib.burned_sec.restype = ctypes.c_double
def burn(stop):
    x = 0
    while time.monotonic() < stop:
        for i in range(2000): x += i * i
def w_stale(out):
    out["tid"] = threading.get_native_id(); out["ident"] = threading.get_ident(); burn(time.monotonic() + 0.3)
def w_idle(sec): time.sleep(sec)
while True:
    t = threading.Thread(target=lambda: None); t.start(); t.join()
    if t.native_id > 400: break
def conf(name):
    assert pyroscope.configure(application_name=name, server_address="http://127.0.0.1:4040", sample_rate=100, upload_interval=10,
        cpu_implementation=pyroscope.ProfilerImplementation.Signal, signal_timer=pyroscope.SignalTimer.CTimer)
conf("sessA")
out = {}; done = threading.Event(); STK = 256 << 20
threading.stack_size(STK)
def native():
    threading.current_thread(); w_stale(out); done.set()
_thread.start_new_thread(native, ()); threading.stack_size(0)
done.wait(); time.sleep(0.2)
hold = [mmap.mmap(-1, STK) for _ in range(2)]
pyroscope.shutdown()
T = out["tid"]; res = {"py": sys.version.split()[0], "stale_tid": T}
last = {}
def probe(): last["tid"] = threading.get_native_id(); last["reused"] = last.get("reused") or threading.get_ident() == out["ident"]
n = 0
while n < 20000:
    t = threading.Thread(target=probe); t.start(); t.join(); n += 1
    if last["tid"] == T - 1: break
res["probes"] = n; res["ident_reused"] = bool(last.get("reused"))
lib.start_burn(1.0, 0)   # native thread, should get tid T
time.sleep(0.05)
tids = sorted(int(x) for x in os.listdir("/proc/self/task")); res["native_has_T"] = T in tids
conf("sessB")
w_idle(1.5)
res["native_cpu"] = lib.burned_sec()
pyroscope.shutdown()
json.dump(res, open(RESULT, "w")); print(res)
