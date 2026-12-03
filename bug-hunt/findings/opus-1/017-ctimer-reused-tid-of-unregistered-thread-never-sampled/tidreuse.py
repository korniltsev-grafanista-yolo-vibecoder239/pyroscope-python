"""A thread whose OS tid was used by an earlier thread that the CTimer registry never unregistered is never sampled.
MODE=pre  : stale thread is a threading.Thread started BEFORE configure (3.10: _bootstrap_inner hook not active for it)
MODE=post : same thread started AFTER configure (control: properly unregistered)
MODE=dummy: stale thread is a _thread.start_new_thread thread that called threading.current_thread() (_DummyThread)
Needs a small per-container pid_max (run with SYS_ADMIN + unconfined /proc/sys, set pid_max=2000) so tids wrap fast."""
import os, sys, time, json, threading, _thread
import pyroscope
MODE = os.environ.get("MODE", "pre"); RESULT = os.environ.get("RESULT", "/out/result.json")
def burn(stop):
    x = 0
    while time.monotonic() < stop:
        for i in range(2000): x += i * i
def w_stale(ev, out):
    out["tid"] = threading.get_native_id(); out["ident"] = threading.get_ident(); burn(time.monotonic() + 0.3); ev.wait()
def w_victim(stop): burn(stop)
def w_main(stop): burn(stop)
# tids below 300 (RESERVED_PIDS) are never reused after a wrap: move past them first
while threading.get_native_id() < 0 or True:
    t = threading.Thread(target=lambda: None); t.start(); t.join()
    if t.native_id > 400: break
res = {"py": sys.version.split()[0], "mode": MODE}
ev = threading.Event(); out = {}
def start_stale():
    # a stack larger than glibc's stack cache: the stale thread's pthread_t (= ident) is not handed to a later thread
    threading.stack_size(int(os.environ.get("STALE_STACK", str(256 << 20))))
    try:
        return _start_stale()
    finally:
        threading.stack_size(0)
def _start_stale():
    if MODE == "dummy":
        done = threading.Event()
        def native():
            threading.current_thread()  # creates a _DummyThread, which registers ident->tid
            w_stale(ev, out); done.set()
        _thread.start_new_thread(native, ())
        return done.wait
    t = threading.Thread(target=w_stale, args=(ev, out)); t.start(); return t.join
if MODE == "pre":
    join = start_stale()
pyroscope.configure(application_name="tidreuse", server_address="http://127.0.0.1:4040", sample_rate=100, upload_interval=10,
    cpu_implementation=pyroscope.ProfilerImplementation.Signal, signal_timer=pyroscope.SignalTimer.CTimer)
if MODE != "pre":
    join = start_stale()
time.sleep(0.5); ev.set(); join(); time.sleep(0.2)
# fill the address range the stale thread's stack was unmapped from, so no later thread gets its pthread_t (ident)
import mmap
hold = [mmap.mmap(-1, int(os.environ.get("STALE_STACK", str(256 << 20)))) for _ in range(2)]
stale = out["tid"]; res["stale_tid"] = stale; res["stale_ident"] = out.get("ident")
# churn tids with short threads until one gets the stale tid, then burn there
found = {}
def probe():
    tid = threading.get_native_id()
    if tid == stale:
        t0 = time.thread_time(); w_victim(time.monotonic() + 1.0); found["cpu"] = time.thread_time() - t0
    found["last"] = tid
    if threading.get_ident() == out.get("ident"): found["ident_reused"] = True
n = 0
while "cpu" not in found and n < int(os.environ.get("MAXPROBES", "20000")):
    t = threading.Thread(target=probe); t.start(); t.join(); n += 1
res["probes"] = n; res["victim_cpu"] = found.get("cpu"); res["ident_reused"] = found.get("ident_reused", False)
t0 = time.thread_time(); w_main(time.monotonic() + 0.5); res["main_cpu"] = time.thread_time() - t0
pyroscope.shutdown()
json.dump(res, open(RESULT, "w")); print(res)
