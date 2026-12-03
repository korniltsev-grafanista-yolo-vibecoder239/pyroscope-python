"""Parent: configure, burn 1 s in parent_burn, shutdown, start a helper thread, fork. Child: configure, burn 1.5 s in
child_main_burn on the main thread and 1.5 s in child_thread_burn on a new thread, shutdown. Expect child upload weights ~= CPU."""
import os, sys, time, json, threading
import pyroscope
TIMER = os.environ.get("TIMER", "CTimer"); RESULT = os.environ.get("RESULT", "/out/result.json")
def cfg(name):
    assert pyroscope.configure(application_name=name, server_address="http://127.0.0.1:4040", sample_rate=100, upload_interval=60,
        cpu_implementation=pyroscope.ProfilerImplementation.Signal, signal_timer=getattr(pyroscope.SignalTimer, TIMER))
def burn(sec):
    t0 = time.thread_time(); x = 0
    while time.thread_time() - t0 < sec:
        for i in range(2000): x += i
    return time.thread_time() - t0
def parent_burn(): return burn(1)
def child_main_burn(): return burn(1.5)
def child_thread_burn(res): res["child_thread_burn"] = {"kind": "t", "cpu_ns": int(burn(1.5) * 1e9)}
cfg("forkparent"); pt = parent_burn(); pyroscope.shutdown()
stop = threading.Event(); helper = threading.Thread(target=stop.wait); helper.start()
pid = os.fork()
if pid == 0:
    res = {}
    cfg("forkchild")
    t = threading.Thread(target=child_thread_burn, args=(res,)); t.start()
    res["child_main_burn"] = {"kind": "m", "cpu_ns": int(child_main_burn() * 1e9)}
    t.join(); time.sleep(0.3); pyroscope.shutdown()
    res["_process"] = {"cpu_ns": 0, "wall_ns": 0, "py": sys.version, "timer": TIMER, "rate": 100, "impl": "Signal", "spec": ["fork-child"], "upload": 60}
    json.dump(res, open(RESULT, "w")); os._exit(0)
os.waitpid(pid, 0); stop.set(); helper.join()
print("parent_burn cpu", round(pt, 3))
