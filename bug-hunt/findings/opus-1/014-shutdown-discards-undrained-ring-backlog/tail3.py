"""Deterministic shutdown-backlog check (CTimer). THREADS threads block SIGPROF (signal.pthread_sigmask), burn BURN s of
pure-python CPU in masked_burn, then unblock SIGPROF inside deliver(): the pending CTimer signal is delivered at once with
si_overrun ~= BURN*rate, so the handler pushes one ring record per thread carrying all that weight (stack ...;deliver).
After every thread unblocked, main calls pyroscope.shutdown() right away (GAP=0) or after GAP seconds (control).
Expect: the deliver stacks carry ~THREADS*BURN s of weight in the final upload in both cases."""
import os, sys, time, json, threading, signal
import pyroscope
THREADS = int(os.environ.get("THREADS", "4")); BURN = float(os.environ.get("BURN", "0.5")); GAP = float(os.environ.get("GAP", "0"))
RATE = int(os.environ.get("RATE", "100")); RESULT = os.environ.get("RESULT", "/out/result.json")
assert pyroscope.configure(application_name="tail3", server_address="http://127.0.0.1:4040", sample_rate=RATE, upload_interval=60,
    cpu_implementation=pyroscope.ProfilerImplementation.Signal, signal_timer=pyroscope.SignalTimer.CTimer)
lock = threading.Lock(); cpu = [0]; ready = threading.Barrier(THREADS + 1); go = threading.Event(); delivered = threading.Barrier(THREADS + 1)
def masked_burn(sec):
    t0 = time.thread_time(); x = 0
    while time.thread_time() - t0 < sec:
        for i in range(200): x += i
def deliver():
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGPROF})  # pending SIGPROF is handled before this returns
def worker():
    signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGPROF})
    t0 = time.thread_time(); masked_burn(BURN); t1 = time.thread_time()
    with lock: cpu[0] += int((t1 - t0) * 1e9)
    ready.wait(); go.wait()
    deliver()
    delivered.wait()
    time.sleep(0.5)
ths = [threading.Thread(target=worker) for _ in range(THREADS)]
for t in ths: t.start()
ready.wait()
timers = open("/proc/self/timers").read()
go.set(); delivered.wait()
if GAP: time.sleep(GAP)
pyroscope.shutdown()
for t in ths: t.join()
print("armed timers:", timers.count("ID:"))
json.dump({"cpu_masked_ns": cpu[0], "threads": THREADS, "burn": BURN, "gap": GAP, "rate": RATE, "py": sys.version}, open(RESULT, "w"))
