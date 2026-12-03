"""Workload: threads burning known CPU; writes measured per-thread CPU to RESULT json.
Env: TIMER=CTimer|ITimer RATE=100 DUR=4 UPLOAD=10 SPEC="py,py,sha,sleep" IMPL=Signal|PySpy RESULT=path
SPEC kinds: py (pure python loop), sha (hashlib sha256 on 8MB buffer, releases GIL), zlib (zlib.compress, releases GIL),
sleep (time.sleep), pyN (pure python, but sleeps to use ~N% of a core), mainpy (main thread burns too)."""
import os, sys, time, json, threading, hashlib, zlib, resource
import pyroscope

TIMER = os.environ.get("TIMER", "CTimer"); RATE = int(os.environ.get("RATE", "100"))
DUR = float(os.environ.get("DUR", "4")); UPLOAD = int(os.environ.get("UPLOAD", "10"))
SPEC = os.environ.get("SPEC", "py").split(","); IMPL = os.environ.get("IMPL", "Signal")
RESULT = os.environ.get("RESULT", "/out/result.json"); PORT = os.environ.get("PORT", "4040")

BUF = os.urandom(8 << 20)
ZBUF = os.urandom(1 << 20)

def burn_py(stop):
    x = 0
    while time.monotonic() < stop:
        for i in range(2000):
            x += i * i
    return x

def burn_duty(stop, pct):
    x = 0
    while time.monotonic() < stop:
        t0 = time.thread_time()
        while time.thread_time() - t0 < 0.001 * pct / 10:
            for i in range(200):
                x += i
        time.sleep(0.001 * (100 - pct) / 10)
    return x

def burn_sha(stop):
    while time.monotonic() < stop:
        hashlib.sha256(BUF).digest()

def burn_zlib(stop):
    while time.monotonic() < stop:
        zlib.compress(ZBUF, 6)

def idle_sleep(stop):
    while time.monotonic() < stop:
        time.sleep(0.05)

def deep(n, stop, leaf):
    if n > 0:
        return deep(n - 1, stop, leaf)
    if leaf == "sha": burn_sha(stop)
    elif leaf == "py": burn_py(stop)
    elif leaf == "zlib": burn_zlib(stop)

results = {}
def make_worker(idx, kind):
    def run(stop):
        t0 = time.thread_time()
        if kind == "py": burn_py(stop)
        elif kind == "sha": burn_sha(stop)
        elif kind == "zlib": burn_zlib(stop)
        elif kind == "sleep": idle_sleep(stop)
        elif kind.startswith("deep"):
            depth, leaf = kind[4:].split("x")
            deep(int(depth), stop, leaf)
        elif kind.startswith("py"): burn_duty(stop, int(kind[2:]))
        results[name] = {"kind": kind, "cpu_ns": int((time.thread_time() - t0) * 1e9), "native_id": threading.get_native_id()}
    name = "w%d_%s" % (idx, kind)
    # unique function name per worker so stacks are distinguishable
    src = "def %s(stop):\n    run(stop)\n" % name
    ns = {"run": run}
    exec(compile(src, "/work/weights.py.%s" % name, "exec"), ns)
    return name, ns[name]

ok = pyroscope.configure(
    application_name="weights", server_address="http://127.0.0.1:%s" % PORT,
    sample_rate=RATE, upload_interval=UPLOAD,
    cpu_implementation=getattr(pyroscope.ProfilerImplementation, IMPL),
    signal_timer=getattr(pyroscope.SignalTimer, TIMER),
    report_thread_id=os.environ.get("TID") == "1",
    gil_only=os.environ.get("GIL_ONLY", "1") == "1",
    enable_logging=os.environ.get("LOG") == "1",
)
assert ok, "configure failed"
r0 = resource.getrusage(resource.RUSAGE_SELF); p0 = time.process_time(); w0 = time.monotonic()
stop = time.monotonic() + DUR
threads = []
main_kind = None
for i, kind in enumerate(SPEC):
    if kind.startswith("main"):
        main_kind = kind[4:]; continue
    name, fn = make_worker(i, kind)
    t = threading.Thread(target=fn, args=(stop,), name=name); threads.append(t)
for t in threads: t.start()
if main_kind:
    name, fn = make_worker(99, main_kind)
    fn(stop)
for t in threads: t.join()
p1 = time.process_time(); w1 = time.monotonic()
time.sleep(float(os.environ.get("TAIL", "0.3")))
pyroscope.shutdown()
r1 = resource.getrusage(resource.RUSAGE_SELF)
results["_process"] = {"cpu_ns": int((p1 - p0) * 1e9), "wall_ns": int((w1 - w0) * 1e9),
    "py": sys.version, "timer": TIMER, "rate": RATE, "impl": IMPL, "spec": SPEC, "upload": UPLOAD}
json.dump(results, open(RESULT, "w"), indent=1)
