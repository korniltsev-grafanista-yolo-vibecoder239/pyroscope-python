"""Configurable load workload for the signal profiler.
env: RATE, TIMER (ctimer|itimer), IMPL (signal|pyspy), UPLOAD (s), PORT, DUR (s), GIL_ONLY (0/1),
     WORKERS spec: comma list kind:count, kinds: py (pure python burn), hash (hashlib, GIL released),
     sleep (time.sleep idle), lock (blocked on lock), main=py|hash|sleep|none (main thread work)
     OUT: results json path.  PRE: number of py workers started before configure().
"""
import hashlib, json, os, sys, threading, time
import pyroscope

RATE = int(os.environ.get("RATE", "100"))
TIMER = os.environ.get("TIMER", "ctimer")
IMPL = os.environ.get("IMPL", "signal")
UPLOAD = int(os.environ.get("UPLOAD", "10"))
PORT = os.environ.get("PORT", "4040")
DUR = float(os.environ.get("DUR", "5"))
GIL_ONLY = os.environ.get("GIL_ONLY", "1") == "1"
WORKERS = os.environ.get("WORKERS", "py:1")
MAIN = os.environ.get("MAIN", "none")
OUT = os.environ.get("OUT", "/out/result.json")
PRE = int(os.environ.get("PRE", "0"))

stop_at = [0.0]
results = {}
rlock = threading.Lock()

def burn_py_leaf(n):
    x = 0
    for i in range(n):
        x += i * i
    return x

def burn_py():
    while time.monotonic() < stop_at[0]:
        burn_py_leaf(20000)

BUF = b"x" * (8 << 20)
def burn_hash():
    while time.monotonic() < stop_at[0]:
        hashlib.sha256(BUF).digest()

DEPTH = int(os.environ.get("DEPTH", "50"))
def deep(n):
    if n == 0:
        return burn_hash()
    return deep(n - 1)
def burn_deephash():
    deep(DEPTH)

def burn_raw_leaf(n):
    x = 0
    for i in range(n):
        x += i * i
    return x

def raw_worker(done):
    t0 = time.thread_time()
    while time.monotonic() < stop_at[0]:
        burn_raw_leaf(20000)
    with rlock:
        results.setdefault("raw", []).append(time.thread_time() - t0)
    done.release()

CHURN_MS = float(os.environ.get("CHURN_MS", "20"))
def churn_leaf(n):
    x = 0
    for i in range(n):
        x += i * i
    return x
def churn_one():
    t0 = time.thread_time(); end = t0 + CHURN_MS / 1000
    while time.thread_time() < end:
        churn_leaf(2000)
    with rlock:
        results.setdefault("churn", []).append(time.thread_time() - t0)
def churn():
    # sequentially start short-lived threads, CHURN_PAR at a time
    par = int(os.environ.get("CHURN_PAR", "4"))
    while time.monotonic() < stop_at[0]:
        ts = [threading.Thread(target=churn_one) for _ in range(par)]
        for t in ts: t.start()
        for t in ts: t.join()

import zlib
ZBUF = os.urandom(1 << 20) * 4
def burn_zlib():
    while time.monotonic() < stop_at[0]:
        zlib.compress(ZBUF, 6)

def idle_sleep():
    while time.monotonic() < stop_at[0]:
        time.sleep(0.05)

L = threading.Lock(); L.acquire()
def idle_lock():
    L.acquire(timeout=max(0.0, stop_at[0] - time.monotonic()))

KINDS = {"py": burn_py, "hash": burn_hash, "deephash": burn_deephash, "sleep": idle_sleep, "lock": idle_lock, "zlib": burn_zlib, "churn": churn}

def worker(kind, idx, started):
    started.wait()
    t0 = time.thread_time()
    KINDS[kind]()
    dt = time.thread_time() - t0
    with rlock:
        results.setdefault(kind, []).append(dt)

def main():
    specs = []
    for s in WORKERS.split(","):
        if not s: continue
        k, c = s.split(":"); specs.append((k, int(c)))
    go = threading.Event()
    threads = []
    # PRE threads started before configure
    for i in range(PRE):
        t = threading.Thread(target=worker, args=("py", i, go), name=f"pre-{i}"); t.start(); threads.append(t)
    kw = dict(application_name="load", server_address=f"http://127.0.0.1:{PORT}", sample_rate=RATE,
              upload_interval=UPLOAD, gil_only=GIL_ONLY, enable_logging=bool(os.environ.get("LOG")))
    if IMPL == "signal":
        kw["cpu_implementation"] = pyroscope.ProfilerImplementation.Signal
        kw["signal_timer"] = pyroscope.SignalTimer.CTimer if TIMER == "ctimer" else pyroscope.SignalTimer.ITimer
    ok = pyroscope.configure(**kw)
    assert ok, "configure failed"
    for k, c in specs:
        for i in range(c):
            t = threading.Thread(target=worker, args=(k, i, go), name=f"{k}-{i}"); t.start(); threads.append(t)
    import _thread
    raw_done = []
    for i in range(int(os.environ.get("RAW", "0"))):
        l = _thread.allocate_lock(); l.acquire(); raw_done.append(l)
        _thread.start_new_thread(raw_worker, (l,))
    p0 = time.process_time(); w0 = time.monotonic(); tw0 = time.time()
    stop_at[0] = time.monotonic() + DUR
    go.set()
    m0 = time.thread_time()
    if MAIN in KINDS: KINDS[MAIN]()
    else: time.sleep(DUR)
    mdt = time.thread_time() - m0
    for t in threads: t.join()
    for l in raw_done: l.acquire()
    p1 = time.process_time(); w1 = time.monotonic()
    time.sleep(float(os.environ.get("TAIL", "0")))
    pyroscope.shutdown()
    tw1 = time.time()
    res = {"rate": RATE, "timer": TIMER, "impl": IMPL, "workers": WORKERS, "main": MAIN, "main_cpu": mdt,
           "per_kind_cpu": {k: sum(v) for k, v in results.items()}, "per_kind_n": {k: len(v) for k, v in results.items()},
           "process_cpu": p1 - p0, "wall": w1 - w0, "t_start": tw0, "t_end": tw1, "py": sys.version}
    with open(OUT, "w") as f: json.dump(res, f)
    print(json.dumps(res))

main()
