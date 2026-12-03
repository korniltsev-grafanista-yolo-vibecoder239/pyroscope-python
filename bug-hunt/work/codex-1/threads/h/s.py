import os, sys, time, threading, random, faulthandler
faulthandler.enable()
import pyroscope, atexit, hashlib, logging, json, multiprocessing, multiprocessing.pool, concurrent.futures, concurrent.futures.thread, queue, weakref
from concurrent.futures import ThreadPoolExecutor
T0 = time.time()
SCEN = sys.argv[1]; SECS = float(sys.argv[2]) if len(sys.argv) > 2 else 5
RATE = int(os.environ.get("RATE", "5000")); TIMER = os.environ.get("TIMER", "CTimer")

def cfg(timer=None, rate=None):
    if os.environ.get("NOPROF"): return
    timer = timer or TIMER; rate = rate or RATE
    return pyroscope.configure(application_name="x", server_address="http://127.0.0.1:1",
        cpu_implementation=pyroscope.ProfilerImplementation.Signal,
        signal_timer=getattr(pyroscope.SignalTimer, timer), sample_rate=rate)

def burn(n=20000):
    s = 0
    for i in range(n): s += i * i
    return s

def deep(d, n):
    if d == 0: return burn(n)
    return deep(d - 1, n)

def until(t):
    return time.time() < t

if SCEN == "short":
    cfg(); end = time.time() + SECS
    pass
    while until(end):
        ts = [threading.Thread(target=deep, args=(random.randint(0, 30), random.randint(10, 3000))) for _ in range(random.randint(1, 64))]
        for t in ts: t.start()
        for t in ts: t.join()
        with ThreadPoolExecutor(max_workers=random.randint(1, 32)) as ex:
            list(ex.map(lambda x: deep(x % 20, 500), range(100)))
    (os.environ.get("NOPROF") or pyroscope.shutdown())
elif SCEN == "short_nojoin":
    cfg(); end = time.time() + SECS
    while until(end):
        for _ in range(50):
            threading.Thread(target=deep, args=(random.randint(0, 30), random.randint(10, 3000)), daemon=True).start()
        time.sleep(0.001)
        while threading.active_count() > 200: time.sleep(0.001)
    (os.environ.get("NOPROF") or pyroscope.shutdown())
elif SCEN.startswith("exit_"):
    how = SCEN[5:]
    cfg()
    def spin():
        while True: deep(random.randint(0, 50), 2000)
    def spinc():
        pass
        b = b"x" * (1 << 22)
        while True: hashlib.sha256(b).digest()
    for i in range(16): threading.Thread(target=spin, daemon=True).start()
    for i in range(4): threading.Thread(target=spinc, daemon=True).start()
    if how == "atexit":
        pass
        atexit.register(lambda: deep(30, 200000))
    def nondaemon():
        t = time.time() + 0.3
        while time.time() < t: deep(10, 1000)
    threading.Thread(target=nondaemon).start()
    time.sleep(SECS * random.random())
    if how == "sysexit": sys.exit(0)
    if how == "raise": raise RuntimeError("boom")
    if how == "osexit": os._exit(0)
    if how == "fromthread":
        th = threading.Thread(target=pyroscope.shutdown); th.start(); th.join(); sys.exit(0)
    # plain fall off / atexit
elif SCEN == "cycle":
    stop = False
    def spin():
        while not stop: deep(random.randint(0, 40), 500)
    ts = [threading.Thread(target=spin) for _ in range(8)]
    for t in ts: t.start()
    end = time.time() + SECS; n = 0
    while until(end):
        cfg(); time.sleep(random.random() * 0.05)
        if random.random() < 0.3:
            th = threading.Thread(target=pyroscope.shutdown); th.start(); th.join()
        else:
            (os.environ.get("NOPROF") or pyroscope.shutdown())
        # spawn/exit threads around the cycle
        for _ in range(5): threading.Thread(target=deep, args=(5, 100)).start()
        n += 1
    stop = True
    for t in ts: t.join()
    print("cycles", n)
elif SCEN.startswith("fork"):
    cfg(); stop = False
    def spin():
        while not stop: deep(random.randint(0, 40), 500)
    ts = [threading.Thread(target=spin) for _ in range(6)]
    for t in ts: t.start()
    end = time.time() + SECS; n = 0
    while until(end):
        pid = os.fork()
        if pid == 0:
            if SCEN == "fork_exec":
                os.execv(sys.executable, [sys.executable, "-c", "s=0\nfor i in range(300000): s+=i"])
            if SCEN == "fork_cfg":
                try: (os.environ.get("NOPROF") or pyroscope.shutdown())
                except Exception: pass
                cfg(); deep(20, 100000)
                tt = [threading.Thread(target=deep, args=(10, 20000)) for _ in range(4)]
                [t.start() for t in tt]; [t.join() for t in tt]
                (os.environ.get("NOPROF") or pyroscope.shutdown()); os._exit(0)
            deep(20, 100000)
            tt = [threading.Thread(target=deep, args=(10, 20000)) for _ in range(4)]
            [t.start() for t in tt]; [t.join() for t in tt]
            if SCEN == "fork_sysexit": sys.exit(0)
            os._exit(0)
        _, st = os.waitpid(pid, 0)
        if st != 0: print("CHILD FAILED status", st, flush=True); os._exit(77)
        n += 1
    stop = True
    for t in ts: t.join()
    (os.environ.get("NOPROF") or pyroscope.shutdown()); print("forks", n)
