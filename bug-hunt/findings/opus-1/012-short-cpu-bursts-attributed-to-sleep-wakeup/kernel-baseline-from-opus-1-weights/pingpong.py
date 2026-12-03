"""Fast phase changes. MODE=event: two threads ping-pong with threading.Event; A burns BURST_A us of CPU per turn in
pp_a_burst, B burns BURST_B us in pp_b_burst (ratio BURST_B/BURST_A), each waits on its own Event in between.
MODE=yield: two threads loop {burn BURST_x us; time.sleep(0)}. MODE=sleep: same with time.sleep(0.0002).
Per-thread CPU via time.thread_time(). Expect weight split == CPU split within noise."""
import os, sys, time, json, threading
import pyroscope
TIMER = os.environ.get("TIMER", "CTimer"); IMPL = os.environ.get("IMPL", "Signal"); RATE = int(os.environ.get("RATE", "100"))
MODE = os.environ.get("MODE", "event"); DUR = float(os.environ.get("DUR", "4"))
BA = float(os.environ.get("BURST_A", "100")) / 1e6; BB = float(os.environ.get("BURST_B", "300")) / 1e6; RESULT = os.environ.get("RESULT", "/out/result.json")
assert pyroscope.configure(application_name="pingpong", server_address="http://127.0.0.1:4040", sample_rate=RATE, upload_interval=60,
    cpu_implementation=getattr(pyroscope.ProfilerImplementation, IMPL), signal_timer=getattr(pyroscope.SignalTimer, TIMER))
def spin(sec):
    t0 = time.thread_time(); x = 0
    while time.thread_time() - t0 < sec:
        for i in range(20): x += i
def pp_a_burst(): spin(BA)
def pp_b_burst(): spin(BB)
ev = {"A": threading.Event(), "B": threading.Event()}; stop = time.monotonic() + DUR; res = {}
def loop(me, other, burst):
    t0 = time.thread_time(); n = 0; inburst = 0.0
    while time.monotonic() < stop:
        if MODE == "event":
            ev[me].wait(0.1); ev[me].clear(); b0 = time.thread_time(); burst(); inburst += time.thread_time() - b0; ev[other].set()
        elif MODE == "yield":
            b0 = time.thread_time(); burst(); inburst += time.thread_time() - b0; time.sleep(0)
        else:
            b0 = time.thread_time(); burst(); inburst += time.thread_time() - b0; time.sleep(0.0002)
        n += 1
    ev[other].set()
    res[burst.__name__] = {"kind": me, "cpu_ns": int((time.thread_time() - t0) * 1e9), "turns": n, "burst_cpu_ns": int(inburst * 1e9)}
ta = threading.Thread(target=loop, args=("A", "B", pp_a_burst)); tb = threading.Thread(target=loop, args=("B", "A", pp_b_burst))
ta.start(); tb.start(); ev["A"].set(); ta.join(); tb.join()
time.sleep(0.3); pyroscope.shutdown()
res["_process"] = {"cpu_ns": 0, "wall_ns": 0, "py": sys.version, "timer": TIMER, "rate": RATE, "impl": IMPL,
    "spec": [MODE, "a=%gus" % (BA * 1e6), "b=%gus" % (BB * 1e6)], "upload": 60}
json.dump(res, open(RESULT, "w"))
