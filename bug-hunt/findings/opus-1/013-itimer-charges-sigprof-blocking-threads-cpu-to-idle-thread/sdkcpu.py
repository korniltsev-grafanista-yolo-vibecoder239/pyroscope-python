"""ITimer: is the SDK's own CPU (sampler/resolver, agent, upload threads) charged to application stacks?
A worker burns through NFUNC distinct exec'd functions with long names in random nested combos (many distinct stacks,
large pprof per upload), upload_interval=1, sample_rate=RATE. Main idles in idle_main (time.sleep loop).
Measures per-thread CPU from /proc/self/task/*/schedstat for app threads and for the non-Python SDK threads."""
import os, sys, time, json, threading, random
import pyroscope
TIMER = os.environ.get("TIMER", "ITimer"); RATE = int(os.environ.get("RATE", "1000")); NFUNC = int(os.environ.get("NFUNC", "3000"))
DUR = float(os.environ.get("DUR", "6")); RESULT = os.environ.get("RESULT", "/out/result.json")
def task_cpu():
    out = {}
    for tid in os.listdir("/proc/self/task"):
        try:
            ns = int(open("/proc/self/task/%s/schedstat" % tid).read().split()[0])
            comm = open("/proc/self/task/%s/comm" % tid).read().strip()
            out[int(tid)] = (comm, ns)
        except OSError: pass
    return out
before = task_cpu()
assert pyroscope.configure(application_name="sdkcpu", server_address="http://127.0.0.1:4040", sample_rate=RATE, upload_interval=1,
    cpu_implementation=pyroscope.ProfilerImplementation.Signal, signal_timer=getattr(pyroscope.SignalTimer, TIMER))
funcs = []
for i in range(NFUNC):
    name = "f%05d_" % i + "x" * 200
    ns = {"funcs": funcs, "random": random, "time": time}
    exec(compile("def %s(stop, d):\n    if d > 0 and time.monotonic() < stop:\n        return random.choice(funcs)(stop, d - 1)\n    x = 0\n    for i in range(3000): x += i\n" % name, "/app/" + "long_dir_name/" * 10 + "mod%05d.py" % i, "exec"), ns)
    funcs.append(ns[name])
res = {}
def app_worker(stop):
    t0 = time.thread_time()
    while time.monotonic() < stop: random.choice(funcs)(stop, 12)
    res["app_worker"] = {"kind": "w", "cpu_ns": int((time.thread_time() - t0) * 1e9), "tid": threading.get_native_id()}
def idle_main(stop):
    t0 = time.thread_time()
    while time.monotonic() < stop: time.sleep(0.005)
    res["idle_main"] = {"kind": "i", "cpu_ns": int((time.thread_time() - t0) * 1e9), "tid": threading.get_native_id()}
stop = time.monotonic() + DUR
t = threading.Thread(target=app_worker, args=(stop,)); t.start(); idle_main(stop); t.join()
mid = task_cpu()
time.sleep(1.2); pyroscope.shutdown()
py_tids = {r["tid"] for r in res.values()}
sdk = {tid: (c, ns - before.get(tid, (c, 0))[1]) for tid, (c, ns) in mid.items() if tid not in py_tids}
res["_sdk_threads"] = {str(k): v for k, v in sdk.items()}
res["_process"] = {"cpu_ns": 0, "wall_ns": 0, "py": sys.version, "timer": TIMER, "rate": RATE, "impl": "Signal", "spec": ["sdkcpu", "nfunc=%d" % NFUNC], "upload": 1}
json.dump(res, open(RESULT, "w"))