elif SCEN == "mp":
    mp = multiprocessing
    mp.set_start_method("fork")
    cfg(); end = time.time() + SECS; n = 0
    while until(end):
        with mp.Pool(4) as p:
            p.map(burn, [200000] * 16, chunksize=1)
        n += 1
    (os.environ.get("NOPROF") or pyroscope.shutdown()); print("pools", n)
elif SCEN == "ring":
    cfg(); stop = False
    N = int(os.environ.get("NT", "300"))
    lk = threading.Lock(); go = threading.Event()
    def spin(i):
        go.wait()
        while not stop:
            deep(random.randint(50, 200), 50)
            if i % 3 == 0:
                with lk: burn(100)
    ts = [threading.Thread(target=spin, args=(i,)) for i in range(N)]
    for t in ts: t.start()
    go.set(); print("started", time.time() - T0, flush=True)
    time.sleep(SECS); print("main woke", time.time() - T0, flush=True); stop = True
    for t in ts: t.join()
    print("joined", time.time() - T0, flush=True)
    t0 = time.time(); (os.environ.get("NOPROF") or pyroscope.shutdown()); print("shutdown took", time.time() - t0)
elif SCEN == "locks":
    pass
    logging.basicConfig(stream=open(os.devnull, "w"), level=logging.DEBUG)
    cfg(); stop = False
    def work(i):
        lg = logging.getLogger("w%d" % i)
        while not stop:
            lg.debug("x %s", [i] * 50)
            json.dumps({str(k): list(range(k)) for k in range(50)})
            bytearray(random.randint(1, 1 << 20))
    ts = [threading.Thread(target=work, args=(i,)) for i in range(16)]
    for t in ts: t.start()
    time.sleep(SECS); stop = True
    for t in ts: t.join()
    (os.environ.get("NOPROF") or pyroscope.shutdown())
elif SCEN in ("cycle_mix", "cycle_thr"):
    stop = False
    def spin():
        while not stop: deep(random.randint(0, 40), 500)
    ts = [threading.Thread(target=spin) for _ in range(8)]
    for t in ts: t.start()
    end = time.time() + SECS; n = 0; res = []
    while until(end):
        tm = random.choice(["CTimer", "ITimer"]); rt = random.choice([100, 1000, 5000, 10000])
        if SCEN == "cycle_thr":
            th = threading.Thread(target=lambda: res.append(cfg(tm, rt))); th.start(); th.join()
        else:
            res.append(cfg(tm, rt))
        for _ in range(3): threading.Thread(target=deep, args=(5, 1000)).start()
        time.sleep(random.random() * 0.03)
        if SCEN == "cycle_thr" and random.random() < 0.5:
            th = threading.Thread(target=pyroscope.shutdown); th.start(); th.join()
        else:
            pyroscope.shutdown()
        n += 1
    stop = True
    for t in ts: t.join()
    print("cycles", n, "configure results", {r: res.count(r) for r in set(res)})
elif SCEN == "exitburn":
    # many threads burn CPU right up to their exit; maximises SIGPROF pending/arriving during thread teardown
    cfg(); end = time.time() + SECS
    def b(n):
        t = time.time() + n
        while time.time() < t: burn(200)
    while until(end):
        ts = [threading.Thread(target=b, args=(random.random() * 0.004,), daemon=random.random() < 0.5) for _ in range(64)]
        for t in ts: t.start()
        for t in ts: t.join()
    (os.environ.get("NOPROF") or pyroscope.shutdown())
elif SCEN == "deepring":
    # 230-frame stacks from many threads at high rate: fills the ring quickly
    cfg(); stop = False; go = threading.Event()
    def spin():
        go.wait()
        while not stop: deep(220, 2000)
    ts = [threading.Thread(target=spin) for _ in range(int(os.environ.get("NT", "64")))]
    for t in ts: t.start()
    go.set(); time.sleep(SECS); stop = True
    for t in ts: t.join()
    t0 = time.time(); (os.environ.get("NOPROF") or pyroscope.shutdown()); print("shutdown took", time.time() - t0)
elif SCEN == "finburn":
    # interpreter finalization while daemon threads run Python and GIL-released C code; no explicit shutdown
    cfg()
    def spin():
        while True: deep(random.randint(0, 60), 300)
    def spinc():
        b = b"x" * (1 << 20)
        while True: hashlib.sha256(b).digest()
    def sleeper():
        while True: time.sleep(0.0001)
    for i in range(12): threading.Thread(target=spin, daemon=True).start()
    for i in range(6): threading.Thread(target=spinc, daemon=True).start()
    for i in range(6): threading.Thread(target=sleeper, daemon=True).start()
    time.sleep(random.random() * SECS)
print("OK", SCEN)
