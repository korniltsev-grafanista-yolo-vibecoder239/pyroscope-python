"""Variant C: a sampled thread loses its CPU timer mid-run.
Session A: _DummyThread D (ident X, tid T) exits -> stale LIVE entry (X -> T). While stopped, tids wrap and Python thread V
gets tid T (registered Y -> T). Session B configure() arms T (V sampled). V burns 1 s in w_v_before. Then a new thread N
gets D's old pthread_t (ident X; same 256 MiB stack size, freed range released) -> register_thread(X, tid_N) sees the
previous tid T != tid_N and calls thread_removed(T), deleting V's timer. V then burns 1 s in w_v_after.
Expected: w_v_before ~ w_v_after ~ 1 s. Observed: see analyze."""
import os, sys, time, json, threading, _thread, mmap
import pyroscope
RESULT = os.environ.get("RESULT", "/out/result.json")
def burn(stop):
    x = 0
    while time.monotonic() < stop:
        for i in range(2000): x += i * i
def w_stale(out):
    out["tid"] = threading.get_native_id(); out["ident"] = threading.get_ident(); burn(time.monotonic() + 0.3)
def w_v_before(stop): burn(stop)
def w_v_after(stop): burn(stop)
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
T = out["tid"]; X = out["ident"]; res = {"py": sys.version.split()[0], "stale_tid": T}
last = {}
def probe(): last["tid"] = threading.get_native_id()
n = 0
while n < 20000:
    t = threading.Thread(target=probe); t.start(); t.join(); n += 1
    if last["tid"] == T - 1: break
step = threading.Event(); go_after = threading.Event(); vinfo = {}
def victim():
    vinfo["tid"] = threading.get_native_id()
    step.wait()
    t0 = time.thread_time(); w_v_before(time.monotonic() + 1.0); vinfo["before"] = time.thread_time() - t0
    go_after.wait()
    t0 = time.thread_time(); w_v_after(time.monotonic() + 1.0); vinfo["after"] = time.thread_time() - t0
v = threading.Thread(target=victim); v.start()
time.sleep(0.1); res["victim_tid"] = vinfo["tid"]
conf("sessB")
step.set()
while "before" not in vinfo: time.sleep(0.01)
for h in hold: h.close()
threading.stack_size(STK); ninfo = {}
def newt(): ninfo["ident"] = threading.get_ident(); ninfo["tid"] = threading.get_native_id()
nt = threading.Thread(target=newt); nt.start(); nt.join(); threading.stack_size(0)
res["new_ident_is_X"] = ninfo["ident"] == X; res["new_tid"] = ninfo["tid"]
go_after.set(); v.join()
res["v_before_cpu"] = vinfo["before"]; res["v_after_cpu"] = vinfo["after"]
pyroscope.shutdown()
json.dump(res, open(RESULT, "w")); print(res)
