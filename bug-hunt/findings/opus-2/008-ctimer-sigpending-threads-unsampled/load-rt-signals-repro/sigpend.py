"""N busy threads, each with its own leaf, under CTimer; count threads with zero samples. Also try timer-based
signal APIs from Python afterwards (signal.setitimer is unaffected; we test os-level sigqueue capacity via
a realtime signal sent to ourselves while the profiler runs)."""
import json, os, signal, threading, time
import pyroscope
PORT = os.environ["PORT"]; N = int(os.environ.get("N", "100")); DUR = float(os.environ.get("DUR", "4"))
ns = {}; cpu = {}; ev = threading.Event(); stop = threading.Event()
for i in range(N):
    exec(f"def leaf_{i}(n):\n    x = 0\n    for j in range(n): x += j * j\n", ns)
def run(i):
    ev.wait(); leaf = ns[f"leaf_{i}"]; t0 = time.thread_time()
    while not stop.is_set(): leaf(5000)
    cpu[f"leaf_{i}"] = time.thread_time() - t0
assert pyroscope.configure(application_name="sp", server_address=f"http://127.0.0.1:{PORT}", sample_rate=100, upload_interval=60,
    enable_logging=os.environ.get("LOG") == "1", cpu_implementation=pyroscope.ProfilerImplementation.Signal, signal_timer=pyroscope.SignalTimer.CTimer)
ts = [threading.Thread(target=run, args=(i,)) for i in range(N)]
for t in ts: t.start()
# queue realtime signals to ourselves while the profiler's timers exist (each queued RT signal needs a sigqueue entry)
signal.pthread_sigmask(signal.SIG_BLOCK, [signal.SIGRTMIN])
ok = 0
for k in range(int(os.environ.get("RT", "0"))):
    try:
        signal.pthread_kill(threading.get_ident(), signal.SIGRTMIN)  # pthread_kill uses tgkill; RT signals queue
        ok += 1
    except OSError as e:
        print("pthread_kill failed", e); break
pend = open("/proc/self/status").read().split("SigQ:")[1].split()[0]
print("SigQ (queued/limit) =", pend, "rt queued ok =", ok, flush=True)
ev.set(); time.sleep(DUR); stop.set()
for t in ts: t.join()
pyroscope.shutdown()
json.dump(cpu, open(os.environ["OUT"], "w"))
