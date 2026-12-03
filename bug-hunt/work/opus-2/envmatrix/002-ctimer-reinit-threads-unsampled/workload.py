# CPU-bound workload with known stacks. Writes expected stacks + thread CPU times to $OUT_JSON.
import json, os, sys, threading, time
import pyroscope

IMPL = os.environ.get("IMPL", "Signal")
TIMER = os.environ.get("TIMER", "CTimer")
DUR = float(os.environ.get("DUR", "4"))
RATE = int(os.environ.get("RATE", "100"))
RUN_ID = os.environ.get("RUN_ID", "run")
SERVER = os.environ.get("SERVER", "http://127.0.0.1:4041")

expected = {}
cpu = {}

def capture(key):
    f = sys._getframe(1)  # the spin function frame
    st = []
    while f is not None:
        st.append([f.f_code.co_filename, getattr(f.f_code, "co_qualname", f.f_code.co_name), f.f_lineno])
        f = f.f_back
    st.reverse()
    expected[key] = st

def spin_main(deadline):
    capture("main")
    x = 0
    while time.monotonic() < deadline:
        x += 1
    return x

def b(deadline):
    return spin_main(deadline)

def a(deadline):
    return b(deadline)

def spin_worker(deadline):
    capture("worker")
    x = 0
    while time.monotonic() < deadline:
        x += 1
    return x

def d(deadline):
    return spin_worker(deadline)

def c(deadline):
    return d(deadline)

def worker_entry(deadline):
    t0 = time.thread_time()
    c(deadline)
    cpu["worker"] = time.thread_time() - t0
    cpu["worker_native_id"] = threading.get_native_id()

def main():
    kw = dict(application_name="envmatrix", server_address=SERVER, sample_rate=RATE,
              report_thread_id=True, report_thread_name=True, upload_interval=60,
              tags={"run": RUN_ID}, enable_logging=bool(os.environ.get("LOG")))
    if IMPL != "default":
        kw["cpu_implementation"] = getattr(pyroscope.ProfilerImplementation, IMPL)
        kw["signal_timer"] = getattr(pyroscope.SignalTimer, TIMER)
    ok = pyroscope.configure(**kw)
    print("configure returned", ok, flush=True)
    deadline = time.monotonic() + DUR
    th = threading.Thread(target=worker_entry, args=(deadline,), name="worker-thread")
    if not os.environ.get("NOWORKER"):
        th.start()
    t0 = time.thread_time()
    a(deadline)
    cpu["main"] = time.thread_time() - t0
    cpu["main_native_id"] = threading.get_native_id()
    if not os.environ.get("NOWORKER"):
        th.join()
    else:
        cpu["worker"] = 0.0
    import resource
    ru = resource.getrusage(resource.RUSAGE_SELF)
    cpu["process"] = ru.ru_utime + ru.ru_stime
    t = time.monotonic()
    sd = pyroscope.shutdown()
    print("shutdown returned", sd, "in %.2fs" % (time.monotonic() - t), flush=True)
    out = os.environ.get("OUT_JSON")
    res = dict(expected=expected, cpu=cpu, rate=RATE, version=sys.version, impl=IMPL, timer=TIMER,
               run=RUN_ID, configure=ok)
    if out:
        with open(out, "w") as f:
            json.dump(res, f)
    print(json.dumps(cpu), flush=True)

if __name__ == "__main__":
    main()
