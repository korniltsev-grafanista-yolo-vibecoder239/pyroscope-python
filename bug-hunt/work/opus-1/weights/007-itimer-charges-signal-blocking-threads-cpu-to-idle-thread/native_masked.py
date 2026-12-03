"""A native C thread (nativeburn.so, no Python thread state) burns 2 s of CPU while the Python main thread sleeps in
idle_wait (time.sleep). BLOCK=1: the native thread blocks all signals, as many C library thread pools do.
Expect: the idle Python main thread gets ~no CPU weight; the native CPU is not attributed to a Python stack
(at most a [dropped: no_thread_state] pseudo-frame)."""
import os, sys, time, json, ctypes
import pyroscope
TIMER = os.environ.get("TIMER", "ITimer"); BLOCK = int(os.environ.get("BLOCK", "1")); RESULT = os.environ.get("RESULT", "/out/result.json")
lib = ctypes.CDLL(os.path.join(os.path.dirname(os.path.abspath(__file__)), "nativeburn.so"))
lib.start_burn.argtypes = [ctypes.c_double, ctypes.c_int]; lib.burned_sec.restype = ctypes.c_double
assert pyroscope.configure(application_name="native", server_address="http://127.0.0.1:4040", sample_rate=100, upload_interval=60,
    cpu_implementation=pyroscope.ProfilerImplementation.Signal, signal_timer=getattr(pyroscope.SignalTimer, TIMER))
def idle_wait():
    t0 = time.thread_time()
    while not lib.is_done(): time.sleep(0.01)
    return time.thread_time() - t0
assert lib.start_burn(2.0, BLOCK) == 0
idle = idle_wait()
time.sleep(0.3); pyroscope.shutdown()
json.dump({"idle_wait": {"kind": "idle", "cpu_ns": int(idle * 1e9)}, "native_burn(no python frames)": {"kind": "n", "cpu_ns": int(lib.burned_sec() * 1e9)},
    "_process": {"cpu_ns": 0, "wall_ns": 0, "py": sys.version, "timer": TIMER, "rate": 100, "impl": "Signal", "spec": ["native", "block=%d" % BLOCK], "upload": 60}}, open(RESULT, "w"))
