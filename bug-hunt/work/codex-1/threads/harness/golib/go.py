# go.py SECS [prof]: Python threads call a Go c-shared library that burns CPU on goroutines
import ctypes, os, sys, threading, time, faulthandler
faulthandler.enable()
SECS = float(sys.argv[1]); PROF = len(sys.argv) > 2
lib = ctypes.CDLL(os.path.join(os.path.dirname(os.path.abspath(__file__)), "libwork.so"))
lib.Work.restype = ctypes.c_long; lib.Work.argtypes = [ctypes.c_int, ctypes.c_int]
lib.Shallow.restype = ctypes.c_long; lib.Shallow.argtypes = [ctypes.c_int]
if PROF:
    import pyroscope
    ok = pyroscope.configure(application_name="x", server_address="http://127.0.0.1:1",
        cpu_implementation=pyroscope.ProfilerImplementation.Signal,
        signal_timer=getattr(pyroscope.SignalTimer, os.environ.get("TIMER", "CTimer")),
        sample_rate=int(os.environ.get("RATE", "1000")))
    print("configured", ok, flush=True)
end = time.time() + SECS
def worker():
    n = 0
    while time.time() < end:
        if os.environ.get("SHALLOW"): lib.Shallow(int(os.environ.get("ITERS", "200"))); n += 1; continue
        lib.Work(int(os.environ.get("ITERS", "200")), int(os.environ.get("NG", "16"))); n += 1
    return n
ts = [threading.Thread(target=worker) for _ in range(int(os.environ.get("NT", "4")))]
[t.start() for t in ts]; [t.join() for t in ts]
print("OK")
