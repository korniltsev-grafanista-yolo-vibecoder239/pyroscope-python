"""Threads block in C for BLOCK s (time.sleep / lock.acquire / select / socket recv) then burn BURN s in their own leaf."""
import json, os, select, socket, threading, time
import pyroscope
PORT = os.environ["PORT"]; BLOCK = float(os.environ.get("BLOCK", "3")); BURN = float(os.environ.get("BURN", "3"))
TIMER = os.environ.get("TIMER", "ctimer"); cpu = {}
def burn(name):
    ns = {}; exec(f"def leaf_{name}(end):\n    x = 0\n    while time.monotonic() < end:\n        for i in range(1000): x += i\n", {"time": time}, ns)
    f = ns[f"leaf_{name}"]; t0 = time.thread_time(); f(time.monotonic() + BURN); cpu[f"leaf_{name}"] = time.thread_time() - t0
def w_sleep():
    time.sleep(BLOCK); burn("sleep")
L = threading.Lock(); L.acquire()
def w_lock():
    L.acquire(timeout=BLOCK); burn("lock")
def w_select():
    r, w = os.pipe(); select.select([r], [], [], BLOCK); burn("select")
a, b = socket.socketpair()
def w_recv():
    a.settimeout(BLOCK)
    try: a.recv(1)
    except socket.timeout: pass
    burn("recv")
assert pyroscope.configure(application_name="wake", server_address=f"http://127.0.0.1:{PORT}", sample_rate=100, upload_interval=60,
    cpu_implementation=pyroscope.ProfilerImplementation.Signal,
    signal_timer=pyroscope.SignalTimer.CTimer if TIMER == "ctimer" else pyroscope.SignalTimer.ITimer)
ts = [threading.Thread(target=f) for f in (w_sleep, w_lock, w_select, w_recv)]
for t in ts: t.start()
for t in ts: t.join()
pyroscope.shutdown()
json.dump(cpu, open(os.environ["OUT"], "w"))
