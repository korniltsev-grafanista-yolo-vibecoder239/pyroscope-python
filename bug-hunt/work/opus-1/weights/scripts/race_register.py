"""Threads starting concurrently with configure(): are they all armed with a CTimer?
Starts N burner threads from S spawner threads at the same moment main calls configure().
After configure, compares /proc/self/timers notify tids with native ids of live Python threads."""
import os, sys, time, threading, hashlib, json
import pyroscope

N = int(os.environ.get("N", "64")); S = int(os.environ.get("S", "8")); DUR = float(os.environ.get("DUR", "3"))
RESULT = os.environ.get("RESULT", "/out/result.json")
stop_at = [None]
go = threading.Event()
results = {}

def burn_race(stop):
    x = 0
    while time.monotonic() < stop:
        for i in range(2000):
            x += i * i

selected = [None]
def worker(name):
    while stop_at[0] is None:
        time.sleep(0.001)
    if selected[0] is not None and name not in selected[0]:
        return
    ns = {"burn_race": burn_race}
    exec(compile("def %s(stop):\n    burn_race(stop)\n" % name, "race_register.py.%s" % name, "exec"), ns)
    t0 = time.thread_time()
    ns[name](stop_at[0])
    results[name] = {"kind": "race", "cpu_ns": int((time.thread_time() - t0) * 1e9), "native_id": threading.get_native_id()}

def spawner(k):
    go.wait()
    for i in range(N // S):
        name = "w%d_%d" % (k, i)
        threading.Thread(target=worker, args=(name,), name=name).start()

contend_stop = [False]
def contender():
    while not contend_stop[0]:
        threading.enumerate()  # takes _active_limbo_lock, like any library listing threads
if os.environ.get("CONTEND") == "1":
    for _ in range(4): threading.Thread(target=contender, daemon=True).start()
sp = [threading.Thread(target=spawner, args=(k,)) for k in range(S)]
for t in sp: t.start()
go.set()
time.sleep(float(os.environ.get("DELAY", "0.002")))
limbo_seen = []
if os.environ.get("PROBE") == "1":
    _orig_reg = pyroscope._register_stack_threads
    def _probe(threading_mod, register):
        # names of threads that already set native_id but are still in _limbo (not in _active) right now
        limbo_seen.extend(t.name for t in list(threading_mod._limbo) if getattr(t, "_native_id", None) is not None)
        return _orig_reg(threading_mod, register)
    pyroscope._register_stack_threads = _probe
ok = pyroscope.configure(application_name="race", server_address="http://127.0.0.1:4040",
    sample_rate=100, upload_interval=10, cpu_implementation=pyroscope.ProfilerImplementation.Signal,
    signal_timer=pyroscope.SignalTimer.CTimer)
assert ok
for t in sp: t.join()
contend_stop[0] = True
time.sleep(0.2)
timers = open("/proc/self/timers").read()
armed = set(int(l.split("tid.")[1]) for l in timers.splitlines() if "tid." in l)
live = {t.name: t.native_id for t in threading.enumerate() if t.name.startswith("w") and t.is_alive()}
missing = sorted(n for n, tid in live.items() if tid not in armed)
print("live workers=%d armed timers=%d unarmed workers=%d %s" % (len(live), len(armed), len(missing), missing[:10]))
armed_names = sorted(n for n, tid in live.items() if tid in armed)
# only the unarmed workers and as many armed ones burn, so each gets enough CPU (>> one period)
selected[0] = set(missing) | set(armed_names[:max(len(missing), 1)])
if os.environ.get("PROBE") == "1":
    print("in _limbo with native_id at registration:", sorted(limbo_seen), "match unarmed:", sorted(limbo_seen) == missing)
print("burning:", sorted(selected[0]))
stop_at[0] = time.monotonic() + DUR
for t in threading.enumerate():
    if t.name.startswith("w"): t.join()
pyroscope.shutdown()
results["_process"] = {"cpu_ns": 0, "wall_ns": 0, "py": sys.version, "timer": "CTimer", "rate": 100, "impl": "Signal", "spec": ["race"], "upload": 10}
json.dump(missing, open(RESULT + ".unarmed", "w"))
json.dump(results, open(RESULT, "w"), indent=1)
